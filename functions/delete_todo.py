"""Todo削除 Lambda（EventBridge起動対応）"""
from shared.db_connection import transaction
from shared.sql_loader import execute_sql_file
from shared.logger import log_handler


@log_handler(name="Todo削除")
def lambda_handler(event, context):
    """指定IDのTodoを削除する"""
    detail = event.get("detail", {})
    todo_id = detail.get("id")

    with transaction() as (conn, cur):
        execute_sql_file(cur, "delete_todo.sql", {"id": todo_id})

    return {
        "success": True,
        "deleted_id": todo_id,
    }
