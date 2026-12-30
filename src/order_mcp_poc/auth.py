"""JWT (HS256) issuing and verification.

``JwtCodec`` is what the REST side uses. ``build_mcp_auth`` configures FastMCP's own
verifier with the same secret, issuer and audience so both entrances accept the same token.
"""

import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol, runtime_checkable

import jwt
from fastmcp.server.auth.providers.jwt import JWTVerifier
from pydantic import TypeAdapter, ValidationError

from order_mcp_poc.config import Settings
from order_mcp_poc.domain import UserId

ALGORITHM = "HS256"
_USER_ID = TypeAdapter(UserId)


class InvalidTokenError(Exception):
    """The bearer token is missing, malformed, expired, or not ours."""


@dataclass(frozen=True)
class Claims:
    """Verified token claims."""

    sub: str
    issued_at: int
    expires_at: int


@runtime_checkable
class TokenVerifier(Protocol):
    """Anything that turns a bearer token into verified claims."""

    def verify(self, token: str) -> Claims:
        """Return the claims or raise ``InvalidTokenError``."""
        ...


class JwtCodec:
    """Issues and verifies HS256 JWTs. Stands in for an identity provider in this POC."""

    def __init__(self, settings: Settings, clock: Callable[[], float] = time.time) -> None:
        self._secret = settings.jwt_secret.get_secret_value()
        self._issuer = settings.jwt_issuer
        self._audience = settings.jwt_audience
        self._ttl = settings.jwt_ttl_seconds
        self._clock = clock

    def issue(self, sub: str) -> str:
        """Mint a token for a valid user id."""
        now = int(self._clock())
        claims = {
            "sub": _USER_ID.validate_python(sub),
            "iss": self._issuer,
            "aud": self._audience,
            "iat": now,
            "exp": now + self._ttl,
        }
        return jwt.encode(claims, self._secret, algorithm=ALGORITHM)

    def verify(self, token: str) -> Claims:
        """Verify signature, algorithm, issuer, audience, expiry and subject format."""
        try:
            decoded = jwt.decode(
                token,
                self._secret,
                algorithms=[ALGORITHM],
                issuer=self._issuer,
                audience=self._audience,
                options={"require": ["sub", "iss", "aud", "iat", "exp"]},
            )
            sub = _USER_ID.validate_python(decoded["sub"])
        except (jwt.PyJWTError, ValidationError) as exc:
            raise InvalidTokenError(str(exc)) from exc
        return Claims(sub=sub, issued_at=decoded["iat"], expires_at=decoded["exp"])


def build_mcp_auth(settings: Settings) -> JWTVerifier:
    """FastMCP auth provider that accepts exactly the tokens ``JwtCodec`` issues."""
    return JWTVerifier(
        public_key=settings.jwt_secret.get_secret_value(),
        algorithm=ALGORITHM,
        issuer=settings.jwt_issuer,
        audience=settings.jwt_audience,
    )
