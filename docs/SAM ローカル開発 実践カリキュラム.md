# SAM ローカル開発 実践カリキュラム（PostgreSQL版）

## シェル + Oracle → Lambda + PostgreSQL 移行検証

---

## 概要

### 背景

- **移行元:** オンプレミス + シェルスクリプト + Oracle
- **移行先:** AWS Lambda + PostgreSQL
- **SQL方式:** 生SQL（ORM不使用）、SQLファイルから読み込み

### 学習目標

- AWS SAM + PostgreSQL のローカル開発環境を構築する
- Lambda から PostgreSQL への接続パターンを習得する
- SQLファイル読み込み・ストアドプロシージャ呼び出しを検証する

### 検証する実行パターン

| パターン | 説明 | 用途 |
|----------|------|------|
| SQLファイル実行 | .sql ファイルを読み込んで実行 | SELECT / INSERT / UPDATE / DELETE |
| ストアドプロシージャ | CALL procedure_name() | バッチ処理、複雑なロジック |
| ストアド関数 | SELECT function_name() | 値を返す処理 |

### 所要時間

約2時間

---

## 前提条件

以下がインストール済みであること：

- [ ] Windows 10/11
- [ ] Docker Desktop（WSL2 ベース）
- [ ] AWS CLI v2
- [ ] AWS SAM CLI（v1.134.0 以上）
- [ ] Python 3.12
- [ ] uv（Python パッケージマネージャー）

### 動作確認コマンド

```powershell
docker --version
aws --version
sam --version
python --version
uv --version
```

---

## プロジェクト構成

```
todo-api/
├── functions/
│   ├── list_todos.py          # 一覧取得（SQLファイル実行）
│   ├── create_todo.py         # 新規作成（SQLファイル実行）
│   ├── get_todo.py            # 1件取得（SQLファイル実行）
│   ├── delete_todo.py         # 削除（SQLファイル実行）
│   └── batch_process.py       # バッチ処理（プロシージャ呼び出し）
├── sql/
│   ├── select_todos.sql       # 一覧取得SQL
│   ├── insert_todo.sql        # 登録SQL
│   ├── select_todo_by_id.sql  # 1件取得SQL
│   └── delete_todo.sql        # 削除SQL
├── shared/
│   ├── db_connection.py       # DB接続処理
│   └── sql_loader.py          # SQLファイル読み込み
├── migrations/
│   ├── 001_create_tables.sql  # テーブル定義
│   └── 002_create_procedures.sql  # ストアドプロシージャ
├── tests/
│   └── test_db_connection.py
├── events/
│   ├── list_todos.json
│   ├── create_todo.json
│   ├── get_todo.json
│   ├── delete_todo.json
│   └── batch_process.json
├── docker-compose.yml         # PostgreSQL + pgAdmin
├── template.yaml              # SAM テンプレート
├── pyproject.toml             # パッケージ管理
├── requirements.txt           # Lambda 用依存関係
├── samconfig.toml             # SAM 設定
└── env.json                   # ローカル環境変数
```

---

## カリキュラム

| Step | 内容 | 検証ポイント |
|------|------|-------------|
| 1 | プロジェクト作成 | 基本構成 |
| 2 | PostgreSQL 環境構築 | Docker Compose |
| 3 | DB接続処理の実装 | psycopg2 での接続 |
| 4 | SQLファイル読み込み実行 | 生SQL実行パターン |
| 5 | ストアドプロシージャ呼び出し | CALL / SELECT 関数() |
| 6 | Lambda からの接続確認 | SAM local + Docker network |
| 7 | トランザクション管理 | commit / rollback |
| 8 | エラーハンドリング | DB例外処理 |

---

## Step 1: プロジェクト作成

### 1.1 ディレクトリ作成

```powershell
mkdir todo-api
cd todo-api
mkdir functions sql shared migrations tests events
```

### 1.2 uv でプロジェクト初期化

```powershell
uv init
uv venv
.venv\Scripts\activate
```

### 1.3 pyproject.toml を編集

```toml
[project]
name = "todo-api"
version = "0.1.0"
description = "Todo API with AWS SAM and PostgreSQL"
requires-python = ">=3.12"
dependencies = [
    "psycopg2-binary>=2.9.9",
]

[project.optional-dependencies]
dev = [
    "pytest>=8.0.0",
    "pytest-env>=1.1.0",
]
```

### 1.4 依存関係インストール

```powershell
uv pip install psycopg2-binary
uv pip install pytest pytest-env --dev
```

### 1.5 requirements.txt 生成

```powershell
uv pip freeze > requirements.txt
```

### 1.6 template.yaml を作成

