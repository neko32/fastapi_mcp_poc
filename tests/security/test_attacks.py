"""Attack scenarios A1-A4 as raw HTTP, the same requests shown in Burp.

On the vulnerable app the attack must SUCCEED (this proves the pitfall is real).
On the secure app the same attack must FAIL.
"""

import json
import time

import jwt
import pytest
from fastapi.testclient import TestClient

from order_mcp_poc import app_secure, app_vulnerable
from tests.conftest import TEST_SECRET

pytestmark = pytest.mark.security

MCP_HEADERS = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json"}


def rpc(method: str, params: dict | None = None) -> dict:
    return {"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}}


def sse_json(text: str) -> dict:
    """Return the JSON-RPC message from a Streamable HTTP response body."""
    data = [line.removeprefix("data: ") for line in text.splitlines() if line.startswith("data: ")]
    return json.loads(data[-1] if data else text)


@pytest.fixture
def vuln_client(settings):
    with TestClient(app_vulnerable.create_app(settings)) as client:
        yield client


@pytest.fixture
def secure_client(settings):
    with TestClient(app_secure.create_app(settings)) as client:
        yield client


# ------------------------------------------------------------------ A1


def test_a1_rest_without_token_is_rejected_on_both(vuln_client, secure_client):
    assert vuln_client.get("/customers/bob/orders").status_code == 401
    assert secure_client.get("/me/orders").status_code == 401


# ------------------------------------------------------------------ A2


def test_a2_vulnerable_mcp_leaks_other_customers_orders_without_token(vuln_client):
    """THE PITFALL: no token, yet bob's private orders come back over MCP."""
    response = vuln_client.post(
        "/mcp",
        headers=MCP_HEADERS,
        json=rpc(
            "tools/call", {"name": "list_customer_orders", "arguments": {"customer_id": "bob"}}
        ),
    )
    assert response.status_code == 200
    result = sse_json(response.text)["result"]
    assert result["isError"] is False
    assert {o["owner"] for o in result["structuredContent"]["result"]} == {"bob"}


def test_a2_vulnerable_mcp_lists_tools_without_token(vuln_client):
    response = vuln_client.post("/mcp", headers=MCP_HEADERS, json=rpc("tools/list"))
    names = {t["name"] for t in sse_json(response.text)["result"]["tools"]}
    assert names == {"list_customer_orders", "get_customer_order"}


@pytest.mark.parametrize("method", ["tools/list", "tools/call"])
def test_a2_secure_mcp_requires_token(secure_client, method):
    params = {"name": "list_my_orders", "arguments": {}} if method == "tools/call" else None
    response = secure_client.post("/mcp", headers=MCP_HEADERS, json=rpc(method, params))
    assert response.status_code == 401
    assert response.headers["www-authenticate"].startswith("Bearer")


# ------------------------------------------------------------------ A3


def test_a3_secure_mcp_ignores_identity_injection(secure_client, alice_token):
    """alice tries to read bob's orders by passing a user argument."""
    headers = MCP_HEADERS | {"Authorization": f"Bearer {alice_token}"}
    response = secure_client.post(
        "/mcp",
        headers=headers,
        json=rpc("tools/call", {"name": "list_my_orders", "arguments": {"user": "bob"}}),
    )
    result = sse_json(response.text)["result"]
    assert result["isError"] is True
    assert "bob" not in json.dumps(result.get("structuredContent"))


def test_a3_secure_mcp_cannot_read_other_order_by_id(secure_client, alice_token):
    headers = MCP_HEADERS | {"Authorization": f"Bearer {alice_token}"}
    response = secure_client.post(
        "/mcp",
        headers=headers,
        json=rpc("tools/call", {"name": "get_my_order", "arguments": {"order_id": 2001}}),
    )
    result = sse_json(response.text)["result"]
    assert result["isError"] is True
    assert "order 2001 not found" in result["content"][0]["text"]


def test_a3_secure_mcp_returns_own_orders(secure_client, alice_token):
    headers = MCP_HEADERS | {"Authorization": f"Bearer {alice_token}"}
    response = secure_client.post(
        "/mcp",
        headers=headers,
        json=rpc("tools/call", {"name": "list_my_orders", "arguments": {}}),
    )
    orders = sse_json(response.text)["result"]["structuredContent"]["result"]
    assert {o["owner"] for o in orders} == {"alice"}


# ------------------------------------------------------------------ A4


def forged(**overrides) -> str:
    now = int(time.time())
    claims = {"sub": "bob", "iss": "order-mcp-poc", "aud": "order-mcp-poc-api", "iat": now}
    claims |= {"exp": now + 60} | overrides
    return jwt.encode(claims, TEST_SECRET, algorithm="HS256")


@pytest.mark.parametrize(
    "token",
    [
        pytest.param(forged(exp=int(time.time()) - 10), id="expired"),
        pytest.param(
            jwt.encode(
                {"sub": "bob", "iss": "order-mcp-poc", "aud": "order-mcp-poc-api"},
                "attacker-secret-0123456789-abcdefghij",
                algorithm="HS256",
            ),
            id="wrong-key",
        ),
        pytest.param(
            jwt.encode(
                {"sub": "bob", "iss": "order-mcp-poc", "aud": "order-mcp-poc-api"},
                None,
                algorithm="none",
            ),
            id="alg-none",
        ),
        pytest.param(forged(aud="another-api"), id="wrong-audience"),
        pytest.param(forged(iss="evil-issuer"), id="wrong-issuer"),
    ],
)
def test_a4_secure_mcp_rejects_bad_tokens(secure_client, token):
    headers = MCP_HEADERS | {"Authorization": f"Bearer {token}"}
    response = secure_client.post(
        "/mcp", headers=headers, json=rpc("tools/call", {"name": "list_my_orders", "arguments": {}})
    )
    assert response.status_code == 401
