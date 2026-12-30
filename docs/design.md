# 設計ドキュメント

## 1. 目的

FastAPI 0.169.0（2026-12-27）で追加されたネイティブ MCP サポート（`app.mcp()`）について、次の2点を示す。

1. **便利さ**: `@mcp.tool` と `@app.get` を重ねるだけで、同じ関数が REST API と MCP ツールの両方になる。
2. **落とし穴**: FastAPI の依存性（グローバル依存・ルーター依存を含む）は MCP リクエストでは実行されない。`app.mcp()` は既定で認証なし。REST をアプリ全体の依存で守っていても、MCP 側は素通りになる。

脆弱版と修正版の2つのアプリに同じ攻撃を送り、Burp Suite とテストの両方で結果を確かめる。

![architecture](architecture.png)

## 2. 技術スタック

| 種類 | 採用 | 備考 |
|---|---|---|
| 言語 | Python 3.15（3.14 でも CI で確認） | |
| Web / MCP | FastAPI 0.170.4 `[standard,mcp]` | `mcp` extra は `fastmcp-slim` 4.2.12 と `mcp` 2.4.1 を入れる |
| MCP トランスポート | Streamable HTTP（stateless） | `initialize` なしの `POST /mcp` 1回でツールを呼べる |
| 認証 | JWT HS256（PyJWT 2.15.1 / FastMCP `JWTVerifier`） | IdP の代わりに CLI でトークンを発行 |
| バリデーション | Pydantic 2.14 の `Annotated` 型（newtype 方式） | `UserId`, `OrderId` |
| 品質 | pytest / pytest-cov / Ruff / pip-audit | カバレッジ 90% 未満で失敗 |

## 3. モジュール構成

```
src/order_mcp_poc/
├── domain.py          UserId / OrderId / Order（frozen）
├── repository.py      OrderRepository Protocol + InMemoryOrderRepository + seed_orders()
├── service.py         OrderService（所有者スコープ）/ OrderNotFoundError
├── config.py          Settings（ORDER_POC_* / .env、秘密鍵 32 バイト以上）
├── auth.py            TokenVerifier Protocol / JwtCodec / build_mcp_auth()
├── tokens.py          デモ用トークン発行 CLI（python -m order_mcp_poc.tokens alice）
├── web.py             REST 用 Bearer 依存の生成、例外 → HTTP 変換
├── app_vulnerable.py  ⚠️ 意図的に脆弱（ローカル専用）
└── app_secure.py      修正版
attacks/run_attacks.py  A1〜A4 を Burp Proxy 経由で送る（ループバックのみ）
```

外部依存（保存先・トークン検証）は Protocol で抽象化した。テストではスタブに差し替えられる。アプリは `create_app(settings, repository)` のファクトリで作るので、テストから設定とリポジトリを注入できる。

## 4. 脆弱版（app_vulnerable）

現場でよくある、もっともらしい構成にした。

```python
app = FastAPI(dependencies=[Depends(require_owner)])  # REST だけを守る
mcp = app.mcp()  # 認証なし


@mcp.tool
@app.get("/customers/{customer_id}/orders/{order_id}")
def get_customer_order(customer_id: UserId, order_id: OrderId) -> Order: ...
```

- `require_owner` はトークンを検証し、`{customer_id}` がトークンの `sub` と一致するかを確認する。REST ではきちんと効く（401 / 403）。
- MCP では依存が実行されない。さらに、利用者の識別子をツールの**引数**で受け取っているので、誰でも `customer_id="bob"` を指定できる。

## 5. 修正版（app_secure）

修正点は2つ。

1. **`app.mcp(auth=build_mcp_auth(settings))`**: FastMCP の `JWTVerifier` が、REST と同じ秘密鍵・`iss`・`aud`・HS256 で MCP リクエストごとにトークンを検証する。失敗すると `401` と `WWW-Authenticate: Bearer` を返す。
2. **利用者の識別子はトークンから取り出す**: 1つの型で REST と MCP の両方をまかなう。

