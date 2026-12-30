"""App-level tests with TestClient (REST) and FastMCP's in-memory Client (V-*, S-1*)."""

import pytest
from fastapi.testclient import TestClient
from fastmcp import Client
from fastmcp.exceptions import ToolError

from order_mcp_poc import app_secure, app_vulnerable
from order_mcp_poc.domain import Order
from order_mcp_poc.repository import InMemoryOrderRepository


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def repo() -> InMemoryOrderRepository:
    return InMemoryOrderRepository(
        [
            Order(id=1, owner="alice", item="apple", quantity=1, total_jpy=100),
            Order(id=2, owner="bob", item="banana", quantity=2, total_jpy=200),
        ]
    )


# ------------------------------------------------------------------ vulnerable


@pytest.fixture
def vuln(settings, repo):
    return app_vulnerable.create_app(settings, repo)


def test_v01_rest_is_protected(vuln, alice_token):
    """V-01"""
    client = TestClient(vuln)
    no_token = client.get("/customers/bob/orders")
    assert no_token.status_code == 401
    assert no_token.headers["www-authenticate"] == "Bearer"
    assert client.get("/customers/bob/orders", headers=bearer("garbage")).status_code == 401
    assert client.get("/customers/bob/orders", headers=bearer(alice_token)).status_code == 403
    mine = client.get("/customers/alice/orders", headers=bearer(alice_token))
    assert mine.status_code == 200
    assert [o["id"] for o in mine.json()] == [1]
    one = client.get("/customers/alice/orders/1", headers=bearer(alice_token))
    assert one.json()["item"] == "apple"
    missing = client.get("/customers/alice/orders/2", headers=bearer(alice_token))
    assert missing.status_code == 404
    assert missing.json() == {"detail": "order 2 not found"}


async def test_v02_mcp_tools_take_customer_id(vuln):
    """V-02: the tools are listed and identity is a client-supplied argument."""
    async with Client(vuln.state.mcp) as client:
        tools = {t.name: t for t in await client.list_tools()}
    assert set(tools) == {"list_customer_orders", "get_customer_order"}
    assert "customer_id" in tools["list_customer_orders"].input_schema["properties"]


async def test_v02_mcp_reports_missing_order_as_tool_error(vuln):
    async with Client(vuln.state.mcp) as client:
        with pytest.raises(ToolError, match="order 1 not found"):
            await client.call_tool("get_customer_order", {"customer_id": "bob", "order_id": 1})


# ------------------------------------------------------------------ secure


@pytest.fixture
def secure(settings, repo):
    return app_secure.create_app(settings, repo)


def test_s10_rest_returns_only_own_orders(secure, alice_token, bob_token):
    """S-10"""
    client = TestClient(secure)
    assert client.get("/me/orders").status_code == 401
    assert client.get("/me/orders", headers=bearer("garbage")).status_code == 401
    assert [o["id"] for o in client.get("/me/orders", headers=bearer(alice_token)).json()] == [1]
    assert [o["id"] for o in client.get("/me/orders", headers=bearer(bob_token)).json()] == [2]
    assert client.get("/me/orders/2", headers=bearer(alice_token)).status_code == 404
    assert client.get("/me/orders/1", headers=bearer(alice_token)).json()["item"] == "apple"


async def test_s11_mcp_tools_have_no_identity_argument(secure):
    """S-11: identity comes from the token, never from tool arguments."""
    async with Client(secure.state.mcp) as client:
        tools = {t.name: t for t in await client.list_tools()}
    assert set(tools) == {"list_my_orders", "get_my_order"}
    assert tools["list_my_orders"].input_schema.get("properties", {}) == {}
    assert set(tools["get_my_order"].input_schema["properties"]) == {"order_id"}


def test_secure_app_uses_mcp_auth(secure):
    assert secure.state.mcp.auth is not None


def test_vulnerable_app_has_no_mcp_auth(vuln):
    assert vuln.state.mcp.auth is None


def test_default_factories_use_seed_data(monkeypatch, settings):
    monkeypatch.setenv("ORDER_POC_JWT_SECRET", settings.jwt_secret.get_secret_value())
    for module in (app_vulnerable, app_secure):
        assert module.create_app().title.startswith("Order API")
