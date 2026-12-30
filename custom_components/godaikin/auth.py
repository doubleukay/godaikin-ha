"""
Authenticates against AWS Cognito to obtain JWT tokens for GO DAIKIN API access.
"""

from __future__ import annotations

import asyncio
import base64
import boto3
from dataclasses import dataclass
from datetime import datetime as dt, timedelta
import hashlib
import hmac
import logging
import os

REGION = "ap-southeast-1"
CLIENT_ID = "6r1jalkto11ppdiom096pr0dnt"

# The GO DAIKIN Cognito app client is configured with a client secret, so every
# InitiateAuth call must carry a SECRET_HASH. The secret is a client-side value
# embedded in the official app; it is NOT committed to this repo. Provide it via
# a git-ignored client_secret.py (COGNITO_CLIENT_SECRET = "...") or the
# GODAIKIN_COGNITO_CLIENT_SECRET environment variable.
try:
    from .client_secret import COGNITO_CLIENT_SECRET
except ImportError:
    COGNITO_CLIENT_SECRET = os.environ.get("GODAIKIN_COGNITO_CLIENT_SECRET")

EXPIRY_BUFFER = timedelta(
    minutes=5
)  # refresh this much before expiry, in case of clock drift

_LOGGER = logging.getLogger(__name__)


class AuthClient:
    def __init__(
        self, username: str, password: str, client_secret: str | None = None
    ):
        self.username = username
        self.password = password
        # Per-entry client secret takes precedence; otherwise fall back to the
        # git-ignored client_secret.py / GODAIKIN_COGNITO_CLIENT_SECRET default.
        self.client_secret = (
            client_secret if client_secret is not None else COGNITO_CLIENT_SECRET
        )

        self.get_jwt_token_semaphore = asyncio.Semaphore(1)
        self.session = boto3.Session()
        self.token: CognitoToken | None = None

    def _secret_hash(self) -> str | None:
        """Compute the Cognito SECRET_HASH, or None if no client secret is set."""
        if not self.client_secret:
            return None
        digest = hmac.new(
            self.client_secret.encode(),
            (self.username + CLIENT_ID).encode(),
            hashlib.sha256,
        ).digest()
        return base64.b64encode(digest).decode()

    async def async_get_jwt_token(self) -> str:
        # Semaphore to prevent stampede on token init/refresh
        async with self.get_jwt_token_semaphore:
            return await asyncio.to_thread(self.get_jwt_token)

    def get_jwt_token(self) -> str:
        if not self.token:
            _LOGGER.debug("Initializing cognito token")
            self.token = self.init_cognito_token()

        if self.token.expires_at <= dt.now() + EXPIRY_BUFFER:
            _LOGGER.debug("Refreshing cognito token")
            self.token = self.refresh_jwt_token(self.token)

        # The GO DAIKIN API Gateway authorizer validates the Cognito AccessToken
        # (the IdToken is rejected with 401).
        return self.token.access_token

    def init_cognito_token(self) -> CognitoToken:
        cognito = self.session.client("cognito-idp", region_name=REGION)
        auth_parameters = {
            "USERNAME": self.username,
            "PASSWORD": self.password,
        }
        secret_hash = self._secret_hash()
        if secret_hash:
            auth_parameters["SECRET_HASH"] = secret_hash
        resp = cognito.initiate_auth(
            ClientId=CLIENT_ID,
            AuthFlow="USER_PASSWORD_AUTH",
            AuthParameters=auth_parameters,
        )

        auth = resp.get("AuthenticationResult")
        if not auth:
            _LOGGER.error("Authentication failed - no AuthenticationResult received")
            raise AuthError(
                "Did not receive AuthenticationResult (auth failed or unhandled challenge)."
            )

        token = CognitoToken(
            access_token=auth["AccessToken"],
            id_token=auth["IdToken"],
            refresh_token=auth["RefreshToken"],
            expires_at=dt.now() + timedelta(seconds=auth["ExpiresIn"]),
        )
        _LOGGER.debug(
            "Cognito authentication successful, expires at %s",
            token.expires_at.isoformat(),
        )

        return token

    def refresh_jwt_token(self, token: CognitoToken) -> CognitoToken:
        cognito = self.session.client("cognito-idp", region_name=REGION)
        auth_parameters = {
            "REFRESH_TOKEN": token.refresh_token,
        }
        secret_hash = self._secret_hash()
        if secret_hash:
            auth_parameters["SECRET_HASH"] = secret_hash
        resp = cognito.initiate_auth(
            ClientId=CLIENT_ID,
            AuthFlow="REFRESH_TOKEN_AUTH",
            AuthParameters=auth_parameters,
        )

        auth = resp.get("AuthenticationResult")
        if not auth:
            _LOGGER.error("Token refresh failed - no AuthenticationResult received")
            raise AuthError(
                "Did not receive AuthenticationResult (refresh failed or unhandled challenge)."
            )

        token = CognitoToken(
            access_token=auth["AccessToken"],
            id_token=auth["IdToken"],
            refresh_token=token.refresh_token,  # reuse the prior refresh token
            expires_at=dt.now() + timedelta(seconds=auth["ExpiresIn"]),
        )
        _LOGGER.debug(
            "Cognito token refresh successful, expires at %s",
            token.expires_at.isoformat(),
        )

        return token


class AuthError(Exception):
    pass


@dataclass
class CognitoToken:
    access_token: str
    id_token: str
    refresh_token: str
    expires_at: dt
