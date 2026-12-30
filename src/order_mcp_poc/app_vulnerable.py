"""⚠️ INTENTIONALLY VULNERABLE. For local demos only. Do not deploy. ⚠️

A common, reasonable-looking FastAPI setup:

* authentication and ownership are enforced once, as an app-wide dependency;
* each path operation is also exposed as an MCP tool by stacking ``@mcp.tool``.

The REST API is protected. The MCP endpoint is not: FastAPI dependencies, including
global ones, do not run for MCP requests, and ``app.mcp()`` has no auth by default.
Anyone who can reach ``/mcp`` can read every customer's orders.

Run: ``uvicorn --factory order_mcp_poc.app_vulnerable:create_app --host 127.0.0.1``
"""

from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Request, status

from order_mcp_poc.auth import Claims, JwtCodec
from order_mcp_poc.config import Settings
from order_mcp_poc.domain import Order, OrderId, UserId
from order_mcp_poc.repository import InMemoryOrderRepository, OrderRepository, seed_orders
from order_mcp_poc.service import OrderService
from order_mcp_poc.web import register_error_handlers, rest_claims_dependency


def create_app(
    settings: Settings | None = None, repository: OrderRepository | None = None
) -> FastAPI:
    """Build the vulnerable app. Arguments exist so tests can inject stubs."""
    settings = settings or Settings()
    service = OrderService(repository or InMemoryOrderRepository(seed_orders()))
    rest_claims = rest_claims_dependency(JwtCodec(settings))

    def require_owner(request: Request, claims: Annotated[Claims, Depends(rest_claims)]) -> None:
        """Global guard: valid token, and the token's user must match {customer_id}."""
        customer_id = request.path_params.get("customer_id")
        if customer_id is not None and customer_id != claims.sub:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="forbidden")

    app = FastAPI(
        title="Order API (VULNERABLE demo)",
        version="0.1.0",
        dependencies=[Depends(require_owner)],  # protects REST only!
    )
    mcp = app.mcp()  # no auth=... -> anyone can call the tools
    app.state.mcp = mcp
    register_error_handlers(app)

    @mcp.tool
    @app.get("/customers/{customer_id}/orders")
    def list_customer_orders(customer_id: UserId) -> list[Order]:
        """List a customer's orders."""
        return service.list_orders(customer_id)

    @mcp.tool
    @app.get("/customers/{customer_id}/orders/{order_id}")
    def get_customer_order(customer_id: UserId, order_id: OrderId) -> Order:
        """Get one of a customer's orders."""
        return service.get_order(customer_id, order_id)

    return app
