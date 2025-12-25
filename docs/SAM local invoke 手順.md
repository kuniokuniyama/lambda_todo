# SAM local invoke 手順

## 概要

SAM CLI を使用してローカル環境で Lambda 関数を実行し、ログ出力やメトリクスを確認する手順です。

---

## 前提条件

- Docker が起動していること
- PostgreSQL / LocalStack コンテナが起動していること

```bash
# コンテナ起動確認
docker ps

# 起動していない場合
make docker-up
```

---

## 手順

### 1. requirements.txt の生成

Poetry の依存関係を SAM ビルド用に出力します。

```bash
make export
```

**出力される requirements.txt の内容:**
- aws-lambda-powertools[tracer]
- aws-xray-sdk
- psycopg[binary]
- boto3
- その他依存パッケージ

---

### 2. SAM ビルド

Docker コンテナ内でビルドします（クロスプラットフォーム対応）。

```bash
sam build -t template_v2.yaml --use-container
```

**オプション:**
| オプション | 説明 |
|-----------|------|
| `-t template_v2.yaml` | 使用するテンプレートファイル |
| `--use-container` | Docker内でビルド（推奨） |
| `--cached` | キャッシュを使用（高速化） |

**ビルド成果物:**
```
.aws-sam/build/
├── template.yaml           # 変換後のテンプレート
├── ListTodosWithObservabilityFunction/
│   ├── aws_lambda_powertools/
│   ├── aws_xray_sdk/
│   ├── psycopg/
│   ├── functions_v2/
│   └── shared/
└── ...
```

---

### 3. SAM local invoke

ビルド済みテンプレートを指定して実行します。

```bash
sam local invoke ListTodosWithObservabilityFunction \
  -t .aws-sam/build/template.yaml \
  --event events/list_todos.json \
  --docker-network lambda-local
```

**重要:** `-t .aws-sam/build/template.yaml` を指定すること。
`-t template_v2.yaml` だとビルド成果物ではなくソースが使用され、依存関係が解決されません。

**オプション:**
| オプション | 説明 |
|-----------|------|
| `-t .aws-sam/build/template.yaml` | ビルド済みテンプレート |
| `--event events/list_todos.json` | イベントファイル |
| `--docker-network lambda-local` | Docker ネットワーク |
| `--debug` | デバッグログ出力 |

---

## イベントファイル例

### events/list_todos.json

```json
{
  "detail": {
    "company_code": "DEMO"
  }
}
```

### events/create_todo.json

```json
{
  "detail": {
    "company_code": "DEMO",
    "title": "テストTodo",
    "description": "SAM local invokeテスト",
    "completed": false
  }
}
```

---

## 出力例

### 実行結果

```
START RequestId: b0f4df68-60cf-43aa-a08d-3815a24ef135 Version: $LATEST

{"level":"INFO","message":"Todo一覧取得 - Start","timestamp":"2025-12-18 23:14:03,951+0000","service":"todo-api","company_code":"DEMO","handler":"Todo一覧取得","handler_module":"functions_v2.list_todos_with_observability"}

[secret_manager] Using LocalStack endpoint: http://host.docker.internal:4566
[secret_manager] Fetching secret: /myapp/db/config
[secret_manager] Secret fetched successfully

{"level":"INFO","message":"Todo一覧取得 - Completed","timestamp":"2025-12-18 23:14:04,714+0000","service":"todo-api","company_code":"DEMO","handler":"Todo一覧取得","handler_module":"functions_v2.list_todos_with_observability","elapsed_ms":762.89,"success":true}

{"_aws":{"Timestamp":1766099644715,"CloudWatchMetrics":[{"Namespace":"TodoApp","Dimensions":[["Handler","service"]],"Metrics":[{"Name":"TodosFetched","Unit":"Count"},{"Name":"SuccessCount","Unit":"Count"},{"Name":"Duration","Unit":"Milliseconds"}]}]},"Handler":"Todo一覧取得","service":"todo-api","TodosFetched":[4.0],"SuccessCount":[1.0],"Duration":[762.39]}

END RequestId: 57c18ed1-5d7f-4d46-8cb8-4ae7ce7a1dfc
REPORT RequestId: 57c18ed1-5d7f-4d46-8cb8-4ae7ce7a1dfc  Init Duration: 0.36 ms  Duration: 1354.42 ms  Billed Duration: 1355 ms  Memory Size: 256 MB  Max Memory Used: 256 MB

{"success": true, "todos": [...], "count": 4}
```

### 出力内容の説明

| 出力 | 説明 |
|-----|------|
| `{"level":"INFO",...}` | Logger による構造化ログ |
| `{"_aws":{...}}` | Metrics の EMF 形式出力 |
| `REPORT RequestId:...` | Lambda 実行レポート |
| `{"success": true,...}` | Lambda の戻り値 |

---

## 利用可能な関数

### template_v2.yaml

| 関数名 | 説明 |
|-------|------|
| `ListTodosFunctionV2` | Todo一覧取得（基本版） |
| `CreateTodoFunctionV2` | Todo新規作成（基本版） |
| `GetTodoFunctionV2` | Todo取得（基本版） |
| `DeleteTodoFunctionV2` | Todo削除（基本版） |
| `CompleteTodoFunctionV2` | Todo完了（基本版） |
| `BatchProcessFunctionV2` | バッチ処理（基本版） |
| `CompanyBatchFunctionV2` | 会社別バッチ（基本版） |
| `ListTodosWithObservabilityFunction` | Todo一覧取得（Observability版） |
| `CreateTodoWithObservabilityFunction` | Todo新規作成（Observability版） |

---

## トラブルシューティング

### No module named 'xxx' エラー

```
[ERROR] Runtime.ImportModuleError: Unable to import module '...': No module named 'aws_lambda_powertools'
```

**原因:** ビルド済みテンプレートを指定していない

**解決:**
```bash
# NG: ソースのテンプレートを指定
sam local invoke ... -t template_v2.yaml

# OK: ビルド済みテンプレートを指定
sam local invoke ... -t .aws-sam/build/template.yaml
```

### ネットワークエラー

```
Database connection failed
```

**解決:**
```bash
# Docker ネットワークを確認
docker network ls

# lambda-local ネットワークが存在することを確認
# --docker-network lambda-local オプションを指定
```

### クリーンビルド

キャッシュが原因の場合：

```bash
rm -rf .aws-sam
sam build -t template_v2.yaml --use-container
```

---

## Makefile ターゲット

```bash
# requirements.txt 生成
make export

# SAM ビルド (template.yaml)
make sam-build

# SAM ビルド (template_v2.yaml) - Docker内でビルド
make sam-build-v2

# 関数実行（基本テンプレート用）
make sam-invoke FUNC=ListTodosFunction EVENT=events/list_todos.json

# 関数実行（v2テンプレート用）
make sam-invoke-v2 FUNC=ListTodosWithObservabilityFunction EVENT=events/list_todos.json
```

### 使用例

```bash
# 1. ビルド
make sam-build-v2

# 2. Observability版を実行
make sam-invoke-v2 FUNC=ListTodosWithObservabilityFunction EVENT=events/list_todos.json

# 3. Create版を実行
make sam-invoke-v2 FUNC=CreateTodoWithObservabilityFunction EVENT=events/create_todo.json
```

---

## 関連ドキュメント

- [BaseHandlerWithObservability - ログ出力仕様.md](./BaseHandlerWithObservability%20-%20ログ出力仕様.md)
- [AWS Lambda Powertools - Metrics & Tracer.md](./AWS%20Lambda%20Powertools%20-%20Metrics%20%26%20Tracer.md)
