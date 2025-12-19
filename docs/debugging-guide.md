# Lambda ローカルデバッグガイド

Lambda関数をローカルでデバッグする方法について説明します。

## 概要

3つのデバッグ方法を用意しています。

| 方法 | 速度 | 環境 | 用途 |
|------|------|------|------|
| **直接Python実行** | 高速（~100ms） | ホストPython | 開発中の高速テスト・デバッグ |
| **SAM + AWS Toolkit** | 低速（数分） | Dockerコンテナ | 本番に近い環境でのテスト（自動） |
| **SAM手動デバッグ** | 低速（数分） | Dockerコンテナ | 本番に近い環境でのテスト（手動） |

## 前提条件

- Docker が起動していること
- `make docker-up` で LocalStack/PostgreSQL が起動していること
- VS Code に以下の拡張機能がインストールされていること:
  - Python (ms-python.python)
  - AWS Toolkit (amazonwebservices.aws-toolkit-vscode) ※SAM使用時

---

## 方法1: 直接Python実行（推奨）

SAMビルド不要で、即座にLambda関数を実行・デバッグできます。

### コマンドラインから実行

```bash
# list_todos を実行
poetry run python scripts/run_local.py list_todos

# create_todo を実行
poetry run python scripts/run_local.py create_todo

# その他の関数
poetry run python scripts/run_local.py get_todo
poetry run python scripts/run_local.py delete_todo
poetry run python scripts/run_local.py complete_todo
poetry run python scripts/run_local.py batch_process
poetry run python scripts/run_local.py company_batch
```

### VS Code デバッグ

1. `functions_v2/list_todos.py` などにブレークポイントを設定
2. **F5** を押す（またはサイドバーの「実行とデバッグ」）
3. 「**Python: list_todos**」を選択
4. ブレークポイントで停止し、変数の確認やステップ実行が可能

### 利用可能なデバッグ構成

`.vscode/launch.json` に以下の構成が定義されています:

- `Python: list_todos` - Todo一覧取得
- `Python: create_todo` - Todo新規作成
- `Python: company_batch` - 会社別バッチ処理

### 注意事項

- `poetry run` を使用して仮想環境内で実行してください
- LocalStack のエンドポイントは `http://localhost:4566` を使用します
- Docker コンテナ内から実行する場合は `http://host.docker.internal:4566` を使用します

---

## 方法2: SAM + Docker（AWS Toolkit使用）

本番に近い環境（Dockerコンテナ内）でテストしたい場合に使用します。
AWS Toolkit が自動でビルド・デバッガー接続を行います。

### 前提条件

- AWS Toolkit 拡張機能がインストールされていること
- Docker が起動していること

### VS Code デバッグ

1. `functions_v2/list_todos.py` などにブレークポイントを設定
2. **F5** を押す
3. 「**SAM: ListTodosFunctionV2 (Docker)**」を選択
4. 自動でSAMビルド → コンテナ起動 → デバッガーアタッチ

### launch.json 設定

```json
{
  "type": "aws-sam",
  "request": "direct-invoke",
  "name": "SAM: ListTodosFunctionV2 (Docker)",
  "invokeTarget": {
    "target": "template",
    "templatePath": "${workspaceFolder}/template_v2.yaml",
    "logicalId": "ListTodosFunctionV2"
  },
  "lambda": {
    "payload": {
      "path": "${workspaceFolder}/events/list_todos.json"
    },
    "environmentVariables": {
      "LOCALSTACK_ENDPOINT": "http://host.docker.internal:4566"
    }
  },
  "sam": {
    "dockerNetwork": "lambda-local",
    "containerBuild": true
  }
}
```

### 注意事項

- `containerBuild: true` を指定することで、ローカルにPython 3.12がなくてもビルドできます
- 初回ビルドは時間がかかります（数分）
- コード変更のたびにSAMビルドが必要です

---

## 方法3: SAM手動デバッグ（sam local invoke）

AWS Toolkit を使わず、コマンドラインから SAM を手動で起動してデバッグします。
より細かい制御が必要な場合や、AWS Toolkit で問題が発生する場合に使用します。

### 手順

#### 1. SAMビルド

```bash
make sam-build-v2
```

#### 2. デバッグモードでLambda起動

```bash
# ListTodosFunctionV2 をデバッグモードで起動（ポート5890で待機）
sam local invoke ListTodosFunctionV2 \
  -e events/list_todos.json \
  --docker-network lambda-local \
  -t .aws-sam/build/template.yaml \
  -d 5890 \
  --debug-args="-m debugpy --listen 0.0.0.0:5890 --wait-for-client"
```