```yaml
AWSTemplateFormatVersion: '2010-09-09'
Transform: AWS::Serverless-2016-10-31
Description: Todo API - PostgreSQL Integration

Globals:
  Function:
    Timeout: 30
    Runtime: python3.12
    MemorySize: 256
    Architectures:
      - x86_64
    Environment:
      Variables:
        DB_HOST: !Ref DbHost
        DB_PORT: !Ref DbPort
        DB_NAME: !Ref DbName
        DB_USER: !Ref DbUser
        DB_PASSWORD: !Ref DbPassword

Parameters:
  DbHost:
    Type: String
    Default: host.docker.internal
  DbPort:
    Type: String
    Default: "5432"
  DbName:
    Type: String
    Default: tododb
  DbUser:
    Type: String
    Default: postgres
  DbPassword:
    Type: String
    Default: postgres

Resources:
  ListTodosFunction:
    Type: AWS::Serverless::Function
    Properties:
      CodeUri: .
      Handler: functions.list_todos.lambda_handler
      Description: Todo一覧を取得（SQLファイル実行）
      Events:
        Api:
          Type: Api
          Properties:
            Path: /todos
            Method: get

  CreateTodoFunction:
    Type: AWS::Serverless::Function
    Properties:
      CodeUri: .
      Handler: functions.create_todo.lambda_handler
      Description: 新規Todoを作成（SQLファイル実行）
      Events:
        Api:
          Type: Api
          Properties:
            Path: /todos
            Method: post

  GetTodoFunction:
    Type: AWS::Serverless::Function
    Properties:
      CodeUri: .
      Handler: functions.get_todo.lambda_handler
      Description: 指定IDのTodoを取得（SQLファイル実行）
      Events:
        Api:
          Type: Api
          Properties:
            Path: /todos/{id}
            Method: get

  DeleteTodoFunction:
    Type: AWS::Serverless::Function
    Properties:
      CodeUri: .
      Handler: functions.delete_todo.lambda_handler
      Description: 指定IDのTodoを削除（SQLファイル実行）
      Events:
        Api:
          Type: Api
          Properties:
            Path: /todos/{id}
            Method: delete

  BatchProcessFunction:
    Type: AWS::Serverless::Function
    Properties:
      CodeUri: .
      Handler: functions.batch_process.lambda_handler
      Description: バッチ処理（ストアドプロシージャ呼び出し）
      Timeout: 300
      Events:
        Api:
          Type: Api
          Properties:
            Path: /batch
            Method: post

Outputs:
  TodoApi:
    Description: "API Gateway endpoint URL"
    Value: !Sub "https://${ServerlessRestApi}.execute-api.${AWS::Region}.amazonaws.com/Prod/"
```

### 確認ポイント

- [ ] todo-api フォルダと全サブフォルダが作成された
- [ ] pyproject.toml が作成された
- [ ] .venv が作成され有効化された
- [ ] requirements.txt が生成された
- [ ] template.yaml が作成された

---

## Step 2: PostgreSQL 環境構築

### 2.1 docker-compose.yml を作成

```yaml
version: '3.8'

services:
  postgres:
    image: postgres:16
    container_name: todo-postgres
    environment:
      POSTGRES_DB: tododb
      POSTGRES_USER: postgres
      POSTGRES_PASSWORD: postgres
      TZ: Asia/Tokyo
    ports:
      - "5432:5432"
    volumes:
      - postgres-data:/var/lib/postgresql/data
      - ./migrations:/docker-entrypoint-initdb.d
    networks:
      - lambda-local

  pgadmin:
    image: dpage/pgadmin4:latest
    container_name: todo-pgadmin
    environment:
      PGADMIN_DEFAULT_EMAIL: admin@example.com
      PGADMIN_DEFAULT_PASSWORD: admin
    ports:
      - "5050:80"
    depends_on:
      - postgres
    networks:
      - lambda-local

networks:
  lambda-local:
    name: lambda-local
    driver: bridge

volumes:
  postgres-data:
```

### 2.2 マイグレーションファイル作成

migrations/001_create_tables.sql:

```sql
-- Todo テーブル
CREATE TABLE IF NOT EXISTS todos (
    id SERIAL PRIMARY KEY,
    title VARCHAR(255) NOT NULL,
    description TEXT,
    completed BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 初期データ投入
INSERT INTO todos (title, description, completed) VALUES
    ('SAMを学ぶ', 'AWS SAM CLIでローカル開発', false),
    ('PostgreSQL接続', 'LambdaからDBに接続する', false),
    ('プロシージャ検証', 'ストアドプロシージャを呼び出す', false);

-- 更新日時を自動更新するトリガー
CREATE OR REPLACE FUNCTION update_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER todos_updated_at
    BEFORE UPDATE ON todos
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at();
```

migrations/002_create_procedures.sql:

```sql
-- ストアドプロシージャ: 完了済みTodoを削除
CREATE OR REPLACE PROCEDURE delete_completed_todos()
LANGUAGE plpgsql
AS $$
DECLARE
    deleted_count INTEGER;
BEGIN
    DELETE FROM todos WHERE completed = true;
    GET DIAGNOSTICS deleted_count = ROW_COUNT;
    RAISE NOTICE '削除件数: %', deleted_count;
END;
$$;

-- ストアドプロシージャ: 全Todoを未完了にリセット
CREATE OR REPLACE PROCEDURE reset_all_todos()
LANGUAGE plpgsql
AS $$
BEGIN
    UPDATE todos SET completed = false, updated_at = CURRENT_TIMESTAMP;
END;
$$;

-- ストアド関数: Todo件数を取得（値を返す）
CREATE OR REPLACE FUNCTION get_todo_count()
RETURNS INTEGER
LANGUAGE plpgsql
AS $$
DECLARE
    todo_count INTEGER;
BEGIN
    SELECT COUNT(*) INTO todo_count FROM todos;
    RETURN todo_count;
END;
$$;

-- ストアド関数: 完了率を取得
CREATE OR REPLACE FUNCTION get_completion_rate()
RETURNS NUMERIC
LANGUAGE plpgsql
AS $$
DECLARE
    total_count INTEGER;
    completed_count INTEGER;
BEGIN
    SELECT COUNT(*) INTO total_count FROM todos;
    SELECT COUNT(*) INTO completed_count FROM todos WHERE completed = true;
    
    IF total_count = 0 THEN
        RETURN 0;
    END IF;
    
    RETURN ROUND((completed_count::NUMERIC / total_count) * 100, 2);
END;
$$;
```

