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
