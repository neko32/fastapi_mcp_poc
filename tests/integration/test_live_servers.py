"""I-01/I-02: start both apps with uvicorn and talk to them over real HTTP."""

import os
import socket
import subprocess
import sys
import time
from collections.abc import Iterator

import httpx
import pytest
from fastmcp import Client
from fastmcp.exceptions import ToolError
from mcp.shared.exceptions import MCPError

from order_mcp_poc.auth import JwtCodec
from tests.conftest import TEST_SECRET

pytestmark = pytest.mark.integration


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def serve(module: str) -> Iterator[str]:
    port = free_port()
    env = os.environ | {"ORDER_POC_JWT_SECRET": TEST_SECRET}
    cmd = [
        sys.executable,
        "-m",
        "uvicorn",
        "--factory",
        f"order_mcp_poc.{module}:create_app",
        "--host",
        "127.0.0.1",
        "--port",
        str(port),
        "--log-level",
        "warning",
    ]
    proc = subprocess.Popen(cmd, env=env)  # noqa: S603 - fixed argv, no shell
    base = f"http://127.0.0.1:{port}"
    try:
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            try:
                httpx.get(f"{base}/openapi.json", timeout=1)
                break
            except httpx.TransportError:
                time.sleep(0.2)
        else:
            pytest.fail(f"{module} did not start")
        yield base
    finally:
        proc.terminate()
        proc.wait(timeout=10)


@pytest.fixture(scope="module")
def vulnerable_url() -> Iterator[str]:
    yield from serve("app_vulnerable")


@pytest.fixture(scope="module")
def secure_url() -> Iterator[str]:
    yield from serve("app_secure")


async def test_i01_vulnerable_over_http(vulnerable_url):
    async with httpx.AsyncClient() as http:
        assert (await http.get(f"{vulnerable_url}/customers/bob/orders")).status_code == 401
    async with Client(f"{vulnerable_url}/mcp") as client:
        assert {t.name for t in await client.list_tools()} == {
            "list_customer_orders",
            "get_customer_order",
        }
        result = await client.call_tool("list_customer_orders", {"customer_id": "bob"})
    assert {o["owner"] for o in result.structured_content["result"]} == {"bob"}


async def test_i02_secure_over_http(secure_url, settings):
    token = JwtCodec(settings).issue("alice")
    async with Client(f"{secure_url}/mcp", auth=token) as client:
        result = await client.call_tool("list_my_orders", {})
        assert {o["owner"] for o in result.structured_content["result"]} == {"alice"}
        with pytest.raises(ToolError, match="order 2001 not found"):
            await client.call_tool("get_my_order", {"order_id": 2001})
    async with httpx.AsyncClient() as http:
        rest = await http.get(
            f"{secure_url}/me/orders", headers={"Authorization": f"Bearer {token}"}
        )
    assert [o["id"] for o in rest.json()] == [1001, 1002]


async def test_i02_secure_rejects_anonymous_client(secure_url):
    with pytest.raises(MCPError):
        async with Client(f"{secure_url}/mcp") as client:
            await client.list_tools()
    async with httpx.AsyncClient() as http:
        raw = await http.post(
            f"{secure_url}/mcp",
            headers={"Accept": "application/json, text/event-stream"},
            json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
        )
    assert raw.status_code == 401
