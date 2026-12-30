"""Order storage behind a protocol so tests can swap in stubs."""

from collections.abc import Iterable
from typing import Protocol, runtime_checkable

from order_mcp_poc.domain import Order


@runtime_checkable
class OrderRepository(Protocol):
    """Read access to orders."""

    def get(self, order_id: int) -> Order | None:
        """Return the order, or ``None`` if it does not exist."""
        ...

    def list_by_owner(self, owner: str) -> list[Order]:
        """Return the owner's orders sorted by id."""
        ...


class InMemoryOrderRepository:
    """Dictionary-backed repository for the POC."""

    def __init__(self, orders: Iterable[Order]) -> None:
        self._orders = {o.id: o for o in orders}

    def get(self, order_id: int) -> Order | None:
        return self._orders.get(order_id)

    def list_by_owner(self, owner: str) -> list[Order]:
        return sorted((o for o in self._orders.values() if o.owner == owner), key=lambda o: o.id)


def seed_orders() -> list[Order]:
    """Demo data: two customers whose orders must stay private to each other."""
    return [
        Order(id=1001, owner="alice", item="Mechanical keyboard", quantity=1, total_jpy=18800),
        Order(id=1002, owner="alice", item="USB-C cable", quantity=3, total_jpy=2970),
        Order(
            id=2001, owner="bob", item="Noise-cancelling headphones", quantity=1, total_jpy=39800
        ),
        Order(id=2002, owner="bob", item="Prescription glasses", quantity=1, total_jpy=32000),
    ]
