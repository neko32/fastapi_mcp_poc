"""Business logic shared by the REST endpoints and the MCP tools."""

from fastmcp.exceptions import ToolError

from order_mcp_poc.domain import Order
from order_mcp_poc.repository import OrderRepository


class OrderNotFoundError(ToolError, LookupError):
    """Raised for missing orders and for orders owned by someone else (same message).

    It is a ``ToolError`` so FastMCP shows this safe message to MCP clients instead of
    masking it; any other exception is still masked. REST maps it to 404.
    """


class OrderService:
    """Owner-scoped order queries."""

    def __init__(self, repository: OrderRepository) -> None:
        self._repository = repository

    def list_orders(self, owner: str) -> list[Order]:
        """Return the owner's orders."""
        return self._repository.list_by_owner(owner)

    def get_order(self, owner: str, order_id: int) -> Order:
        """Return one of the owner's orders.

        Another user's order raises the same error as a missing one, so ids cannot be probed.
        """
        order = self._repository.get(order_id)
        if order is None or order.owner != owner:
            msg = f"order {order_id} not found"
            raise OrderNotFoundError(msg)
        return order
