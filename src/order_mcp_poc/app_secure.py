"""The fixed version of ``app_vulnerable``.

Two changes:

1. ``app.mcp(auth=...)`` makes FastMCP verify the same JWT on every MCP request.
2. The user's identity comes from the verified token, never from a tool argument.
   One ``Annotated`` type serves both entrances: ``Depends`` for REST and
   ``TokenClaim("sub")`` for MCP.

Run: ``uvicorn --factory order_mcp_poc.app_secure:create_app --host 127.0.0.1``
"""

from typing import Annotated

from fastapi import Depends, FastAPI
from fastmcp.dependencies import TokenClaim

from order_mcp_poc.auth import Claims, JwtCodec, build_mcp_auth
from order_mcp_poc.config import Settings
from order_mcp_poc.domain import Order, OrderId, UserId
from order_mcp_poc.repository import InMemoryOrderRepository, OrderRepository, seed_orders
from order_mcp_poc.service import OrderService
from order_mcp_poc.web import register_error_handlers, rest_claims_dependency


def create_app(
    settings: Settings | None = None, repository: OrderRepository | None = None
) -> FastAPI:
    """Build the secure app. Arguments exist so tests can inject stubs."""
    settings = settings or Settings()
    service = OrderService(repository or InMemoryOrderRepository(seed_orders()))
    rest_claims = rest_claims_dependency(JwtCodec(settings))

    def rest_user(claims: Annotated[Claims, Depends(rest_claims)]) -> str:
        return claims.sub

    # REST resolves Depends(rest_user); FastMCP resolves TokenClaim("sub").
    # Clients cannot supply this argument on either side.
    current_user = Annotated[UserId, Depends(rest_user), TokenClaim("sub")]

    app = FastAPI(title="Order API (secure)", version="0.1.0")
    mcp = app.mcp(auth=build_mcp_auth(settings))  # MCP verifies the JWT itself
    app.state.mcp = mcp
    register_error_handlers(app)

    @mcp.tool
    @app.get("/me/orders")
    def list_my_orders(user: current_user) -> list[Order]:
        """List the caller's own orders."""
        return service.list_orders(user)

    @mcp.tool
    @app.get("/me/orders/{order_id}")
    def get_my_order(order_id: OrderId, user: current_user) -> Order:
        """Get one of the caller's own orders."""
        return service.get_order(user, order_id)

    return app
