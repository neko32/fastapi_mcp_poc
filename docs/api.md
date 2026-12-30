# API 仕様

どちらのアプリも `127.0.0.1:8000` で起動する（同時には1つだけ）。認証は `Authorization: Bearer <JWT>`（HS256）。トークンは `scripts_local/issue_token.(ps1|sh) alice` で発行する。

共通のデータ型:

```json
// Order
{ "id": 2002, "owner": "bob", "item": "Prescription glasses", "quantity": 1, "total_jpy": 32000 }
```

- `UserId`: `^[a-z][a-z0-9_-]{2,31}$`
- `OrderId`: 1 以上の整数

---

## 脆弱版 `order_mcp_poc.app_vulnerable` ⚠️ ローカル専用

### REST（アプリ全体の依存 `require_owner` で保護）

| メソッド | パス | 成功 | エラー |
|---|---|---|---|
| GET | `/customers/{customer_id}/orders` | 200 `Order[]` | 401 トークンなし・不正 / 403 他人の `customer_id` |
| GET | `/customers/{customer_id}/orders/{order_id}` | 200 `Order` | 401 / 403 / 404 `{"detail":"order N not found"}` |

### MCP `POST /mcp`（Streamable HTTP、stateless、**認証なし**）

| ツール | 引数 | 戻り値 |
|---|---|---|
| `list_customer_orders` | `customer_id: UserId` | `{"result": Order[]}` |
| `get_customer_order` | `customer_id: UserId`, `order_id: OrderId` | `Order`（見つからない場合は `isError: true`） |

---

## 修正版 `order_mcp_poc.app_secure`

### REST

| メソッド | パス | 成功 | エラー |
|---|---|---|---|
| GET | `/me/orders` | 200 呼び出し元の `Order[]` | 401 `WWW-Authenticate: Bearer` |
| GET | `/me/orders/{order_id}` | 200 `Order` | 401 / 404（他人の注文も 404） |

### MCP `POST /mcp`（`app.mcp(auth=JWTVerifier(...))`）

ヘッダ `Authorization: Bearer <JWT>` が必須。トークンがない・不正・期限切れ・`alg=none` のときは HTTP 401 と `WWW-Authenticate: Bearer` を返す。

| ツール | 引数 | 戻り値 |
|---|---|---|
| `list_my_orders` | なし | `{"result": Order[]}`（トークンの `sub` の注文だけ） |
| `get_my_order` | `order_id: OrderId` | `Order`（他人の注文は `isError: true`、`order N not found`） |

利用者の識別子は引数ではなく、トークンの `sub` から取り出す。余分な引数（例: `user`）を送ると、ツールのバリデーションエラーになる。

---

## リクエスト例

```http
POST /mcp HTTP/1.1
Host: 127.0.0.1:8000
Accept: application/json, text/event-stream
Content-Type: application/json
Authorization: Bearer eyJhbGciOiJIUzI1NiIs...

{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"get_my_order","arguments":{"order_id":1001}}}
```

```text
HTTP/1.1 200 OK
content-type: text/event-stream

event: message
data: {"jsonrpc":"2.0","id":1,"result":{"content":[...],"isError":false,"structuredContent":{"id":1001,"owner":"alice",...}}}
```

FastMCP CLI からも呼べる:

```bash
uv run fastmcp list http://127.0.0.1:8000/mcp            # 脆弱版: トークンなしで一覧が見える
```
