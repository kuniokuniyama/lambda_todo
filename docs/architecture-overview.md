# Todo API アーキテクチャ概要

## 1. システム全体構成

```
┌─────────────────────────────────────────────────────────────────────────┐
│                           AWS Cloud                                      │
│  ┌─────────────┐    ┌─────────────┐    ┌─────────────┐                  │
│  │ EventBridge │───▶│   Lambda    │───▶│ PostgreSQL  │                  │
│  │  (トリガー)  │    │ (functions) │    │    (RDS)    │                  │
│  └─────────────┘    └─────────────┘    └─────────────┘                  │
│                            │                                             │
│                     ┌──────┴──────┐                                      │
│                     ▼             ▼                                      │
│              ┌───────────┐ ┌───────────────┐                            │
│              │  Secrets  │ │  CloudWatch   │                            │
│              │  Manager  │ │ (Logs/Metrics)│                            │
│              └───────────┘ └───────────────┘                            │
└─────────────────────────────────────────────────────────────────────────┘
```

## 2. ディレクトリ構成

```
todo-api/
├── functions_v2/          # Lambda ハンドラー
│   ├── list_todos.py
│   ├── get_todo.py
│   ├── create_todo.py
│   ├── delete_todo.py
│   ├── complete_todo.py
│   ├── batch_process.py
│   └── company_batch.py
│
├── shared/                # 共通モジュール
│   ├── base_handler.py    # ベースハンドラー (Template Method)
│   ├── base_input.py      # 入力バリデーション (Pydantic)
│   ├── log_utils.py       # ログユーティリティ (Powertools)
│   ├── exception_handler.py # 例外ハンドラー (@ControllerAdvice相当)
│   ├── exceptions.py      # カスタム例外クラス
│   └── db/
│       ├── db_connection.py   # DB接続管理
│       ├── secret_manager.py  # Secrets Manager連携
│       └── sql_utils.py       # SQL実行ユーティリティ
│
├── sql/                   # SQLファイル
├── tests/                 # テストコード
└── template_v2.yaml       # SAM テンプレート
```

## 3. コンポーネント関連図

```
┌─────────────────────────────────────────────────────────────────────┐
│                        Lambda Handler                                │
│  ┌───────────────────────────────────────────────────────────────┐  │
│  │                     BaseHandler                                │  │
│  │  ┌─────────────┐  ┌─────────────┐  ┌──────────────────────┐  │  │
│  │  │  LogContext │  │ContextualLogger│  │  ExceptionHandler  │  │  │
│  │  │ (dataclass) │  │ (シングルトン) │  │   (シングルトン)    │  │  │
│  │  └─────────────┘  └─────────────┘  └──────────────────────┘  │  │
│  │         │                │                     │              │  │
│  │         └────────────────┴─────────────────────┘              │  │
│  │                          │                                     │  │
│  │  ┌─────────────┐  ┌─────────────┐  ┌──────────────────────┐  │  │
│  │  │  BaseInput  │  │   handle()  │  │  before/after_handle │  │  │
│  │  │ (Pydantic)  │  │  (abstract) │  │      (hooks)         │  │  │
│  │  └─────────────┘  └─────────────┘  └──────────────────────┘  │  │
│  └───────────────────────────────────────────────────────────────┘  │
│                              │                                       │
│                              ▼                                       │
│  ┌───────────────────────────────────────────────────────────────┐  │
│  │                    具象ハンドラー                              │  │
│  │  (ListTodosHandler, GetTodoHandler, CreateTodoHandler, ...)   │  │
│  └───────────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────────┘
```

## 4. 処理フロー

### 4.1 正常系フロー

```
EventBridge ─▶ Lambda Handler ─▶ BaseHandler.__call__()
                                        │
                    ┌───────────────────┼───────────────────┐
                    ▼                   ▼                   ▼
              set_context()       log_start()        before_handle()
              (LogContext)       (開始ログ)            (フック)
                    │                   │                   │
                    └───────────────────┼───────────────────┘
                                        ▼
                                   handle()
                                  (メイン処理)
                                        │
                    ┌───────────────────┼───────────────────┐
                    ▼                   ▼                   ▼
              after_handle()       log_end()         clear_context()
                 (フック)         (終了ログ)          (クリーンアップ)
                    │                   │                   │
                    └───────────────────┴───────────────────┘
                                        ▼
                                   Response
```

