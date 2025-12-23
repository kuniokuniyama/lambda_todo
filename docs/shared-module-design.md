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
| `exceptions.py` | `AppError` 等 | `message`, `error_code`, `details` |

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
    yield conn, cur
    conn.close()
```

**理由**:
- 呼び出しごとにスキーマが決まる（eventから動的に取得）
- 保持すべき状態がない
- コンテキストマネージャー関数は Python 標準的なパターン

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
def test_list_todos(mock_cursor):
    mock_cursor.return_value.__enter__.return_value = (mock_conn, mock_cur)
    ...
```

---

## 新規モジュール追加時のガイドライン

1. **状態を持つ必要があるか？** を最初に判断
2. 状態を持つ場合 → クラスベース
3. 純粋な入出力変換 → 関数ベース
4. 迷った場合 → シンプルな関数から始めて、必要に応じてクラス化
