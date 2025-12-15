"""Todo完了処理 Lambda（EventBridge起動対応）"""
from shared.db_connection import transaction
from shared.sql_loader import execute_sql_file


def lambda_handler(event, context):
    """Todoを完了にする"""
    detail = event.get("detail", {})
    todo_id = detail.get("id")

    print(f"[complete_todo] id={todo_id}")

    with transaction() as (conn, cur):
        rows = execute_sql_file(cur, "update_todo_complete.sql", {"id": todo_id})
        todo = dict(rows[0])
        todo["created_at"] = todo["created_at"].isoformat()
        todo["updated_at"] = todo["updated_at"].isoformat()

    print(f"[complete_todo] Completed todo: id={todo['id']}")
    return {
        "success": True,
        "todo": todo,
    }
