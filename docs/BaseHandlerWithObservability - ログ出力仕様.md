# BaseHandlerWithObservability - ログ出力仕様

## 概要

`BaseHandlerWithObservability` は AWS Lambda Powertools の Logger, Tracer, Metrics を統合したベースハンドラーです。
処理の開始/終了時に構造化ログを自動出力します。

---

## ログ出力タイミング

| タイミング | レベル | メッセージ形式 |
|-----------|--------|---------------|
| 処理開始 | INFO | `{handler_name} - Start` |
| 正常終了 | INFO | `{handler_name} - Completed` |
| BatchError | WARNING | `{handler_name} - BatchError` |
| 予期しないエラー | ERROR | `{handler_name} - UnexpectedError` |

---

## ログフィールド一覧

### 共通フィールド

| フィールド | 型 | 説明 | 例 |
|-----------|---|------|-----|
| `level` | string | ログレベル | `INFO`, `WARNING`, `ERROR` |
| `location` | string | 呼び出し元 | `info:83` |
| `message` | string | ログメッセージ | `Todo一覧取得 - Start` |
| `timestamp` | string | タイムスタンプ | `2025-12-19 07:42:13,222+0900` |
| `service` | string | サービス名 | `todo-api` |
| `handler` | string | ハンドラー表示名 | `Todo一覧取得` |
| `handler_module` | string | Pythonモジュール名 | `functions_v2.list_todos_with_observability` |

### コンテキストフィールド（EventBridgeから自動抽出）

| フィールド | 型 | 説明 |
|-----------|---|------|
| `company_code` | string | 会社コード（`event.detail.company_code`） |

### 終了時追加フィールド

| フィールド | 型 | 説明 |
|-----------|---|------|
| `elapsed_ms` | float | 処理時間（ミリ秒） |
| `success` | boolean | 成功: `true`, 失敗: `false` |

### エラー時追加フィールド

| フィールド | 型 | 説明 |
|-----------|---|------|
| `error_code` | string | エラーコード（BatchErrorのみ） |
| `error_message` | string | エラーメッセージ |
| `error_details` | object | エラー詳細（BatchErrorのみ） |
| `error_type` | string | 例外クラス名（UnexpectedErrorのみ） |
| `exception` | string | スタックトレース文字列 |
| `stack_trace` | object | 構造化スタックトレース |

---

## 実際のログ出力例

### 1. 正常系（list_todos_with_observability）

#### 開始ログ
```json
{
  "level": "INFO",
  "location": "info:83",
  "message": "Todo一覧取得 - Start",
  "timestamp": "2025-12-19 07:42:13,222+0900",
  "service": "todo-api",
  "company_code": "DEMO",
  "handler": "Todo一覧取得",
  "handler_module": "functions_v2.list_todos_with_observability"
}
```

#### 終了ログ
```json
{
  "level": "INFO",
  "location": "info:83",
  "message": "Todo一覧取得 - Completed",
  "timestamp": "2025-12-19 07:42:13,330+0900",
  "service": "todo-api",
  "company_code": "DEMO",
  "handler": "Todo一覧取得",
  "handler_module": "functions_v2.list_todos_with_observability",
  "elapsed_ms": 107.94,
  "success": true
}
```

#### レスポンス
```json
{
  "success": true,
  "todos": [
    {
      "id": 2,
      "title": "PostgreSQL接続",
      "description": "LambdaからDBに接続する",
      "completed": false,
      "created_at": "2025-12-15T14:23:27.545523",
      "updated_at": "2025-12-15T14:23:27.545523"
    }
  ],
  "count": 3
}
```

---

### 2. 正常系（create_todo_with_observability）

#### 開始ログ
```json
{
  "level": "INFO",
  "location": "info:83",
  "message": "Todo新規作成 - Start",
  "timestamp": "2025-12-19 07:43:01,048+0900",
  "service": "todo-api",
  "company_code": "DEMO",
  "handler": "Todo新規作成",
  "handler_module": "functions_v2.create_todo_with_observability"
}
```

