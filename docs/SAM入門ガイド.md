# AWS SAM 入門ガイド

本ドキュメントでは、AWS SAM（Serverless Application Model）の基本概念から実際の使い方まで、初心者向けに体系的に解説します。

---

## 目次

1. [AWS SAMとは](#1-aws-samとは)
2. [SAMを使わない場合との比較](#2-samを使わない場合との比較)
3. [template.yamlの役割と構造](#3-templateyamlの役割と構造)
4. [本プロジェクトのtemplate.yaml解説](#4-本プロジェクトのtemplateyaml解説)
5. [SAMのメリット](#5-samのメリット)
6. [SAM CLIコマンド一覧](#6-sam-cliコマンド一覧)
7. [ローカル開発フロー](#7-ローカル開発フロー)
8. [よくある質問（FAQ）](#8-よくある質問faq)

---

## 1. AWS SAMとは

### 1.1 概要

**AWS SAM（Serverless Application Model）** は、サーバーレスアプリケーションを構築するためのオープンソースフレームワークです。

```
┌─────────────────────────────────────────────────────────────┐
│                      AWS SAM                                 │
├─────────────────────────────────────────────────────────────┤
│  ① SAM テンプレート仕様                                      │
│     - template.yaml でインフラを定義                         │
│     - CloudFormationの拡張・簡略化                           │
│                                                              │
│  ② SAM CLI                                                   │
│     - ローカル開発・テスト                                   │
│     - ビルド・デプロイ自動化                                 │
└─────────────────────────────────────────────────────────────┘
```

### 1.2 CloudFormationとの関係

SAMは**CloudFormationの拡張**です。

```
template.yaml (SAM形式)
        │
        ▼  sam build / sam deploy
┌───────────────────┐
│   SAM Transform   │  ← AWSが自動変換
└───────────────────┘
        │
        ▼
CloudFormation テンプレート (標準形式)
        │
        ▼
AWS リソース作成
（Lambda, API Gateway, IAM Role など）
```

**ポイント:**
- SAMテンプレートは `Transform: AWS::Serverless-2016-10-31` を指定
- デプロイ時にAWSが標準CloudFormation形式に変換
- SAMの簡潔な記述 → CloudFormationの詳細な記述に展開

### 1.3 SAM CLIの役割

SAM CLIは**コマンドラインツール**で、以下の機能を提供：

| 機能 | 説明 |
|------|------|
| ローカル実行 | Lambda関数をローカルでテスト |
| ローカルAPI | API Gatewayをローカルでエミュレート |
| ビルド | 依存関係を含めたパッケージング |
| デプロイ | AWSへのデプロイ自動化 |
| ログ確認 | CloudWatch Logsの取得 |

---

## 2. SAMを使わない場合との比較

### 2.1 従来のLambdaデプロイ方法

#### 方法A: AWS Console（手動）

```
1. AWS Console にログイン
2. Lambda サービスを開く
3. 「関数を作成」をクリック
4. コードをコピー＆ペースト or ZIPアップロード
5. 環境変数を手動設定
6. API Gateway を別途作成・設定
7. IAMロールを手動作成・アタッチ
```

#### 方法B: AWS CLI

```bash
# 1. コードをZIP化
zip function.zip lambda_function.py

# 2. Lambda関数を作成
aws lambda create-function \
  --function-name MyFunction \
  --runtime python3.12 \
  --handler lambda_function.handler \
  --zip-file fileb://function.zip \
  --role arn:aws:iam::123456789012:role/MyRole

# 3. API Gateway を別途作成（複雑なコマンド群）
# 4. 権限設定...
# 5. 各環境で繰り返し...
```

### 2.2 従来方法の課題

| 課題 | 説明 |
|------|------|
| 再現性がない | 手動設定は記録が残らず、同じ環境を再現できない |
| ミスが起きやすい | 複数のサービス設定を手動で行うとミスしやすい |
| 環境差異 | 開発/本番で設定が異なりやすい |
| チーム共有困難 | 設定手順の共有・引き継ぎが難しい |
| ローカルテスト不可 | AWSにデプロイしないとテストできない |

### 2.3 SAMによる解決

```yaml
# template.yaml 1ファイルで全て定義
AWSTemplateFormatVersion: '2010-09-09'
Transform: AWS::Serverless-2016-10-31

Resources:
  MyFunction:
    Type: AWS::Serverless::Function
    Properties:
      Runtime: python3.12
      Handler: app.handler
      Events:
        Api:
          Type: Api
          Properties:
            Path: /hello
            Method: get
```

```bash
# デプロイは1コマンド
sam deploy --guided
```

**SAMで解決される点:**
- **Infrastructure as Code**: 設定がコードとして残る
- **バージョン管理**: Gitで変更履歴を追跡
- **再現性**: 同じテンプレートで同じ環境を構築
- **ローカルテスト**: `sam local` でデプロイ前にテスト可能

---

## 3. template.yamlの役割と構造

### 3.1 基本構造

```yaml
# ① テンプレートバージョン（固定）
AWSTemplateFormatVersion: '2010-09-09'

# ② SAM変換を有効化（必須）
Transform: AWS::Serverless-2016-10-31

# ③ スタックの説明
Description: My Serverless Application

# ④ 全関数共通設定
Globals:
  Function:
    Timeout: 30
    Runtime: python3.12

# ⑤ パラメータ（環境変数等）
Parameters:
  Environment:
    Type: String
    Default: dev

# ⑥ リソース定義（Lambda, API等）
Resources:
  MyFunction:
    Type: AWS::Serverless::Function
    # ...

# ⑦ 出力値
Outputs:
  ApiUrl:
    Value: !Sub "https://${ServerlessRestApi}.execute-api.${AWS::Region}.amazonaws.com/Prod/"
```

### 3.2 各セクションの役割

#### Globals（グローバル設定）

```yaml
Globals:
  Function:
    Timeout: 30           # 全関数のデフォルトタイムアウト
    Runtime: python3.12   # 全関数のランタイム
    MemorySize: 256       # 全関数のメモリ
    Environment:
      Variables:
        LOG_LEVEL: INFO   # 全関数の環境変数
```

**特徴:**
- 全Lambda関数に適用される共通設定
- 個別の関数で上書き可能
- DRY（Don't Repeat Yourself）原則

#### Parameters（パラメータ）

```yaml
Parameters:
  DbHost:
    Type: String
    Default: localhost
    Description: Database host

  Environment:
    Type: String
    AllowedValues:
      - dev
      - staging
      - prod
    Default: dev
```

**特徴:**
- デプロイ時に値を渡せる
- 環境ごとの設定切り替えに便利
- `!Ref パラメータ名` で参照

#### Resources（リソース定義）

```yaml
Resources:
  # Lambda関数
  MyFunction:
    Type: AWS::Serverless::Function
    Properties:
      CodeUri: ./src
      Handler: app.handler
      Events:
        ApiEvent:
          Type: Api
          Properties:
            Path: /items
            Method: get

  # DynamoDBテーブル
  MyTable:
    Type: AWS::DynamoDB::Table
    # ...
```

**主なリソースタイプ:**
| タイプ | 説明 |
|--------|------|
| `AWS::Serverless::Function` | Lambda関数 |
| `AWS::Serverless::Api` | API Gateway |
| `AWS::Serverless::SimpleTable` | DynamoDB |
| `AWS::S3::Bucket` | S3バケット |

#### Outputs（出力）

```yaml
Outputs:
  ApiEndpoint:
    Description: "API Gateway endpoint URL"
    Value: !Sub "https://${ServerlessRestApi}.execute-api.${AWS::Region}.amazonaws.com/Prod/"

  FunctionArn:
    Description: "Lambda Function ARN"
    Value: !GetAtt MyFunction.Arn
```

**特徴:**
- デプロイ後に値を確認可能
- 他のスタックから参照可能
- CI/CDパイプラインで利用

---

## 4. 本プロジェクトのtemplate.yaml解説

### 4.1 全体構造

```
todo-api/template.yaml
│
├─ Globals          # 全関数共通設定
│   └─ Function
│       ├─ Timeout: 30
│       ├─ Runtime: python3.12
│       ├─ MemorySize: 256
│       └─ Environment (DB接続情報)
│
├─ Parameters       # DB接続パラメータ
│   ├─ DbHost
│   ├─ DbPort
│   ├─ DbName
│   ├─ DbUser
│   └─ DbPassword
│
├─ Resources        # 5つのLambda関数
│   ├─ ListTodosFunction    (GET /todos)
│   ├─ CreateTodoFunction   (POST /todos)
│   ├─ GetTodoFunction      (GET /todos/{id})
│   ├─ DeleteTodoFunction   (DELETE /todos/{id})
│   └─ BatchProcessFunction (POST /batch)
│
└─ Outputs          # APIエンドポイントURL
```

### 4.2 Globals セクション詳細

```yaml
Globals:
  Function:
    Timeout: 30              # Lambda実行タイムアウト（秒）
    Runtime: python3.12      # Pythonバージョン
    MemorySize: 256          # メモリ割り当て（MB）
    Architectures:
      - x86_64               # CPUアーキテクチャ
    Environment:
      Variables:
        DB_HOST: !Ref DbHost           # Parametersから参照
        DB_PORT: !Ref DbPort
        DB_NAME: !Ref DbName
        DB_USER: !Ref DbUser
        DB_PASSWORD: !Ref DbPassword
```

**解説:**
- `!Ref` はCloudFormation組み込み関数で、Parametersの値を参照
- 全5つのLambda関数がこの設定を継承
- 環境変数はPythonコードから `os.environ.get("DB_HOST")` でアクセス

### 4.3 Lambda関数定義の詳細

#### 基本パターン

```yaml
ListTodosFunction:
  Type: AWS::Serverless::Function
  Properties:
    CodeUri: .                                    # コードの場所
    Handler: functions.list_todos.lambda_handler  # エントリーポイント
    Description: Todo一覧を取得（SQLファイル実行）
    Events:
      Api:
        Type: Api
        Properties:
          Path: /todos
          Method: get
```

**各プロパティの説明:**

| プロパティ | 値 | 説明 |
|-----------|-----|------|
| `CodeUri` | `.` | コードのディレクトリ（プロジェクトルート） |
| `Handler` | `functions.list_todos.lambda_handler` | `functions/list_todos.py` の `lambda_handler` 関数 |
| `Events.Api` | - | API Gatewayトリガーを定義 |
| `Path` | `/todos` | APIのエンドポイントパス |
| `Method` | `get` | HTTPメソッド |

#### Handlerの命名規則

```
functions.list_todos.lambda_handler
    │         │            │
    │         │            └─ 関数名
    │         └─ ファイル名（.py除く）
    └─ ディレクトリ名
```

```
todo-api/
└─ functions/
   └─ list_todos.py        ← このファイルの
      └─ lambda_handler()  ← この関数が呼ばれる
```

#### パスパラメータの例

```yaml
GetTodoFunction:
  Type: AWS::Serverless::Function
  Properties:
    Handler: functions.get_todo.lambda_handler
    Events:
      Api:
        Type: Api
        Properties:
          Path: /todos/{id}    # {id} がパスパラメータ
          Method: get
```

Pythonコードでの取得:
```python
def lambda_handler(event, context):
    path_params = event.get("pathParameters", {})
    todo_id = path_params.get("id")  # URLの{id}部分
```

#### タイムアウトの上書き

```yaml
BatchProcessFunction:
  Type: AWS::Serverless::Function
  Properties:
    Handler: functions.batch_process.lambda_handler
    Timeout: 300    # Globalsの30秒を300秒に上書き
    Events:
      Api:
        Type: Api
        Properties:
          Path: /batch
          Method: post
```

### 4.4 APIエンドポイント一覧

| 関数名 | メソッド | パス | 説明 |
|--------|----------|------|------|
| ListTodosFunction | GET | /todos | 一覧取得 |
| CreateTodoFunction | POST | /todos | 新規作成 |
| GetTodoFunction | GET | /todos/{id} | 1件取得 |
| DeleteTodoFunction | DELETE | /todos/{id} | 削除 |
| BatchProcessFunction | POST | /batch | バッチ処理 |

---

## 5. SAMのメリット

### 5.1 Infrastructure as Code（IaC）

```
従来:
  設定手順書.docx → 手動で設定 → 環境差異発生

SAM:
  template.yaml → sam deploy → 常に同じ環境
```

**メリット:**
- 設定がコードとして残る
- レビュー可能
- 変更履歴を追跡可能

### 5.2 ローカル開発・テスト

```bash
# AWSにデプロイせずにテスト可能
sam local invoke MyFunction --event event.json

# ローカルAPIサーバー起動
sam local start-api
curl http://localhost:3000/todos
```

**メリット:**
- 開発サイクルが高速化
- AWSコスト削減
- オフラインでも開発可能

### 5.3 簡潔な記述

#### SAM（6行）
```yaml
MyFunction:
  Type: AWS::Serverless::Function
  Properties:
    Handler: app.handler
    Runtime: python3.12
    Events:
      Api:
        Type: Api
        Properties:
          Path: /hello
          Method: get
```

#### 同等のCloudFormation（約50行）
```yaml
# Lambda関数
MyFunction:
  Type: AWS::Lambda::Function
  Properties:
    Handler: app.handler
    Runtime: python3.12
    Code:
      S3Bucket: !Ref CodeBucket
      S3Key: !Ref CodeKey
    Role: !GetAtt MyFunctionRole.Arn

# IAMロール
MyFunctionRole:
  Type: AWS::IAM::Role
  Properties:
    AssumeRolePolicyDocument:
      # ...（長い）

# API Gateway REST API
MyApi:
  Type: AWS::ApiGateway::RestApi
  # ...

# API Gateway リソース
MyApiResource:
  Type: AWS::ApiGateway::Resource
  # ...

# API Gateway メソッド
MyApiMethod:
  Type: AWS::ApiGateway::Method
  # ...

# Lambda権限
MyFunctionPermission:
  Type: AWS::Lambda::Permission
  # ...
```

### 5.4 CI/CD連携

```yaml
# GitHub Actions例
- name: Build
  run: sam build

- name: Deploy
  run: sam deploy --no-confirm-changeset
```

**対応サービス:**
- AWS CodePipeline
- GitHub Actions
- GitLab CI
- Jenkins

---

## 6. SAM CLIコマンド一覧

### 6.1 よく使うコマンド

| コマンド | 説明 |
|----------|------|
| `sam init` | 新規プロジェクト作成 |
| `sam build` | ビルド（依存関係解決） |
| `sam local invoke` | 単一関数をローカル実行 |
| `sam local start-api` | ローカルAPIサーバー起動 |
| `sam deploy` | AWSへデプロイ |
| `sam logs` | CloudWatch Logs取得 |
| `sam delete` | スタック削除 |

### 6.2 コマンド詳細

#### sam init（プロジェクト作成）

```bash
sam init

# 対話形式で選択
# 1. テンプレート選択（Quick Start / Custom）
# 2. ランタイム選択（Python, Node.js, Go等）
# 3. プロジェクト名
```

#### sam build（ビルド）

```bash
# 基本
sam build

# Dockerコンテナ内でビルド（環境差異を吸収）
sam build --use-container

# 特定の関数のみビルド
sam build MyFunction
```

**ビルドで行われること:**
1. requirements.txt の依存関係をインストール
2. コードを `.aws-sam/build/` にコピー
3. デプロイ可能な形式にパッケージング

#### sam local invoke（単体実行）

```bash
# 基本
sam local invoke FunctionName

# イベントデータを渡す
sam local invoke FunctionName --event events/test.json

# 環境変数ファイルを指定
sam local invoke FunctionName --env-vars env.json

# デバッグモード（ポート5858で待機）
sam local invoke FunctionName --debug-port 5858
```

#### sam local start-api（APIサーバー）

```bash
# 基本（http://127.0.0.1:3000）
sam local start-api

# ポート指定
sam local start-api --port 8080

# 環境変数指定
sam local start-api --env-vars env.json

# ホットリロード有効（コード変更を自動反映）
sam local start-api --warm-containers EAGER
```

#### sam deploy（デプロイ）

```bash
# 初回（対話形式）
sam deploy --guided

# 2回目以降（設定ファイル使用）
sam deploy

# 設定を明示的に指定
sam deploy \
  --stack-name my-stack \
  --s3-bucket my-bucket \
  --capabilities CAPABILITY_IAM
```

**`--guided` で設定される項目:**
- スタック名
- AWSリージョン
- 確認プロンプトの有無
- IAM権限の許可

#### sam logs（ログ確認）

```bash
# 最新ログを取得
sam logs --name MyFunction

# リアルタイムでログを追跡
sam logs --name MyFunction --tail

# 時間範囲を指定
sam logs --name MyFunction --start-time "2024-01-01T00:00:00"
```

---

## 7. ローカル開発フロー

### 7.1 開発環境構成

```
┌─────────────────────────────────────────────────────────────────┐
│                        開発マシン                                │
│                                                                  │
│  ┌──────────────┐      ┌───────────────────────────────────┐   │
│  │   開発者     │      │         Docker                     │   │
│  │              │      │  ┌─────────────────────────────┐  │   │
│  │  curl/ブラウザ│─────▶│  │ SAM Local                   │  │   │
│  │              │ :3000│  │ (Lambda エミュレータ)        │  │   │
│  └──────────────┘      │  │                              │  │   │
│                        │  │   ┌─────────────────────┐   │  │   │
│                        │  │   │ Lambda関数コンテナ  │   │  │   │
│                        │  │   │ (Python 3.12)       │   │  │   │
│                        │  │   └──────────┬──────────┘   │  │   │
│                        │  └──────────────┼──────────────┘  │   │
│                        │                 │                  │   │
│                        │                 │ host.docker.     │   │
│                        │                 │ internal:5432    │   │
│                        │                 ▼                  │   │
│                        │  ┌─────────────────────────────┐  │   │
│                        │  │ PostgreSQL コンテナ         │  │   │
│                        │  │ (docker-compose)            │  │   │
│                        │  └─────────────────────────────┘  │   │
│                        └───────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────┘
```

### 7.2 env.jsonの役割

```json
{
  "Parameters": {
    "DB_HOST": "host.docker.internal",
    "DB_PORT": "5432",
    "DB_NAME": "tododb",
    "DB_USER": "postgres",
    "DB_PASSWORD": "postgres"
  }
}
```

**役割:**
- ローカル実行時の環境変数を定義
- template.yaml の Parameters を上書き
- 本番環境とは異なる値を設定可能

**なぜ `host.docker.internal` ？**
- SAM Local はDockerコンテナ内で実行される
- コンテナからホストマシンの localhost にアクセスするための特殊ホスト名
- PostgreSQL はホストの 5432 ポートで動作

### 7.3 開発フロー

```bash
# 1. PostgreSQL起動
docker-compose up -d

# 2. コード変更

# 3. ビルド
sam build --use-container

# 4. 単体テスト
sam local invoke ListTodosFunction --env-vars env.json

# 5. APIテスト
sam local start-api --env-vars env.json &
curl http://localhost:3000/todos

# 6. 問題なければコミット
git add . && git commit -m "feat: 新機能追加"

# 7. AWSにデプロイ（本番反映時のみ）
sam deploy
```

---

## 8. よくある質問（FAQ）

### Q1: SAMとServerless Frameworkの違いは？

| 項目 | AWS SAM | Serverless Framework |
|------|---------|---------------------|
| 開発元 | AWS | Serverless, Inc. |
| 対応クラウド | AWSのみ | マルチクラウド |
| 記述形式 | YAML（CloudFormation拡張） | YAML（独自形式） |
| ローカル実行 | sam local | serverless offline |

**選択の目安:**
- AWSのみ使用 → SAM
- マルチクラウド → Serverless Framework

### Q2: sam build は毎回必要？

**必要なケース:**
- requirements.txt を変更した
- template.yaml を変更した
- `--use-container` でビルドしている

**不要なケース:**
- Pythonコードのみ変更（`sam local` は自動でコード変更を検知）

### Q3: ローカルとAWSで動作が違う場合は？

**チェックポイント:**
1. 環境変数が正しく設定されているか
2. IAM権限が足りているか
3. VPC設定が必要か
4. タイムアウト設定は十分か

### Q4: template.yaml の検証方法は？

```bash
# 構文チェック
sam validate

# CloudFormation変換後の確認
sam build
cat .aws-sam/build/template.yaml
```

### Q5: 複数環境（dev/staging/prod）の管理方法は？

**方法1: パラメータで切り替え**
```bash
sam deploy --parameter-overrides Environment=prod DbHost=prod-db.example.com
```

**方法2: samconfig.toml で環境定義**
```toml
[dev.deploy.parameters]
stack_name = "todo-api-dev"
parameter_overrides = "Environment=dev"

[prod.deploy.parameters]
stack_name = "todo-api-prod"
parameter_overrides = "Environment=prod"
```

```bash
sam deploy --config-env dev   # 開発環境
sam deploy --config-env prod  # 本番環境
```

---

## 参考リンク

- [AWS SAM 公式ドキュメント](https://docs.aws.amazon.com/serverless-application-model/)
- [SAM CLI リファレンス](https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/serverless-sam-cli-command-reference.html)
- [SAM テンプレート仕様](https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/sam-specification.html)
- [AWS SAM GitHub](https://github.com/aws/serverless-application-model)