### 2.3 PostgreSQL 起動

```powershell
docker-compose up -d
```

### 2.4 接続確認

```powershell
# コンテナ状態確認
docker-compose ps

# PostgreSQL に接続テスト
docker exec -it todo-postgres psql -U postgres -d tododb -c "SELECT * FROM todos;"
```

### 2.5 pgAdmin で確認（任意）

ブラウザで http://localhost:5050 にアクセス

- Email: admin@example.com
- Password: admin

サーバー追加:
- Host: postgres（Docker内部名）
- Port: 5432
- Database: tododb
- Username: postgres
- Password: postgres

### 確認ポイント

- [ ] docker-compose.yml が作成された
- [ ] migrations/ 配下にSQLファイルが作成された
- [ ] `docker-compose up -d` が成功した
- [ ] PostgreSQL に接続でき、todos テーブルにデータがある

---

## Step 3: DB接続処理の実装

### 3.1 shared/db_connection.py を作成

```python
"""PostgreSQL 接続管理モジュール"""
import os
import psycopg2
from psycopg2.extras import RealDictCursor
from contextlib import contextmanager


def get_db_config() -> dict:
    """環境変数からDB接続情報を取得"""
    return {
        "host": os.environ.get("DB_HOST", "localhost"),
        "port": os.environ.get("DB_PORT", "5432"),
        "database": os.environ.get("DB_NAME", "tododb"),
        "user": os.environ.get("DB_USER", "postgres"),
        "password": os.environ.get("DB_PASSWORD", "postgres"),
    }


def get_connection():
    """DB接続を取得"""
    config = get_db_config()
    return psycopg2.connect(**config)


@contextmanager
def get_cursor(dict_cursor: bool = True):
    """
    カーソルをコンテキストマネージャーで取得
    
    Usage:
        with get_cursor() as (conn, cur):
            cur.execute("SELECT * FROM todos")
            rows = cur.fetchall()
            conn.commit()
    """
    conn = None
    try:
        conn = get_connection()
        cursor_factory = RealDictCursor if dict_cursor else None
        cur = conn.cursor(cursor_factory=cursor_factory)
        yield conn, cur
    except Exception as e:
        if conn:
            conn.rollback()
        raise e
    finally:
        if conn:
            conn.close()


@contextmanager
def transaction():
    """
    トランザクション管理用コンテキストマネージャー
    
    Usage:
        with transaction() as (conn, cur):
            cur.execute("INSERT INTO ...")
            cur.execute("UPDATE ...")
            # 正常終了時は自動commit、例外時は自動rollback
    """
    conn = None
    try:
        conn = get_connection()
        cur = conn.cursor(cursor_factory=RealDictCursor)
        yield conn, cur
        conn.commit()
    except Exception as e:
        if conn:
            conn.rollback()
        raise e
    finally:
        if conn:
            conn.close()
```

### 3.2 shared/__init__.py を作成

```python
"""Shared modules"""
from .db_connection import get_connection, get_cursor, transaction
from .sql_loader import load_sql, execute_sql_file

__all__ = [
    "get_connection",
    "get_cursor", 
    "transaction",
    "load_sql",
    "execute_sql_file",
]
```

### 3.3 functions/__init__.py を作成（空ファイル）

```python
"""Lambda functions"""
```

### 確認ポイント

- [ ] shared/db_connection.py が作成された
- [ ] shared/__init__.py が作成された
- [ ] functions/__init__.py が作成された

---

## Step 4: SQLファイル読み込み実行

### 4.1 shared/sql_loader.py を作成

```python
"""SQLファイル読み込みモジュール"""
import os
from pathlib import Path
from typing import Any


def get_sql_dir() -> Path:
    """SQLディレクトリのパスを取得"""
    # Lambda 環境では /var/task が作業ディレクトリ
    # ローカルではプロジェクトルート
    base_dir = Path(os.environ.get("LAMBDA_TASK_ROOT", "."))
    return base_dir / "sql"


def load_sql(filename: str) -> str:
    """
    SQLファイルを読み込む
    
    Args:
        filename: SQLファイル名（例: "select_todos.sql"）
    
    Returns:
        SQL文字列
    """
    sql_path = get_sql_dir() / filename
    
    if not sql_path.exists():
        raise FileNotFoundError(f"SQL file not found: {sql_path}")
    
    with open(sql_path, "r", encoding="utf-8") as f:
        return f.read()


def execute_sql_file(cursor, filename: str, params: dict = None) -> Any:
    """
    SQLファイルを読み込んで実行
    
    Args:
        cursor: DBカーソル
        filename: SQLファイル名
        params: パラメータ（名前付きプレースホルダー用）
    
    Returns:
        実行結果
    """
    sql = load_sql(filename)
    cursor.execute(sql, params or {})
    
    # SELECT文の場合は結果を返す
    if cursor.description:
        return cursor.fetchall()
    return None
```

