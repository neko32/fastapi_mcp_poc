# FastAPI native MCP: convenient, with one auth pitfall

A proof of concept for the MCP support added in **FastAPI 0.169.0** (`app.mcp()`, Dec 27, 2026).

Stacking `@mcp.tool` on a path operation turns the same Python function into both a REST endpoint and an MCP tool that AI agents can call. That is very convenient. The catch: **FastAPI dependencies, including app-wide and router-level ones, do not run for MCP requests**, and `app.mcp()` has no authentication by default. FastAPI's docs say so, but nothing warns you at runtime, so an app whose REST API is fully protected can still expose all of its data over `/mcp`.

This repo reproduces the problem, attacks it with Burp Suite, and fixes it.

![architecture](docs/architecture.png)

| | REST without token | MCP without token |
|---|---|---|
| `app_vulnerable` (app-wide JWT dependency + `app.mcp()`) | 401 | **200, another customer's orders** |
| `app_secure` (`app.mcp(auth=JWTVerifier(...))` + `TokenClaim("sub")`) | 401 | 401 |

> ⚠️ `app_vulnerable` is intentionally insecure. Run it on `127.0.0.1` only.

## The fix in a few lines

```python
mcp = app.mcp(auth=JWTVerifier(public_key=secret, algorithm="HS256", issuer=ISS, audience=AUD))

# One type, two entrances: REST resolves Depends, MCP resolves TokenClaim.
CurrentUser = Annotated[UserId, Depends(rest_user), TokenClaim("sub")]


@mcp.tool
@app.get("/me/orders/{order_id}")
def get_my_order(order_id: OrderId, user: CurrentUser) -> Order:
    return service.get_order(user, order_id)
```

1. Pass `auth=` to `app.mcp()`.
2. Take the user's identity from the verified token, never from a tool argument.

## Quick start

Requires [uv](https://docs.astral.sh/uv/). Windows: use the `.ps1` scripts. Linux/macOS: use the `.sh` scripts.

```bash
./scripts_local/setup.sh                 # uv sync + .env with a random JWT secret
./scripts_local/run_vulnerable.sh        # or run_secure.sh, on 127.0.0.1:8000
./scripts_local/run_attacks.sh vulnerable --no-proxy   # drop --no-proxy to go through Burp (127.0.0.1:8080)
./scripts_local/issue_token.sh alice     # demo JWT
./scripts_local/test.sh                  # ruff, pytest + coverage, pip-audit
```

```text
== VULNERABLE ==
[A1] GET /customers/bob/orders (no token)          -> 401
[A2] MCP list_customer_orders(bob) (no token)      -> 200  DATA: bob's orders
== SECURE ==
[A2] MCP list_my_orders (no token)                 -> 401
[A3] alice injects user=bob / asks for bob's order -> tool error
[A4] expired / wrong-key / alg=none JWT            -> 401
[OK] alice                                         -> 200  alice's orders only
```

## What else we found

- FastMCP **rejects** tool parameters that use only FastAPI's `Depends()` (a `TypeError` at registration), so they cannot leak into the tool schema. That part is well protected.
- `TokenClaim("sub")` goes straight into `Annotated`. Wrapping it in `fastmcp.dependencies.Depends(...)` fails.
- FastMCP masks exceptions other than `ToolError` as "Error calling tool". Raise `ToolError` for messages clients may see.
- The MCP endpoint is stateless Streamable HTTP: one `POST /mcp` with `tools/call` is enough, no handshake.

## Responsible use

`app_vulnerable` and `attacks/` are here so you can reproduce the findings and check your own apps for the same misconfiguration. Use them only against systems you own or are explicitly authorized to test. The attack script refuses non-loopback targets, and the vulnerable app should only ever listen on `127.0.0.1`.

## Project layout

```
src/order_mcp_poc/   domain, repository (Protocol), service, auth (JWT), app_vulnerable, app_secure
attacks/             attack scenarios A1-A4 (loopback targets only)
tests/               unit, security (attacks must succeed on vulnerable, fail on secure), integration (real uvicorn)
scripts_local/       setup / run / attack / token / test scripts (.ps1 and .sh)
docs/                design.md, api.md, test-plan.md, pentest-report.md, dependencies.html, coverage/
```

65 tests, 95% coverage (100% for the app package), Ruff clean, pip-audit clean. CI runs on Python 3.14 and 3.15.

## Docs

- [Design](docs/design.md) (Japanese)
- [API](docs/api.md) (Japanese)
- [Pentest report](docs/pentest-report.md)
- [Test plan](docs/test-plan.md) (Japanese)
- [Dependencies](docs/dependencies.html) (Japanese)

## License

MIT
