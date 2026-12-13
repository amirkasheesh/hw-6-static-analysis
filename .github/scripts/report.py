"""Record each actual exit code. Only the separate test audit reviews findings."""

import os
import platform
import re
import shlex
import subprocess
import sys
from collections import Counter
from pathlib import Path

REPORT = Path("static-analysis.md")


def heading():
    sha = os.environ.get("GITHUB_SHA", "локальный запуск")
    java = subprocess.check_output(
        ["java", "-version"], stderr=subprocess.STDOUT, text=True
    )
    text = f"# Статический анализ и тесты\n\nВерсия проекта `{sha}`  \n"
    if "GITHUB_RUN_ID" in os.environ:
        url = f"{os.environ['GITHUB_SERVER_URL']}/{os.environ['GITHUB_REPOSITORY']}"
        text += (
            f"[GitHub Actions]({url}/actions/runs/{os.environ['GITHUB_RUN_ID']})  \n"
        )
    text += f"Python {platform.python_version()} · {java.splitlines()[0]}\n\n"
    REPORT.write_text(text, encoding="utf-8")


def record(title, command, *, audit=False):
    result = subprocess.run(command, capture_output=True, text=True)
    output = result.stdout + result.stderr
    print(output, end="")
    with REPORT.open("a", encoding="utf-8") as report:
        report.write(
            f"## {title}\n\n`{shlex.join(command)}`  \nКод возврата **{result.returncode}**\n\n"
        )
        if audit:
            report.write("<details><summary>Полный вывод</summary>\n\n")
        if output:
            report.write(f"~~~~text\n{output.rstrip()}\n~~~~\n\n")
        else:
            report.write("Команда не вывела сообщений.\n\n")
        if audit:
            report.write("</details>\n\n")
    return result


def review_bandit(line):
    path, _, rule, level, message = line.split(":", 4)
    if level != "LOW":
        return False
    if rule == "B101":
        return True  # pytest assertions
    if rule == "B105":
        return message in {
            "Possible hardcoded password: 'somePassword'",
            "Possible hardcoded password: 'wrongPassword'",
        }
    return path.endswith("/TestServerClientSystem.py") and rule in {"B404", "B603"}


def audit_tests():
    """Keep raw reports, rejecting tool errors and any unreviewed finding."""
    vulture = record("Приложение A. Vulture в tests", ["vulture", "tests"], audit=True)
    bandit = record(
        "Приложение Б. Bandit в tests",
        [
            "bandit",
            "-r",
            "tests",
            "-f",
            "custom",
            "--msg-template",
            "{relpath}:{line}:{test_id}:{severity}:{msg}",
        ],
        audit=True,
    )
    mocks = vulture.stdout.splitlines()
    issues = bandit.stdout.splitlines()
    if vulture.returncode != (3 if mocks else 0) or vulture.stderr:
        sys.exit("Vulture could not analyze tests")
    if bandit.returncode != (1 if issues else 0) or re.search(
        r"ERROR|WARNING", bandit.stderr
    ):
        sys.exit("Bandit could not analyze tests")
    unknown = [
        s
        for s in mocks
        if not re.fullmatch(
            r"tests/.+\.py:\d+: unused attribute '(return_value|side_effect)' \(60% confidence\)",
            s,
        )
    ]
    unknown.extend(s for s in issues if not review_bandit(s))
    if unknown:
        sys.exit("Unreviewed test findings:\n" + "\n".join(unknown))
    counts = Counter(s.split(":")[2] for s in issues)
    with REPORT.open("a", encoding="utf-8") as report:
        report.write(f"Vulture нашёл {len(mocks)} настроек моков. ")
        report.write(f"Bandit выдал {len(issues)} замечаний уровня Low.\n\n")
        for rule, count in sorted(counts.items()):
            report.write(f"- {rule} × {count}\n")
        report.write("\nОбоснования приведены в аналитической части отчёта.\n")


if __name__ == "__main__":
    title, *command = sys.argv[1:]
    if title == "audit":
        audit_tests()
    else:
        if title == "Black":
            heading()
        sys.exit(record(title, command).returncode)
