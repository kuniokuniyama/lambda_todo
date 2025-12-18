#!/usr/bin/env python3
"""Observability ハンドラーの動作確認スクリプト"""

import os

# 環境変数設定（Lambda Powertools用）
os.environ["POWERTOOLS_SERVICE_NAME"] = "todo-api"
os.environ["POWERTOOLS_METRICS_NAMESPACE"] = "TodoApp"
os.environ["LOG_LEVEL"] = "INFO"

# LocalStack設定
os.environ["LOCALSTACK_ENDPOINT"] = "http://localhost:4566"
os.environ["AWS_REGION"] = "ap-northeast-1"
os.environ["DB_SECRET_NAME"] = "/myapp/db/config"
os.environ["DB_DEFAULT_SCHEMA"] = "default"

# X-Ray設定（ローカルテスト用）
# "false" で無効化、削除またはコメントアウトで有効化
# os.environ["AWS_XRAY_SDK_ENABLED"] = "false"


def test_list_todos():
    """list_todos_with_observability のテスト"""
    print("\n" + "=" * 60)
    print("Test: list_todos_with_observability")
    print("=" * 60 + "\n")

    from functions_v2.list_todos_with_observability import lambda_handler

    # EventBridge形式のイベント
    event = {
        "detail": {
            "company_code": "DEMO"
        }
    }
    context = None

    result = lambda_handler(event, context)

    print("\n" + "-" * 40)
    print("Result:")
    print("-" * 40)
    import json
    print(json.dumps(result, indent=2, ensure_ascii=False, default=str))


def test_create_todo():
    """create_todo_with_observability のテスト"""
    print("\n" + "=" * 60)
    print("Test: create_todo_with_observability")
    print("=" * 60 + "\n")

    from functions_v2.create_todo_with_observability import lambda_handler

    # EventBridge形式のイベント
    event = {
        "detail": {
            "company_code": "DEMO",
            "title": "テストTodo",
            "description": "Observabilityテスト用",
            "completed": False
        }
    }
    context = None

    result = lambda_handler(event, context)

    print("\n" + "-" * 40)
    print("Result:")
    print("-" * 40)
    import json
    print(json.dumps(result, indent=2, ensure_ascii=False, default=str))


if __name__ == "__main__":
    import sys

    if len(sys.argv) > 1:
        if sys.argv[1] == "list":
            test_list_todos()
        elif sys.argv[1] == "create":
            test_create_todo()
        else:
            print(f"Unknown test: {sys.argv[1]}")
            print("Usage: python test_observability.py [list|create]")
    else:
        # デフォルトは list_todos
        test_list_todos()
