# shared モジュール設計方針

`shared/` 配下のモジュール設計方針について説明します。

## 設計判断基準

### クラスベース vs 関数ベース

**判断基準: 状態を持つかどうか**

| 条件 | 推奨スタイル |
|------|--------------|
| 状態（インスタンス変数）を持つ | クラスベース |
| ステートレスな操作 | 関数ベース |

---

## 各モジュールの分類

### クラスベース（状態を持つ）

| ファイル | クラス名 | 保持する状態 |
|----------|----------|--------------|
| `base_handler.py` | `BaseHandler` | `logger`, `exception_handler` |
| `log_utils.py` | `ContextualLogger` | `_context`（会社コード、スキーマ等） |
| `exception_handler.py` | `ExceptionHandler` | `_handlers`（例外ハンドラー登録リスト） |
| `exceptions.py` | `BatchError` 等 | `message`, `error_code`, `details` |

### 関数ベース（ステートレス）

| ファイル | 主要関数 | 理由 |
|----------|----------|------|
| `db_connection.py` | `get_cursor()`, `transaction()` | 呼び出しごとに接続を作成・破棄 |
| `sql_loader.py` | `load_sql()`, `execute_sql_file()` | 純粋関数（入力→出力） |
| `secret_manager.py` | `get_db_config()` | ステートレス取得操作 |
| `response.py` | `success_response()`, `error_response()` | 純粋関数（入力→出力） |

---

## 設計の詳細

### BaseHandler（クラスベース）

```python
class BaseHandler(ABC):
    def __init__(self):
        self.logger = logger              # 状態: ロガーインスタンス
        self.exception_handler = ...      # 状態: 例外ハンドラー

    def __call__(self, event, context):
        # Template Method パターン
        ...
```

**理由**:
- ライフサイクルフック（`before_handle`, `after_handle`）を提供
- 状態（logger, exception_handler）を保持
- 継承による拡張を想定

### db_connection（関数ベース）

```python
@contextmanager
def get_cursor(schema: str = None):
    conn = get_connection(schema)
    cur = conn.cursor()
    yield cur  # カーソルのみ返す
    conn.close()
```

**理由**:
- 呼び出しごとにスキーマが決まる（eventから動的に取得）
- 保持すべき状態がない
- コンテキストマネージャー関数は Python 標準的なパターン

**API設計**:
- `get_cursor()` / `transaction()` は `cur` のみ返す（シンプルなAPI）
- `conn` が必要な特殊ケースは `get_connection()` を使用

### ContextualLogger（クラスベース）

```python
class ContextualLogger:
    def __init__(self):
        self._context: dict = {}  # 状態: ログコンテキスト

    def set_context(self, company_code, schema):
        self._context["company_code"] = company_code

    def clear_context(self):
        self._context = {}
```

**理由**:
- リクエスト中のコンテキスト（会社コード等）を保持
- `set_context()` / `clear_context()` で状態を管理

---

## テスト容易性

### クラスベースのモック

```python
# DIパターンでモック注入
handler = ListTodosHandler()
handler.logger = MockLogger()
```

### 関数ベースのモック

```python
# unittest.mock.patch を使用
@patch("shared.db_connection.get_cursor")
def test_list_todos(mock_get_cursor):
    mock_cur = MagicMock()
    mock_get_cursor.return_value.__enter__.return_value = mock_cur
    ...
```

---

## 新規モジュール追加時のガイドライン

1. **状態を持つ必要があるか？** を最初に判断
2. 状態を持つ場合 → クラスベース
3. 純粋な入出力変換 → 関数ベース
4. 迷った場合 → シンプルな関数から始めて、必要に応じてクラス化

---

## transaction() の処理フロー詳解

`@contextmanager` デコレータを使った `transaction()` と、使用側のコードがどのように連携するかを説明します。

### コード（両側）

**使用側（create_todo.py）**:
```python
with transaction() as cur:                    # ← (1) transaction() 呼び出し
    rows = execute_sql_file(cur, ...)         # ← (4) with ブロック内の処理
    todo = dict(rows[0])                      # ← (5)
    todo["created_at"] = ...                  # ← (6)
    todo["updated_at"] = ...                  # ← (7)
                                              # ← (8) with ブロック終了
```

**transaction側（db_connection.py）**:
```python
@contextmanager
def transaction(schema: str = None):
    conn = None
    try:
        conn = get_connection(schema)         # ← (2) DB接続
        cur = conn.cursor(row_factory=dict_row)
        yield cur                             # ← (3) cur を返して一時停止
                                              # ← (9) with ブロック終了後ここに戻る
        conn.commit()                         # ← (10) 正常終了 → commit
    except Exception:
        if conn:
            conn.rollback()                   # ← (例外時) rollback
        raise
    finally:
        if conn:
            conn.close()                      # ← (11) 接続クローズ
```

### 実行順序（図解）

```
使用側 (create_todo.py)                 transaction (db_connection.py)
     │                                        │
     │  (1) with transaction() as cur:        │
     │ ──────────────────────────────────────>│
     │                                        │ (2) conn = get_connection()
     │                                        │ (3) yield cur ← 一時停止
     │ <──────────────────────────────────────│
     │       cur を受け取る                    │
     │                                        │
     │  (4) rows = execute_sql_file(cur, ...) │
     │  (5) todo = dict(rows[0])              │
     │  (6) todo["created_at"] = ...          │
     │  (7) todo["updated_at"] = ...          │
     │                                        │
     │  (8) with ブロック終了                  │
     │ ──────────────────────────────────────>│
     │                                        │ (9) yield の続きから再開
     │                                        │ (10) conn.commit()
     │                                        │ (11) conn.close() [finally]
     │ <──────────────────────────────────────│
     │                                        │
     ▼  次の処理へ                             │
```

### ポイント

| ステップ | 場所 | 説明 |
|----------|------|------|
| (1)〜(3) | transaction | DB接続 → カーソル作成 → `yield` で一時停止 |
| (4)〜(7) | 使用側 | with ブロック内の処理（SQL実行等） |
| (8) | 使用側 | with ブロック終了 |
| (9)〜(11) | transaction | `yield` の続きから再開 → commit → close |

**`yield` が「一時停止ポイント」** になります。

### 例外発生時の流れ

```
使用側                                  transaction
     │                                        │
     │  with transaction() as cur:            │
     │ ──────────────────────────────────────>│
     │                                        │ yield cur
     │ <──────────────────────────────────────│
     │                                        │
     │  execute_sql_file() → 例外発生！        │
     │ ──────────────────────────────────────>│
     │                                        │ except で捕捉
     │                                        │ conn.rollback()  ← ロールバック
     │                                        │ raise  ← 例外を再送出
     │ <──────────────────────────────────────│
     │  例外を受け取る                          │
```

これにより **正常時は commit、例外時は rollback** が自動的に行われます。

### get_cursor() との違い

| 関数 | 用途 | commit/rollback |
|------|------|-----------------|
| `get_cursor()` | 読み取り専用（SELECT） | なし |
| `transaction()` | 書き込み（INSERT/UPDATE/DELETE） | 自動 |