### 4.2 SQLファイルを作成

sql/select_todos.sql:

```sql
-- Todo一覧を取得
SELECT 
    id,
    title,
    description,
    completed,
    created_at,
    updated_at
FROM 
    todos
ORDER BY 
    created_at DESC;
```

sql/insert_todo.sql:

```sql
-- 新規Todo登録
INSERT INTO todos (title, description, completed)
VALUES (%(title)s, %(description)s, %(completed)s)
RETURNING id, title, description, completed, created_at, updated_at;
```

sql/select_todo_by_id.sql:

```sql
-- 指定IDのTodoを取得
SELECT 
    id,
    title,
    description,
    completed,
    created_at,
    updated_at
FROM 
    todos
WHERE 
    id = %(id)s;
```

sql/delete_todo.sql:

```sql
-- 指定IDのTodoを削除
DELETE FROM todos
WHERE id = %(id)s
RETURNING id;
```

### 4.3 Lambda 関数を実装

functions/list_todos.py:

```python
"""Todo一覧取得 Lambda"""
import json
from shared.db_connection import get_cursor
from shared.sql_loader import execute_sql_file


def lambda_handler(event, context):
    """Todo一覧を取得する"""
    try:
        with get_cursor() as (conn, cur):
            rows = execute_sql_file(cur, "select_todos.sql")
            
            # datetime を文字列に変換
            todos = []
            for row in rows:
                todo = dict(row)
                todo["created_at"] = todo["created_at"].isoformat()
                todo["updated_at"] = todo["updated_at"].isoformat()
                todos.append(todo)
        
        return {
            "statusCode": 200,
            "headers": {"Content-Type": "application/json"},
            "body": json.dumps({
                "todos": todos,
                "count": len(todos),
            }, ensure_ascii=False),
        }
    
    except Exception as e:
        return {
            "statusCode": 500,
            "headers": {"Content-Type": "application/json"},
            "body": json.dumps({"error": str(e)}),
        }
```

functions/create_todo.py:

```python
"""Todo新規作成 Lambda"""
import json
from shared.db_connection import transaction
from shared.sql_loader import execute_sql_file


def lambda_handler(event, context):
    """新規Todoを作成する"""
    try:
        # リクエストボディを解析
        body = json.loads(event.get("body", "{}"))
        title = body.get("title")
        
        if not title:
            return {
                "statusCode": 400,
                "headers": {"Content-Type": "application/json"},
                "body": json.dumps({"error": "title is required"}),
            }
        
        params = {
            "title": title,
            "description": body.get("description", ""),
            "completed": body.get("completed", False),
        }
        
        with transaction() as (conn, cur):
            rows = execute_sql_file(cur, "insert_todo.sql", params)
            todo = dict(rows[0])
            todo["created_at"] = todo["created_at"].isoformat()
            todo["updated_at"] = todo["updated_at"].isoformat()
        
        return {
            "statusCode": 201,
            "headers": {"Content-Type": "application/json"},
            "body": json.dumps(todo, ensure_ascii=False),
        }
    
    except json.JSONDecodeError:
        return {
            "statusCode": 400,
            "headers": {"Content-Type": "application/json"},
            "body": json.dumps({"error": "Invalid JSON"}),
        }
    except Exception as e:
        return {
            "statusCode": 500,
            "headers": {"Content-Type": "application/json"},
            "body": json.dumps({"error": str(e)}),
        }
```

functions/get_todo.py:

```python
"""Todo1件取得 Lambda"""
import json
from shared.db_connection import get_cursor
from shared.sql_loader import execute_sql_file


def lambda_handler(event, context):
    """指定IDのTodoを取得する"""
    try:
        # パスパラメータからIDを取得
        path_params = event.get("pathParameters", {}) or {}
        todo_id = path_params.get("id")
        
        if not todo_id:
            return {
                "statusCode": 400,
                "headers": {"Content-Type": "application/json"},
                "body": json.dumps({"error": "id is required"}),
            }
        
        with get_cursor() as (conn, cur):
            rows = execute_sql_file(cur, "select_todo_by_id.sql", {"id": todo_id})
            
            if not rows:
                return {
                    "statusCode": 404,
                    "headers": {"Content-Type": "application/json"},
                    "body": json.dumps({"error": "Todo not found"}),
                }
            
            todo = dict(rows[0])
            todo["created_at"] = todo["created_at"].isoformat()
            todo["updated_at"] = todo["updated_at"].isoformat()
        
        return {
            "statusCode": 200,
            "headers": {"Content-Type": "application/json"},
            "body": json.dumps(todo, ensure_ascii=False),
        }
    
    except Exception as e:
        return {
            "statusCode": 500,
            "headers": {"Content-Type": "application/json"},
            "body": json.dumps({"error": str(e)}),
        }
```

functions/delete_todo.py:

