"""Vulture whitelist for proven false positives in the public library API."""

from ru.hse.client.ApiClient import ApiClient
from ru.hse.client.Client import Client
from ru.hse.IAuthorizationSource import IAuthorizationSource
from ru.hse.OperationResponse import OperationResponse

# Public abstract interface method (IAuthorizationSource) and its concrete
# implementation (ApiClient), plus public test accessor (Client) and predefined
# OperationResponse singleton constants mirroring OperationResponse.java.
_WHITELIST = (
    IAuthorizationSource.ping,
    ApiClient.ping,
    Client.get_account_manager,
    OperationResponse.ACCOUNT_MANAGER_RESPONSE,
    OperationResponse.NO_USER_INCORRECT_PASSWORD_RESPONSE,
    OperationResponse.UNDEFINED_ERROR_RESPONSE,
    OperationResponse.SUCCEED_RESPONSE,
    OperationResponse.NO_MONEY_RESPONSE,
)