### 4.2 異常系フロー

```
handle() で例外発生
        │
        ▼
ExceptionHandler.handle(exception, start_time)
        │
        ├─▶ ValidationError    ─▶ WARNING ログ + エラーレスポンス
        ├─▶ NotFoundError      ─▶ WARNING ログ + エラーレスポンス
        ├─▶ BusinessError      ─▶ WARNING ログ + エラーレスポンス
        ├─▶ ConnectionError    ─▶ ERROR ログ + エラーレスポンス
        ├─▶ DatabaseError      ─▶ ERROR ログ + エラーレスポンス
        └─▶ Exception (その他) ─▶ ERROR ログ (スタックトレース) + エラーレスポンス
```

## 5. 主要コンポーネント詳細

### 5.1 BaseHandler (Template Method パターン)

```python
class BaseHandler(ABC):
    # 必須: サブクラスで実装
    @property
    @abstractmethod
    def batch_id(self) -> str: ...

    @property
    @abstractmethod
    def batch_name(self) -> str: ...

    @abstractmethod
    def handle(self, event, context) -> dict: ...

    # オプション: サブクラスでオーバーライド可能
    def before_handle(self, event, context) -> None: ...
    def after_handle(self, event, context, result) -> dict: ...
```

### 5.2 LogContext (ログ共通フィールド)

```python
@dataclass
class LogContext:
    batch_id: str      # バッチID (例: "BATCH-TODO-001")
    batch_name: str    # バッチ名 (例: "Todo一覧取得")
    module_name: str   # モジュール名 (例: "functions_v2.list_todos")
    company_code: str  # 会社コード (例: "A001")
```

全ログに自動付与されるフィールド:
- `batch_id`, `batch_name`, `module_name`, `company_code`
- `start_time`, `end_time`, `elapsed_ms`

### 5.3 例外階層

```
BatchError (基底クラス)
├── ValidationError      # 入力バリデーションエラー
├── NotFoundError        # リソース未検出
│   └── RecordNotFoundError
├── BusinessError        # 業務ロジックエラー
└── DatabaseError        # データベースエラー
    ├── ConnectionError  # DB接続エラー
    └── DuplicateRecordError  # 重複レコード
```

### 5.4 シングルトン構成

```
log_utils.py
├── logger (ContextualLogger)  ─────┐
                                    │ 同じインスタンスを参照
exception_handler.py                │
├── default_exception_handler ──────┘
      └── ExceptionHandler(logger)
```

## 6. 具象ハンドラーの実装例

```python
from shared.base_handler import BaseHandler
from shared.base_input import BaseInput

class ListTodosInput(BaseInput):
    company_code: str

class ListTodosHandler(BaseHandler):
    @property
    def batch_id(self) -> str:
        return "BATCH-TODO-001"

    @property
    def batch_name(self) -> str:
        return "Todo一覧取得"

    def handle(self, event: dict, context: LambdaContext) -> dict:
        # 入力パース
        input_data = ListTodosInput.from_event(event)

        # ビジネスロジック
        todos = self._get_todos(input_data.company_code)

        return {"success": True, "todos": todos}

# Lambda エントリーポイント
lambda_handler = ListTodosHandler()
```

## 7. EventBridge イベント形式

```json
{
  "source": "myapp.batch",
  "detail-type": "BatchProcess",
  "detail": {
    "company_code": "A001",
    "batch_type": "list_todos",
    "parameters": { ... }
  }
}
```

## 8. 今後の実装予定

- [ ] バッチ実行管理テーブルへの記録処理
  - `_record_batch_start()`: 開始時間記録 + 多重起動防止
  - `_record_batch_end()`: 終了時間記録
- [ ] X-Ray トレーシング連携
- [ ] CloudWatch Metrics 連携
