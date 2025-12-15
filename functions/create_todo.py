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
