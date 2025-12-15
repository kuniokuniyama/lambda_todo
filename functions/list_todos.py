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
