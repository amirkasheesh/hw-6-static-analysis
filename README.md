# Статический анализ и CI

[![Статус проверок](https://github.com/amirkasheesh/hw-6-static-analysis/actions/workflows/static-analysis.yml/badge.svg)](https://github.com/amirkasheesh/hw-6-static-analysis/actions/workflows/static-analysis.yml)

Python-клиент учебного сервиса счетов. Тесты проверяют регистрацию, вход и выход, изменение баланса и обработку ошибок. Два системных сценария используют Java-сервер из `server/`.

## Как запустить

Нужны Python 3.13 и Java 17 в `PATH`. Команды для macOS и Linux выполняются из корня проекта.

```bash
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-ci.txt
black --check --diff src tests vulture_whitelist.py
flake8 --extend-ignore=CCR001 src
flake8 --max-cognitive-complexity=7 --select=CCR001 src
pyrefly check
vulture src vulture_whitelist.py
bandit -r src
python -m pytest -v
```

По умолчанию pytest сам запускает JAR на свободном порту, создаёт временную базу и останавливает процесс. Для проверки уже запущенного учебного сервера можно задать `SERVER_URL`. Системные тесты создают на нём учётные записи.

## Отчёты

При `push` и `pull_request` [GitHub Actions](https://github.com/amirkasheesh/hw-6-static-analysis/actions/workflows/static-analysis.yml) запускает проверки в одном задании. После успешного прогона файл `static-analysis.md` доступен на странице запуска в разделе Artifacts под именем `static-analysis`. Вывод также публикуется в Summary.

[Аналитическая часть](ANALYSIS.md) содержит сравнение результатов, обоснование изменений и разбор дополнительных проверок `vulture tests` и `bandit -r tests`.