#### 終了ログ
```json
{
  "level": "INFO",
  "location": "info:83",
  "message": "Todo新規作成 - Completed",
  "timestamp": "2025-12-19 07:43:01,131+0900",
  "service": "todo-api",
  "company_code": "DEMO",
  "handler": "Todo新規作成",
  "handler_module": "functions_v2.create_todo_with_observability",
  "elapsed_ms": 83.1,
  "success": true
}
```

#### レスポンス
```json
{
  "success": true,
  "todo": {
    "id": 5,
    "title": "テストTodo",
    "description": "Observabilityテスト用",
    "completed": false,
    "created_at": "2025-12-19T07:43:01.122202",
    "updated_at": "2025-12-19T07:43:01.122202"
  }
}
```

---

### 3. BatchError（バリデーションエラー等）

```json
{
  "level": "WARNING",
  "location": "warning:87",
  "message": "Todo新規作成 - BatchError",
  "timestamp": "2025-12-19 07:41:12,039+0900",
  "service": "todo-api",
  "company_code": "DEMO",
  "handler": "Todo新規作成",
  "handler_module": "functions_v2.create_todo_with_observability",
  "elapsed_ms": 69.8,
  "error_code": "VALIDATION_ERROR",
  "error_message": "titleは必須です",
  "error_details": {"field": "title"},
  "success": false
}
```

#### レスポンス
```json
{
  "success": false,
  "error": {
    "error_code": "VALIDATION_ERROR",
    "message": "titleは必須です",
    "details": {"field": "title"}
  }
}
```

---

### 4. UnexpectedError（予期しないエラー）

```json
{
  "level": "ERROR",
  "location": "exception:95",
  "message": "Todo一覧取得 - UnexpectedError",
  "timestamp": "2025-12-19 07:40:15,740+0900",
  "service": "todo-api",
  "company_code": "DEMO",
  "handler": "Todo一覧取得",
  "handler_module": "functions_v2.list_todos_with_observability",
  "elapsed_ms": 657.63,
  "error_type": "ValueError",
  "error_message": "Secret not found: /myapp/db/config",
  "success": false,
  "exception": "Traceback (most recent call last):\n  ...",
  "stack_trace": {
    "type": "ValueError",
    "value": "Secret not found: /myapp/db/config",
    "module": "builtins",
    "frames": [...]
  }
}
```

#### レスポンス
```json
{
  "success": false,
  "error": {
    "error_code": "INTERNAL_ERROR",
    "message": "予期しないエラーが発生しました",
    "details": {
      "error_type": "ValueError",
      "error_message": "Secret not found: /myapp/db/config"
    }
  }
}
```

---

## 環境変数

| 変数名 | 説明 | 例 |
|--------|------|-----|
| `POWERTOOLS_SERVICE_NAME` | サービス名（ログの`service`フィールド） | `todo-api` |
| `POWERTOOLS_METRICS_NAMESPACE` | CloudWatch Metricsの名前空間 | `TodoApp` |
| `LOG_LEVEL` | ログレベル | `INFO` |

---

## CloudWatch Logs Insights クエリ例

### エラーログの検索
```sql
fields @timestamp, handler, error_code, error_message
| filter level = "ERROR" or level = "WARNING"
| sort @timestamp desc
| limit 100
```

### ハンドラー別の処理時間
```sql
fields @timestamp, handler, elapsed_ms
| filter message like /Completed/
| stats avg(elapsed_ms), max(elapsed_ms), min(elapsed_ms) by handler
```

### 会社コード別のリクエスト数
```sql
fields @timestamp, company_code, handler
| filter message like /Start/
| stats count() by company_code, handler
```

---

## 関連ファイル

- `shared/base_handler_with_observability.py` - ベースハンドラー
- `shared/logger.py` - Logger, Tracer, Metrics インスタンス
- `functions_v2/list_todos_with_observability.py` - 一覧取得サンプル
- `functions_v2/create_todo_with_observability.py` - 新規作成サンプル
