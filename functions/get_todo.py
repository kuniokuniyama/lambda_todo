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
