import socket
from typing import Any, Optional
from urllib.parse import urlparse

import requests

from ru.hse.IAccountDataSource import IAccountDataSource
from ru.hse.IAuthorizationSource import IAuthorizationSource
from ru.hse.OperationResponse import OperationResponse


class ApiClient(IAccountDataSource, IAuthorizationSource):
    DEFAULT_TIMEOUT = 10.0

    def __init__(self, url: str, timeout: float = DEFAULT_TIMEOUT) -> None:
        self.connection_uri = url
        self.timeout = timeout

    def _post(self, endpoint: str, payload: dict[str, Any]) -> OperationResponse:
        headers = {"Content-Type": "application/json"}
        base_url = self.connection_uri.rstrip("/")
        try:
            response = requests.post(
                f"{base_url}{endpoint}",
                json=payload,
                headers=headers,
                timeout=self.timeout,
            )
            response.raise_for_status()
            return OperationResponse.from_string(response.text)
        except requests.ConnectionError as ce:
            return OperationResponse(OperationResponse.CONNECTION_ERROR, str(ce))
        except Exception as e:
            return OperationResponse(OperationResponse.UNDEFINED_ERROR, str(e))

    def withdraw(self, login: str, session: int, balance: float) -> OperationResponse:
        json_body = {
            "login": login,
            "session": session,
            "amount": balance,
        }
        return self._post("/account/withdraw", json_body)

    def deposit(self, login: str, session: int, balance: float) -> OperationResponse:
        json_body = {
            "login": login,
            "session": session,
            "amount": balance,
        }
        return self._post("/account/deposit", json_body)

    def get_balance(self, login: str, session: int) -> OperationResponse:
        json_body = {
            "login": login,
            "session": session,
        }
        return self._post("/account/balance", json_body)

    def register(self, login: str, password: str) -> OperationResponse:
        data = {"login": login, "password": password}
        return self._post("/register", data)

    @staticmethod
    def _parse_url(uri: str) -> Optional[tuple[Optional[str], int]]:
        normalized = uri if "://" in uri else f"http://{uri}"
        try:
            parsed = urlparse(normalized)
            port = parsed.port
            hostname = parsed.hostname
        except ValueError:
            return None
        if port is None:
            port = 443 if parsed.scheme == "https" else 80
        return hostname, port

    def _resolve_target(self, host: str) -> Optional[tuple[str, int]]:
        cleaned = host.strip()
        if not cleaned:
            return None
        if "://" in cleaned:
            parsed = self._parse_url(cleaned)
            if parsed is None or not parsed[0]:
                return None
            return parsed[0], parsed[1]
        base = self._parse_url(self.connection_uri)
        if base is None:
            return None
        return cleaned, base[1]

    def ping(self, host: str, retry_count: int) -> bool:
        if retry_count <= 0 or self.timeout <= 0:
            return False
        target = self._resolve_target(host)
        if target is None:
            return False
        for _ in range(retry_count):
            try:
                with socket.create_connection(target, timeout=self.timeout):
                    return True
            except OSError:
                continue
        return False

    def login(self, login: str, password: str) -> OperationResponse:
        data = {"login": login, "password": password}
        return self._post("/login", data)

    def logout(self, login: str, active_session: int) -> OperationResponse:
        json_body = {
            "login": login,
            "session": active_session,
        }
        return self._post("/account/logout", json_body)