以下のメッセージが表示されたらデバッガー接続待ち状態です:
```
Debugger is listening on port 5890
```

#### 3. VS Code からアタッチ

1. `functions_v2/list_todos.py` などにブレークポイントを設定
2. **F5** を押す
3. 「**SAM: Attach to Lambda (port 5890)**」を選択
4. デバッガーがアタッチされ、Lambda関数が実行開始

### Makefile ターゲット

便利なMakefileターゲットを用意しています:

```bash
# ListTodosFunctionV2 をデバッグモードで起動
make sam-debug-v2 FUNC=ListTodosFunctionV2 EVENT=events/list_todos.json

# CreateTodoFunctionV2 をデバッグモードで起動
make sam-debug-v2 FUNC=CreateTodoFunctionV2 EVENT=events/create_todo.json
```

### launch.json 設定（アタッチ用）

```json
{
  "name": "SAM: Attach to Lambda (port 5890)",
  "type": "debugpy",
  "request": "attach",
  "connect": {
    "host": "localhost",
    "port": 5890
  },
  "pathMappings": [
    {
      "localRoot": "${workspaceFolder}",
      "remoteRoot": "/var/task"
    }
  ],
  "justMyCode": false
}
```

### 利用可能な関数名（template_v2.yaml）

| 関数名 | 説明 |
|--------|------|
| ListTodosFunctionV2 | Todo一覧取得 |
| CreateTodoFunctionV2 | Todo新規作成 |
| GetTodoFunctionV2 | Todo取得 |
| DeleteTodoFunctionV2 | Todo削除 |
| CompleteTodoFunctionV2 | Todo完了 |
| BatchProcessFunctionV2 | バッチ処理 |
| CompanyBatchFunctionV2 | 会社別バッチ処理 |
| ListTodosWithObservabilityFunction | Todo一覧取得（Observability版） |
| CreateTodoWithObservabilityFunction | Todo新規作成（Observability版） |

### 注意事項

- ビルド済みテンプレート（`.aws-sam/build/template.yaml`）を使用してください
- `--debug-args` で debugpy の待機モードを有効にします
- タイムアウトに注意（デバッガー接続が遅いとタイムアウトする場合があります）

---

## トラブルシューティング

### Secret not found エラー

```
ValueError: Secret not found: /myapp/db/config
```

LocalStack にシークレットが作成されていません。以下のコマンドで作成してください:

```bash
AWS_ACCESS_KEY_ID=test AWS_SECRET_ACCESS_KEY=test \
aws --endpoint-url=http://localhost:4566 secretsmanager create-secret \
  --name /myapp/db/config \
  --region ap-northeast-1 \
  --secret-string '{
    "host": "localhost",
    "port": 5432,
    "schemas": {
      "default": {
        "database": "tododb",
        "username": "postgres",
        "password": "postgres"
      }
    }
  }'
```

### ModuleNotFoundError: No module named 'psycopg'

Poetry の仮想環境を使用していない可能性があります。

```bash
# 正しい実行方法
poetry run python scripts/run_local.py list_todos

# または仮想環境をactivate
poetry shell
python scripts/run_local.py list_todos
```

### Docker ネットワークエラー

```
Could not connect to the endpoint URL: "http://host.docker.internal:4566/"
```

Docker コンテナが起動していない可能性があります。

```bash
make docker-up
```

### AWS Toolkit: Python 3.12 not found

```
Binary validation failed for python... which did not satisfy constraints for runtime: python3.12
```

`launch.json` の `sam` セクションに `"containerBuild": true` を追加してください。

### SAM手動デバッグ: デバッガーが接続待ちにならない

`--debug-args` オプションが正しく設定されているか確認してください:

```bash
--debug-args="-m debugpy --listen 0.0.0.0:5890 --wait-for-client"
```

---

## 開発ワークフロー

1. **コード修正**
2. **直接Python実行で動作確認**（高速）
   ```bash
   poetry run python scripts/run_local.py list_todos
   ```
3. **必要に応じてSAM環境で確認**（本番に近い環境）
   - F5 → SAM構成を選択
4. **コミット**

通常の開発では「直接Python実行」で十分です。本番デプロイ前や、Docker固有の問題を調査する場合にSAM環境を使用してください。
