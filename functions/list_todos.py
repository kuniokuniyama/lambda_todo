"""Todo一覧取得 Lambda（EventBridge起動対応）"""
from shared.db_connection import get_cursor
from shared.sql_loader import execute_sql_file


def lambda_handler(event, context):
    """Todo一覧を取得する"""
    print("[list_todos] Start")

    with get_cursor() as (conn, cur):
        rows = execute_sql_file(cur, "select_todos.sql")

        todos = []
        for row in rows:
            todo = dict(row)
            todo["created_at"] = todo["created_at"].isoformat()
            todo["updated_at"] = todo["updated_at"].isoformat()
            todos.append(todo)

    print(f"[list_todos] Result: {len(todos)} todos found")
    return {
        "success": True,
        "todos": todos,
        "count": len(todos),
    }