```python
CurrentUser = Annotated[UserId, Depends(rest_user), TokenClaim("sub")]


@mcp.tool
@app.get("/me/orders/{order_id}")
def get_my_order(order_id: OrderId, user: CurrentUser) -> Order: ...
```

REST では `Depends(rest_user)` が、MCP では `TokenClaim("sub")` が値を解決する。どちらの側でも、クライアントはこの引数を指定できない（MCP の入力スキーマにも現れない）。

## 6. スパイクで分かったこと（2026-12-30、fastapi 0.170.4 / fastmcp 4.2.12）

| # | 内容 | 結果 |
|---|---|---|
| S1 | ツール関数の引数に FastAPI の `Depends()` だけを付ける | FastMCP が**登録時に `TypeError`**。引数が外に漏れることはない（よく守られている） |
| S2 | `FastAPI(dependencies=[...])` | REST 401 / MCP 200。**警告もエラーも出ない** |
| S3 | `APIRouter(dependencies=[...])` | S2 と同じ |
| S4 | stateless Streamable HTTP | `initialize` なしの `tools/call` 1回で応答が返る |
| S5 | `app.mcp(auth=JWTVerifier(...))` | トークンなし・期限切れ・鍵違い・`alg=none` はすべて 401 |
| S6 | 修正版で `user` 引数を注入する | 想定外の引数としてバリデーションエラー |

### ハマりどころ

- `TokenClaim("sub")` は、それ自体が FastMCP の依存として扱われる。`MCPDepends(TokenClaim("sub"))` と包むと `TypeError` になる。`Annotated` に直接並べる。
- FastMCP は、`ToolError` 以外の例外を「Error calling tool」という汎用メッセージに隠す（安全寄りの既定値）。クライアントに見せてよい「見つからない」は、`OrderNotFoundError(ToolError, LookupError)` として表に出し、REST 側では例外ハンドラで 404 に変換した。
- `TestClient` で `/mcp` を叩くときは、`with TestClient(app)` で lifespan を起動しないと、FastMCP のタスクグループが初期化されない。
- Burp MCP 拡張 v1.1.2 の `send_http1_request` は、`text/event-stream` の応答で `Streaming response received` エラーになる。MCP の応答は Burp の Repeater の GUI で確認した。

## 7. セキュリティ上の判断

| 項目 | 判断 |
|---|---|
| 他人の注文 ID | 存在しない注文と**同じエラー**を返す（ID の列挙を防ぐ） |
| JWT | HS256 に固定（`alg=none` やアルゴリズムの差し替えを拒否）。`sub` / `iss` / `aud` / `iat` / `exp` を必須にする。`sub` も `UserId` として検証する |
| 秘密鍵 | `.env`（git 対象外）に置く。32 バイト未満なら起動時に失敗する。`SecretStr` なので `repr` に出ない |
| ログインエンドポイント | 置かない。CLI が IdP の役を担う（攻撃面を減らす） |
| 待ち受け | スクリプトは `127.0.0.1` のみ。攻撃スクリプトもループバック以外を拒否する |
| ホスト検証 | 公開する場合は `FASTAPI_PUBLIC_URL` または `FASTMCP_HTTP_ALLOWED_HOSTS` を設定する |
| 本番での推奨 | HS256 の共有鍵ではなく、IdP の JWKS（RS256/ES256）と `JWTVerifier(jwks_uri=...)` を使う。スコープは `required_scopes` で絞る |
| CI | アクションはコミット SHA で固定。`permissions: contents: read`。`persist-credentials: false` |

## 8. テスト戦略

- **unit**: ドメイン、認証、両アプリ（`TestClient` と FastMCP のインメモリ `Client`）
- **security**: 攻撃 A1〜A4 を生の HTTP で再現する。**脆弱版では攻撃が成功し、修正版では失敗する**ことを両方テストする。攻撃スクリプト自体もテストする。
- **integration**: uvicorn を実際に起動し、FastMCP の HTTP `Client` で呼ぶ。

詳細は [test-plan.md](test-plan.md)、侵入テストの結果は [pentest-report.md](pentest-report.md) を参照。
