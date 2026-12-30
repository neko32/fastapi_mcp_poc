# テスト計画（期待される挙動一覧）

担当: ぐんまちゃん（QE）。実装より先に作成し、各テストはこの ID を docstring に記載する。

## ドメイン（unit）

| ID | 対象 | 期待される挙動 |
|---|---|---|
| D-01 | `UserId` | `alice` / `bob_2` など英小文字始まり 3〜32 文字は有効 |
| D-02 | `UserId` | 空文字・大文字始まり・記号・33 文字以上・`../admin` は `ValidationError` |
| D-03 | `OrderId` | 1 以上の整数のみ有効。0・負数は `ValidationError` |
| D-04 | `Order` | 数量 1 以上・金額 0 以上。イミュータブル（frozen） |
| R-01 | `InMemoryOrderRepository.get` | 存在する ID → `Order`、存在しない ID → `None` |
| R-02 | `InMemoryOrderRepository.list_by_owner` | 所有者の注文だけを ID 昇順で返す。該当なしは空リスト |
| S-01 | `OrderService.list_orders` | 指定ユーザーの注文のみ |
| S-02 | `OrderService.get_order` | 他人の注文 ID は **存在しない注文と同じ** `OrderNotFoundError`（ID 列挙対策） |

## 認証（unit）

| ID | 期待される挙動 |
|---|---|
| A-01 | 発行したトークンを検証すると `sub` / `iss` / `aud` / `exp` が取り出せる |
| A-02 | 期限切れ・署名鍵違い・`alg=none`・`iss` 違い・`aud` 違い・`sub` 欠落・`sub` が `UserId` 不正 → `InvalidTokenError` |
| A-03 | 設定: シークレットが 32 バイト未満なら起動時に `ValidationError` |

## アプリ（unit: TestClient / FastMCP インメモリ Client）

| ID | アプリ | 期待される挙動 |
|---|---|---|
| V-01 | 脆弱版 REST | トークンなし → 401、他人の `customer_id` → 403、本人 → 200 |
| V-02 | 脆弱版 MCP | `tools/list` に `list_customer_orders(customer_id)` / `get_customer_order(...)` が見える |
| S-10 | 修正版 REST | トークンなし → 401、本人 → 自分の注文のみ、他人の注文 ID → 404 |
| S-11 | 修正版 MCP | ツールの入力スキーマにユーザー識別子が **存在しない** |

## セキュリティ回帰（security: 実 HTTP / Burp で見せる攻撃と同一）

| ID | 攻撃 | 脆弱版 | 修正版 |
|---|---|---|---|
| A1 | トークンなしで REST | 401 | 401 |
| A2 | トークンなしで MCP `tools/call` | **200 + 他人の注文（攻撃成功）** | 401 |
| A3 | alice のトークンで MCP 引数に bob を注入 | （認証なしで成功するため対象外） | 引数エラー（攻撃失敗） |
| A4 | 改ざん / 期限切れ / `alg=none` の JWT で MCP | — | 401 |

## 統合（integration: uvicorn を実起動）

| ID | 期待される挙動 |
|---|---|
| I-01 | 両アプリを別ポートで起動し、FastMCP の HTTP Client で `list_tools` / `call_tool` が動く |
| I-02 | 修正版は Bearer トークン付き Client で自分の注文だけ取得できる |