```python
"""Todo削除 Lambda"""
import json
from shared.db_connection import transaction
from shared.sql_loader import execute_sql_file


def lambda_handler(event, context):
    """指定IDのTodoを削除する"""
    try:
        # パスパラメータからIDを取得
        path_params = event.get("pathParameters", {}) or {}
        todo_id = path_params.get("id")
        
        if not todo_id:
            return {
                "statusCode": 400,
                "headers": {"Content-Type": "application/json"},
                "body": json.dumps({"error": "id is required"}),
            }
        
        with transaction() as (conn, cur):
            rows = execute_sql_file(cur, "delete_todo.sql", {"id": todo_id})
            
            if not rows:
                return {
                    "statusCode": 404,
                    "headers": {"Content-Type": "application/json"},
                    "body": json.dumps({"error": "Todo not found"}),
                }
        
        return {
            "statusCode": 204,
            "headers": {"Content-Type": "application/json"},
            "body": "",
        }
    
    except Exception as e:
        return {
            "statusCode": 500,
            "headers": {"Content-Type": "application/json"},
            "body": json.dumps({"error": str(e)}),
        }
```

### 確認ポイント

- [ ] shared/sql_loader.py が作成された
- [ ] sql/ 配下に4つのSQLファイルが作成された
- [ ] functions/ 配下に4つのLambda関数が作成された

---

## Step 5: ストアドプロシージャ呼び出し

### 5.1 functions/batch_process.py を作成

```python
"""バッチ処理 Lambda（ストアドプロシージャ/関数呼び出し）"""
import json
from shared.db_connection import transaction, get_cursor


def call_procedure(cursor, procedure_name: str, params: tuple = None):
    """
    ストアドプロシージャを呼び出す（CALL文）
    
    Args:
        cursor: DBカーソル
        procedure_name: プロシージャ名
        params: パラメータ（タプル）
    """
    if params:
        cursor.execute(f"CALL {procedure_name}(%s)", params)
    else:
        cursor.execute(f"CALL {procedure_name}()")


def call_function(cursor, function_name: str, params: tuple = None):
    """
    ストアド関数を呼び出す（SELECT文）
    
    Args:
        cursor: DBカーソル
        function_name: 関数名
        params: パラメータ（タプル）
    
    Returns:
        関数の戻り値
    """
    if params:
        cursor.execute(f"SELECT {function_name}(%s)", params)
    else:
        cursor.execute(f"SELECT {function_name}()")
    
    result = cursor.fetchone()
    # RealDictCursor の場合は関数名がキーになる
    if result:
        return result.get(function_name) or list(result.values())[0]
    return None


def lambda_handler(event, context):
    """バッチ処理を実行する"""
    try:
        body = json.loads(event.get("body", "{}"))
        action = body.get("action")
        
        result = {}
        
        if action == "delete_completed":
            # 完了済みTodoを削除（プロシージャ）
            with transaction() as (conn, cur):
                call_procedure(cur, "delete_completed_todos")
                result["message"] = "Completed todos deleted"
        
        elif action == "reset_all":
            # 全Todoを未完了にリセット（プロシージャ）
            with transaction() as (conn, cur):
                call_procedure(cur, "reset_all_todos")
                result["message"] = "All todos reset to incomplete"
        
        elif action == "get_count":
            # Todo件数を取得（関数）
            with get_cursor() as (conn, cur):
                count = call_function(cur, "get_todo_count")
                result["count"] = count
        
        elif action == "get_completion_rate":
            # 完了率を取得（関数）
            with get_cursor() as (conn, cur):
                rate = call_function(cur, "get_completion_rate")
                result["completion_rate"] = float(rate)
        
        elif action == "get_stats":
            # 統計情報を一括取得（複数関数呼び出し）
            with get_cursor() as (conn, cur):
                count = call_function(cur, "get_todo_count")
                rate = call_function(cur, "get_completion_rate")
                result["stats"] = {
                    "total_count": count,
                    "completion_rate": float(rate),
                }
        
        else:
            return {
                "statusCode": 400,
                "headers": {"Content-Type": "application/json"},
                "body": json.dumps({
                    "error": "Invalid action",
                    "valid_actions": [
                        "delete_completed",
                        "reset_all", 
                        "get_count",
                        "get_completion_rate",
                        "get_stats",
                    ]
                }),
            }
        
        return {
            "statusCode": 200,
            "headers": {"Content-Type": "application/json"},
            "body": json.dumps(result, ensure_ascii=False),
        }
    
    except json.JSONDecodeError:
        return {
            "statusCode": 400,
            "headers": {"Content-Type": "application/json"},
            "body": json.dumps({"error": "Invalid JSON"}),
        }
    except Exception as e:
        return {
            "statusCode": 500,
            "headers": {"Content-Type": "application/json"},
            "body": json.dumps({"error": str(e)}),
        }
```

### 5.2 テスト用イベントを作成

events/batch_process_count.json:

```json
{
  "httpMethod": "POST",
  "path": "/batch",
  "headers": {
    "Content-Type": "application/json"
  },
  "body": "{\"action\": \"get_count\"}"
}
```

events/batch_process_stats.json:

```json
{
  "httpMethod": "POST",
  "path": "/batch",
  "headers": {
    "Content-Type": "application/json"
  },
  "body": "{\"action\": \"get_stats\"}"
}
```

events/batch_process_delete.json:

```json
{
  "httpMethod": "POST",
  "path": "/batch",
  "headers": {
    "Content-Type": "application/json"
  },
  "body": "{\"action\": \"delete_completed\"}"
}
```

### 確認ポイント

- [ ] functions/batch_process.py が作成された
- [ ] events/ 配下にバッチ用イベントファイルが作成された

---

## Step 6: Lambda からの接続確認

### 6.1 env.json を作成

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

> **Note:** `host.docker.internal` は Docker コンテナからホストマシンへ接続するための特殊なホスト名

### 6.2 ビルド

```powershell
sam build
```

### 6.3 単体実行テスト

```powershell
# 一覧取得
sam local invoke ListTodosFunction --env-vars env.json

# 1件取得
sam local invoke GetTodoFunction --env-vars env.json --event events/get_todo.json

# バッチ（件数取得）
sam local invoke BatchProcessFunction --env-vars env.json --event events/batch_process_count.json

# バッチ（統計情報）
sam local invoke BatchProcessFunction --env-vars env.json --event events/batch_process_stats.json
```

### 6.4 API サーバー起動

```powershell
sam local start-api --env-vars env.json
```

### 6.5 API テスト

```powershell
# 一覧取得
Invoke-RestMethod -Uri "http://127.0.0.1:3000/todos" -Method GET

# 新規作成
$body = @{ title = "テストTodo"; description = "説明文" } | ConvertTo-Json
Invoke-RestMethod -Uri "http://127.0.0.1:3000/todos" -Method POST -Body $body -ContentType "application/json"

# 1件取得
Invoke-RestMethod -Uri "http://127.0.0.1:3000/todos/1" -Method GET

# 削除
Invoke-RestMethod -Uri "http://127.0.0.1:3000/todos/1" -Method DELETE

# バッチ（統計情報）
$body = @{ action = "get_stats" } | ConvertTo-Json
Invoke-RestMethod -Uri "http://127.0.0.1:3000/batch" -Method POST -Body $body -ContentType "application/json"
```

### 確認ポイント

- [ ] env.json が作成された
- [ ] sam build が成功した
- [ ] sam local invoke で DB からデータ取得できた
- [ ] sam local start-api で API 経由のアクセスができた
- [ ] ストアドプロシージャ/関数の呼び出しが成功した

---

## Step 7: トランザクション管理

### 7.1 トランザクションのパターン

```python
# パターン1: transaction() コンテキストマネージャー（自動 commit/rollback）
with transaction() as (conn, cur):
    cur.execute("INSERT INTO ...")
    cur.execute("UPDATE ...")
    # 正常終了 → 自動 commit
    # 例外発生 → 自動 rollback

# パターン2: 手動制御
conn = get_connection()
try:
    cur = conn.cursor()
    cur.execute("INSERT INTO ...")
    cur.execute("UPDATE ...")
    conn.commit()  # 明示的 commit
except Exception as e:
    conn.rollback()  # 明示的 rollback
    raise
finally:
    conn.close()
```

### 7.2 複数テーブル更新の例

sql/complete_todo_with_log.sql（例）:

```sql
-- Todoを完了にして、履歴テーブルにも記録
-- ※ 1つのSQLファイルに複数文は非推奨、トランザクション処理はPython側で

UPDATE todos 
SET completed = true, updated_at = CURRENT_TIMESTAMP
WHERE id = %(id)s;
```

functions/complete_todo.py（例）:

```python
"""Todo完了処理（トランザクション例）"""
import json
from shared.db_connection import transaction


def lambda_handler(event, context):
    """Todoを完了にする（トランザクション管理）"""
    try:
        path_params = event.get("pathParameters", {}) or {}
        todo_id = path_params.get("id")
        
        with transaction() as (conn, cur):
            # 1. Todo を完了に更新
            cur.execute(
                "UPDATE todos SET completed = true, updated_at = CURRENT_TIMESTAMP WHERE id = %s RETURNING *",
                (todo_id,)
            )
            updated = cur.fetchone()
            
            if not updated:
                # rollback は transaction() が自動で行う
                return {
                    "statusCode": 404,
                    "body": json.dumps({"error": "Todo not found"}),
                }
            
            # 2. 履歴テーブルに記録（存在する場合）
            # cur.execute(
            #     "INSERT INTO todo_history (todo_id, action) VALUES (%s, %s)",
            #     (todo_id, "completed")
            # )
            
            # 正常終了 → 自動 commit
        
        return {
            "statusCode": 200,
            "body": json.dumps({"message": "Todo completed"}),
        }
    
    except Exception as e:
        # 例外発生 → 自動 rollback 済み
        return {
            "statusCode": 500,
            "body": json.dumps({"error": str(e)}),
        }
```

### 確認ポイント

- [ ] transaction() の使い方を理解した
- [ ] 正常時の自動 commit を確認した
- [ ] 例外時の自動 rollback を確認した

---

## Step 8: エラーハンドリング

### 8.1 shared/exceptions.py を作成

