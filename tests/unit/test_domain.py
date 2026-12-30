"""Domain, repository and service tests (D-*, R-*, S-0*)."""

import pytest
from pydantic import TypeAdapter, ValidationError

from order_mcp_poc.domain import Order, OrderId, UserId
from order_mcp_poc.repository import InMemoryOrderRepository, OrderRepository, seed_orders
from order_mcp_poc.service import OrderNotFoundError, OrderService

USER = TypeAdapter(UserId)
ORDER_ID = TypeAdapter(OrderId)


def make_order(order_id: int, owner: str) -> Order:
    return Order(id=order_id, owner=owner, item="apple", quantity=1, total_jpy=100)


@pytest.mark.parametrize("value", ["alice", "bob_2", "abc", "a" * 32, "x-y"])
def test_d01_valid_user_ids(value):
    """D-01"""
    assert USER.validate_python(value) == value


@pytest.mark.parametrize("value", ["", "ab", "Alice", "1abc", "a" * 33, "../admin", "al ice"])
def test_d02_invalid_user_ids(value):
    """D-02"""
    with pytest.raises(ValidationError):
        USER.validate_python(value)


@pytest.mark.parametrize(("value", "ok"), [(1, True), (999, True), (0, False), (-1, False)])
def test_d03_order_id(value, ok):
    """D-03"""
    if ok:
        assert ORDER_ID.validate_python(value) == value
    else:
        with pytest.raises(ValidationError):
            ORDER_ID.validate_python(value)


def test_d04_order_constraints_and_frozen():
    """D-04"""
    order = make_order(1, "alice")
    with pytest.raises(ValidationError):
        order.quantity = 5  # type: ignore[misc]
    with pytest.raises(ValidationError):
        Order(id=1, owner="alice", item="apple", quantity=0, total_jpy=100)
    with pytest.raises(ValidationError):
        Order(id=1, owner="alice", item="apple", quantity=1, total_jpy=-1)


def test_r01_get():
    """R-01"""
    repo = InMemoryOrderRepository([make_order(1, "alice")])
    assert repo.get(1) == make_order(1, "alice")
    assert repo.get(2) is None


def test_r02_list_by_owner_sorted():
    """R-02"""
    repo = InMemoryOrderRepository(
        [make_order(3, "alice"), make_order(2, "bob"), make_order(1, "alice")]
    )
    assert [o.id for o in repo.list_by_owner("alice")] == [1, 3]
    assert repo.list_by_owner("carol") == []


def test_repository_satisfies_protocol_and_seed_has_two_users():
    repo = InMemoryOrderRepository(seed_orders())
    assert isinstance(repo, OrderRepository)
    assert repo.list_by_owner("alice")
    assert repo.list_by_owner("bob")


class StubRepository:
    """Stub showing the service depends only on the protocol."""

    def __init__(self) -> None:
        self.calls: list[str] = []

    def get(self, order_id: int) -> Order | None:
        self.calls.append(f"get:{order_id}")
        return make_order(order_id, "bob") if order_id == 2 else None

    def list_by_owner(self, owner: str) -> list[Order]:
        self.calls.append(f"list:{owner}")
        return [make_order(1, owner)]


def test_s01_list_orders_delegates_to_repo():
    """S-01"""
    stub = StubRepository()
    assert [o.owner for o in OrderService(stub).list_orders("alice")] == ["alice"]
    assert stub.calls == ["list:alice"]


def test_s02_other_users_order_is_indistinguishable_from_missing():
    """S-02"""
    service = OrderService(StubRepository())
    assert service.get_order("bob", 2).owner == "bob"
    with pytest.raises(OrderNotFoundError) as other:
        service.get_order("alice", 2)
    with pytest.raises(OrderNotFoundError) as missing:
        service.get_order("alice", 99)
    assert str(other.value) == "order 2 not found"
    assert str(missing.value) == "order 99 not found"
