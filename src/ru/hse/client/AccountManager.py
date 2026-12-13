from collections import deque
from threading import Lock
from typing import Optional, Sequence

from ru.hse.Account import Account
from ru.hse.IAccountDataSource import IAccountDataSource
from ru.hse.IAuthorizationSource import IAuthorizationSource
from ru.hse.OperationException import OperationException
from ru.hse.OperationResponse import OperationResponse


class AccountManager:
    def __init__(
        self,
        serv: IAuthorizationSource,
        server_accounts_data: IAccountDataSource,
    ) -> None:
        self.server_auth_data: Optional[IAuthorizationSource] = None
        self.server_accounts_data: Optional[IAccountDataSource] = None
        self.exceptions_list: deque[OperationException] = deque()
        self.accounts_lock = Lock()
        self.exceptions_lock = Lock()
        self.active_accounts: dict[str, Account] = {}
        self.init(serv, server_accounts_data)

    @staticmethod
    def get_encoded_password(password: Optional[str] = None) -> Optional[str]:
        return f"encoded_{password}" if password else None

    def init(
        self,
        auth_source: IAuthorizationSource,
        data_source: IAccountDataSource,
    ) -> None:
        if self.server_auth_data or self.server_accounts_data:
            raise OperationException(OperationResponse.ALREADY_INITIATED_RESPONSE)
        if not auth_source or not data_source:
            raise OperationException(OperationResponse.NULL_ARGUMENT_EXCEPTION)
        self.server_auth_data = auth_source
        self.server_accounts_data = data_source

    def _record_error_response(
        self, response: OperationResponse, expected_codes: set[int]
    ) -> None:
        if response.code in expected_codes:
            self.register_exception(OperationException(response))
        else:
            self.register_exception(
                OperationException(
                    OperationResponse(OperationResponse.INCORRECT_RESPONSE, response)
                )
            )

    def _create_account(self, login: str, session_id: int) -> Account:
        account = Account(login)
        account.active_session = session_id
        account.init_data_storage(self.server_accounts_data)
        return account

    def register(self, login: str, password: str) -> Optional[Account]:
        if not login or not password:
            self.register_exception(
                OperationException(OperationResponse.NULL_ARGUMENT_EXCEPTION)
            )
            return None

        with self.accounts_lock:
            if login in self.active_accounts:
                self.register_exception(
                    OperationException(OperationResponse.ALREADY_INITIATED_RESPONSE)
                )
                return None

            hashed = self.get_encoded_password(password)
            if hashed is None:
                self.register_exception(
                    OperationException(OperationResponse.ENCODING_ERROR_RESPONSE)
                )
                return None

            response = self.call_register(login, hashed)
            if response.code == OperationResponse.SUCCEED:
                account = response.body
                self.active_accounts[login] = account
                return account

            self._record_error_response(
                response,
                {
                    OperationResponse.CONNECTION_ERROR,
                    OperationResponse.UNDEFINED_ERROR,
                    OperationResponse.INCORRECT_RESPONSE,
                    OperationResponse.ALREADY_INITIATED,
                },
            )
            return None

    def login(self, login: str, password: str) -> Optional[Account]:
        if not login or not password:
            self.register_exception(
                OperationException(OperationResponse.NULL_ARGUMENT_EXCEPTION)
            )
            return None

        with self.accounts_lock:
            active_account = self.active_accounts.get(login)
            if active_account:
                self.register_exception(
                    OperationException(
                        OperationResponse(
                            code=OperationResponse.ALREADY_LOGGED,
                            body=active_account.active_session,
                        )
                    )
                )
                return None

            hashed = self.get_encoded_password(password)
            if hashed is None:
                self.register_exception(
                    OperationException(OperationResponse.ENCODING_ERROR_RESPONSE)
                )
                return None

            response = self.call_login(login, hashed)
            if response.code == OperationResponse.SUCCEED:
                account = response.body
                self.active_accounts[login] = account
                return account

            self._record_error_response(
                response,
                {
                    OperationResponse.CONNECTION_ERROR,
                    OperationResponse.UNDEFINED_ERROR,
                    OperationResponse.NO_USER_INCORRECT_PASSWORD,
                    OperationResponse.INCORRECT_RESPONSE,
                    OperationResponse.ALREADY_LOGGED,
                },
            )
            return None

    def _handle_auth_response(
        self,
        login: str,
        response: OperationResponse,
        expected_error_codes: set[int],
    ) -> OperationResponse:
        if response.code == OperationResponse.SUCCEED:
            answer = response.body
            if isinstance(answer, int) and not isinstance(answer, bool):
                account = self._create_account(login, answer)
                return OperationResponse(code=OperationResponse.SUCCEED, body=account)
            return OperationResponse(
                code=OperationResponse.INCORRECT_RESPONSE, body=response
            )
        if response.code in expected_error_codes:
            return response
        return OperationResponse(
            code=OperationResponse.INCORRECT_RESPONSE, body=response
        )

    def call_register(self, login: str, password: str) -> OperationResponse:
        if self.server_auth_data is None:
            return OperationResponse.CONNECTION_ERROR_RESPONSE
        response = self.server_auth_data.register(login, password)
        return self._handle_auth_response(
            login,
            response,
            {
                OperationResponse.CONNECTION_ERROR,
                OperationResponse.UNDEFINED_ERROR,
                OperationResponse.ALREADY_INITIATED,
            },
        )

    def call_login(self, login: str, password: str) -> OperationResponse:
        if self.server_auth_data is None:
            return OperationResponse.CONNECTION_ERROR_RESPONSE
        response = self.server_auth_data.login(login, password)
        return self._handle_auth_response(
            login,
            response,
            {
                OperationResponse.CONNECTION_ERROR,
                OperationResponse.UNDEFINED_ERROR,
                OperationResponse.NO_USER_INCORRECT_PASSWORD,
                OperationResponse.ALREADY_LOGGED,
            },
        )

    def call_logout(self, account: Account) -> OperationResponse:
        if self.server_auth_data is None:
            return OperationResponse.CONNECTION_ERROR_RESPONSE
        active_session = account.get_active_session()
        if active_session is None:
            return OperationResponse.NOT_LOGGED_RESPONSE
        response = self.server_auth_data.logout(account.get_login(), active_session)
        if response.code in {
            OperationResponse.SUCCEED,
            OperationResponse.CONNECTION_ERROR,
            OperationResponse.UNDEFINED_ERROR,
            OperationResponse.NOT_LOGGED,
            OperationResponse.INCORRECT_SESSION,
        }:
            return response
        return OperationResponse(
            code=OperationResponse.INCORRECT_RESPONSE, body=response
        )

    def logout(self, account: Optional[Account]) -> bool:
        if not account or not account.get_login():
            self.register_exception(
                OperationException(OperationResponse.NULL_ARGUMENT_EXCEPTION)
            )
            return False
        login = account.get_login()
        with self.accounts_lock:
            active_account = self.active_accounts.get(login)
            if not active_account:
                self.register_exception(
                    OperationException(OperationResponse.NOT_LOGGED_RESPONSE)
                )
                return False
            response = self.call_logout(active_account)
            if response.code == OperationResponse.SUCCEED:
                self.active_accounts.pop(login, None)
                return True
            self._record_error_response(
                response,
                {
                    OperationResponse.CONNECTION_ERROR,
                    OperationResponse.UNDEFINED_ERROR,
                    OperationResponse.NOT_LOGGED,
                    OperationResponse.INCORRECT_SESSION,
                    OperationResponse.INCORRECT_RESPONSE,
                },
            )
            return False

    def register_exception(self, exception: OperationException) -> None:
        with self.exceptions_lock:
            self.exceptions_list.append(exception)

    def get_exceptions(self) -> Sequence[OperationException]:
        with self.exceptions_lock:
            return list(self.exceptions_list)  # Return a copy to avoid modification