```python
"""カスタム例外クラス"""


class DatabaseError(Exception):
    """データベースエラーの基底クラス"""
    pass


class ConnectionError(DatabaseError):
    """接続エラー"""
    pass


class RecordNotFoundError(DatabaseError):
    """レコード未検出エラー"""
    pass


class DuplicateRecordError(DatabaseError):
    """重複レコードエラー"""
    pass
```

### 8.2 shared/db_connection.py を更新（エラーハンドリング強化）

```python
"""PostgreSQL 接続管理モジュール（エラーハンドリング強化版）"""
import os
import psycopg2
from psycopg2 import errors as pg_errors
from psycopg2.extras import RealDictCursor
from contextlib import contextmanager

from .exceptions import ConnectionError, DatabaseError, DuplicateRecordError


def get_db_config() -> dict:
    """環境変数からDB接続情報を取得"""
    return {
        "host": os.environ.get("DB_HOST", "localhost"),
        "port": os.environ.get("DB_PORT", "5432"),
        "database": os.environ.get("DB_NAME", "tododb"),
        "user": os.environ.get("DB_USER", "postgres"),
        "password": os.environ.get("DB_PASSWORD", "postgres"),
        "connect_timeout": int(os.environ.get("DB_CONNECT_TIMEOUT", "10")),
    }


def get_connection():
    """DB接続を取得"""
    config = get_db_config()
    try:
        return psycopg2.connect(**config)
    except psycopg2.OperationalError as e:
        raise ConnectionError(f"Database connection failed: {e}")


@contextmanager
def get_cursor(dict_cursor: bool = True):
    """カーソルをコンテキストマネージャーで取得"""
    conn = None
    try:
        conn = get_connection()
        cursor_factory = RealDictCursor if dict_cursor else None
        cur = conn.cursor(cursor_factory=cursor_factory)
        yield conn, cur
    except psycopg2.OperationalError as e:
        raise ConnectionError(f"Database operation failed: {e}")
    except pg_errors.UniqueViolation as e:
        raise DuplicateRecordError(f"Duplicate record: {e}")
    except psycopg2.Error as e:
        raise DatabaseError(f"Database error: {e}")
    finally:
        if conn:
            conn.close()


@contextmanager
def transaction():
    """トランザクション管理用コンテキストマネージャー"""
    conn = None
    try:
        conn = get_connection()
        cur = conn.cursor(cursor_factory=RealDictCursor)
        yield conn, cur
        conn.commit()
    except psycopg2.OperationalError as e:
        if conn:
            conn.rollback()
        raise ConnectionError(f"Database operation failed: {e}")
    except pg_errors.UniqueViolation as e:
        if conn:
            conn.rollback()
        raise DuplicateRecordError(f"Duplicate record: {e}")
    except psycopg2.Error as e:
        if conn:
            conn.rollback()
        raise DatabaseError(f"Database error: {e}")
    except Exception as e:
        if conn:
            conn.rollback()
        raise
    finally:
        if conn:
            conn.close()
```

### 8.3 共通レスポンス生成ユーティリティ

shared/response.py を作成:

```python
"""APIレスポンス生成ユーティリティ"""
import json
from typing import Any


def success_response(body: Any, status_code: int = 200) -> dict:
    """成功レスポンスを生成"""
    return {
        "statusCode": status_code,
        "headers": {
            "Content-Type": "application/json",
            "Access-Control-Allow-Origin": "*",
        },
        "body": json.dumps(body, ensure_ascii=False, default=str),
    }


def error_response(message: str, status_code: int = 500, details: Any = None) -> dict:
    """エラーレスポンスを生成"""
    body = {"error": message}
    if details:
        body["details"] = details
    
    return {
        "statusCode": status_code,
        "headers": {
            "Content-Type": "application/json",
            "Access-Control-Allow-Origin": "*",
        },
        "body": json.dumps(body, ensure_ascii=False),
    }


def not_found_response(resource: str = "Resource") -> dict:
    """404レスポンスを生成"""
    return error_response(f"{resource} not found", 404)


def bad_request_response(message: str) -> dict:
    """400レスポンスを生成"""
    return error_response(message, 400)
```

### 8.4 Lambda 関数でのエラーハンドリング適用例

functions/list_todos.py（更新版）:

```python
"""Todo一覧取得 Lambda（エラーハンドリング強化版）"""
import json
from shared.db_connection import get_cursor
from shared.sql_loader import execute_sql_file
from shared.exceptions import ConnectionError, DatabaseError
from shared.response import success_response, error_response


def lambda_handler(event, context):
    """Todo一覧を取得する"""
    try:
        with get_cursor() as (conn, cur):
            rows = execute_sql_file(cur, "select_todos.sql")
            
            todos = []
            for row in rows:
                todo = dict(row)
                todo["created_at"] = todo["created_at"].isoformat()
                todo["updated_at"] = todo["updated_at"].isoformat()
                todos.append(todo)
        
        return success_response({
            "todos": todos,
            "count": len(todos),
        })
    
    except ConnectionError as e:
        # 接続エラー → 503 Service Unavailable
        return error_response("Database connection failed", 503, str(e))
    
    except DatabaseError as e:
        # DBエラー → 500 Internal Server Error
        return error_response("Database error", 500, str(e))
    
    except FileNotFoundError as e:
        # SQLファイルが見つからない → 500
        return error_response("SQL file not found", 500, str(e))
    
    except Exception as e:
        # 予期せぬエラー
        return error_response("Internal server error", 500, str(e))
```

