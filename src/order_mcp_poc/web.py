"""Pieces shared by both apps: REST bearer auth and error mapping."""

from collections.abc import Callable
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from order_mcp_poc.auth import Claims, InvalidTokenError, TokenVerifier
from order_mcp_poc.service import OrderNotFoundError

_bearer = HTTPBearer(auto_error=False)
_UNAUTHORIZED = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="invalid or missing bearer token",
    headers={"WWW-Authenticate": "Bearer"},
)


def rest_claims_dependency(verifier: TokenVerifier) -> Callable[..., Claims]:
    """Build a FastAPI dependency that verifies the bearer token (REST only)."""

    def rest_claims(
        credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
    ) -> Claims:
        if credentials is None:
            raise _UNAUTHORIZED
        try:
            return verifier.verify(credentials.credentials)
        except InvalidTokenError as exc:
            raise _UNAUTHORIZED from exc

    return rest_claims


def register_error_handlers(app: FastAPI) -> None:
    """Map domain errors to HTTP. MCP tools surface the same errors as tool errors."""

    @app.exception_handler(OrderNotFoundError)
    async def _not_found(_: Request, exc: OrderNotFoundError) -> JSONResponse:
        return JSONResponse(status_code=status.HTTP_404_NOT_FOUND, content={"detail": str(exc)})