### 確認ポイント

- [ ] shared/exceptions.py が作成された
- [ ] shared/response.py が作成された
- [ ] db_connection.py がエラーハンドリング強化版に更新された
- [ ] Lambda 関数で適切なエラーハンドリングが実装された

---

## 動作確認チェックリスト

### 基本機能

| エンドポイント | メソッド | 期待結果 | 確認 |
|---------------|----------|----------|------|
| /todos | GET | 200 + Todo一覧 | ☐ |
| /todos | POST | 201 + 作成したTodo | ☐ |
| /todos/1 | GET | 200 + 該当Todo | ☐ |
| /todos/999 | GET | 404 + エラー | ☐ |
| /todos/1 | DELETE | 204 | ☐ |

### バッチ処理（ストアドプロシージャ/関数）

| アクション | 期待結果 | 確認 |
|-----------|----------|------|
| get_count | Todo件数が返る | ☐ |
| get_completion_rate | 完了率(%)が返る | ☐ |
| get_stats | 件数と完了率が返る | ☐ |
| delete_completed | 完了済みが削除される | ☐ |
| reset_all | 全て未完了になる | ☐ |

### エラーハンドリング

| テスト項目 | 期待結果 | 確認 |
|-----------|----------|------|
| PostgreSQL停止時 | 503エラー | ☐ |
| 存在しないID指定 | 404エラー | ☐ |
| 不正なJSON送信 | 400エラー | ☐ |
| 必須パラメータ欠落 | 400エラー | ☐ |

---

## よく使うコマンドまとめ

| 操作 | コマンド |
|------|----------|
| PostgreSQL 起動 | `docker-compose up -d` |
| PostgreSQL 停止 | `docker-compose down` |
| PostgreSQL 再作成 | `docker-compose down -v && docker-compose up -d` |
| DB接続（psql） | `docker exec -it todo-postgres psql -U postgres -d tododb` |
| ビルド | `sam build` |
| 単体実行 | `sam local invoke <関数名> --env-vars env.json` |
| API起動 | `sam local start-api --env-vars env.json` |
| ログ確認 | `docker-compose logs -f postgres` |

---

## トラブルシューティング

### DB接続エラー

**エラー:** `could not connect to server: Connection refused`

**対処:**
1. PostgreSQL が起動しているか確認: `docker-compose ps`
2. ポートが正しいか確認: `env.json` の `DB_PORT`
3. `host.docker.internal` が解決できるか確認

### Lambda から接続できない

**エラー:** `timeout`

**対処:**
1. env.json の `DB_HOST` が `host.docker.internal` になっているか確認
2. PostgreSQL がローカルホストの 5432 ポートで待ち受けているか確認

### SQLファイルが見つからない

**エラー:** `SQL file not found`

**対処:**
1. template.yaml の `CodeUri` がプロジェクトルート（`.`）になっているか確認
2. sql/ フォルダが含まれているか確認

---

## Oracle → PostgreSQL 移行時の注意点

### SQL構文の違い

| 項目 | Oracle | PostgreSQL |
|------|--------|------------|
| 文字列連結 | `\|\|` | `\|\|`（同じ） |
| 現在日時 | `SYSDATE` | `CURRENT_TIMESTAMP` |
| 自動採番 | `SEQUENCE + トリガー` | `SERIAL` / `IDENTITY` |
| NULLと空文字 | 同一視 | 区別する |
| FROM句省略 | 可能（DUAL） | 不可 |
| ROWNUM | `ROWNUM` | `LIMIT` / `OFFSET` |
| 外部結合 | `(+)` | `LEFT JOIN` |

### プロシージャの違い

| 項目 | Oracle (PL/SQL) | PostgreSQL (PL/pgSQL) |
|------|-----------------|----------------------|
| 宣言 | `CREATE OR REPLACE PROCEDURE` | `CREATE OR REPLACE PROCEDURE` |
| 変数宣言 | `DECLARE` ブロック | `DECLARE` ブロック |
| 例外処理 | `EXCEPTION WHEN` | `EXCEPTION WHEN` |
| 出力 | `DBMS_OUTPUT.PUT_LINE` | `RAISE NOTICE` |
| 呼び出し | `EXEC` / `CALL` | `CALL` |

---

## 次のステップ

カリキュラム完了後の学習項目：

- [ ] AWS RDS PostgreSQL への接続
- [ ] VPC Lambda + RDS 構成
- [ ] Secrets Manager でのDB認証情報管理
- [ ] Lambda Layer でのDB接続共通化
- [ ] Connection Pooling（RDS Proxy）

---

## 参考リンク

- [AWS SAM 公式ドキュメント](https://docs.aws.amazon.com/serverless-application-model/)
- [psycopg2 ドキュメント](https://www.psycopg.org/docs/)
- [PostgreSQL 公式ドキュメント](https://www.postgresql.org/docs/)
- [Oracle to PostgreSQL 移行ガイド](https://wiki.postgresql.org/wiki/Oracle_to_Postgres_Conversion)