"""Todo削除 Lambda（EventBridge起動対応）"""
from shared.db_connection import transaction
from shared.sql_loader import execute_sql_file


def lambda_handler(event, context):
    """
    指定IDのTodoを削除する

    EventBridge Event:
        detail:
            id: int (required) - Todo ID
    """
    # EventBridgeからのパラメータを取得
    detail = event.get("detail", {})
    todo_id = detail.get("id")

    print(f"[delete_todo] Parameters: id={todo_id}")

    if not todo_id:
        raise ValueError("id is required in detail")

    with transaction() as (_, cur):
        rows = execute_sql_file(cur, "delete_todo.sql", {"id": todo_id})

        if not rows:
            raise LookupError(f"Todo not found: id={todo_id}")

    result = {
        "success": True,
        "deleted_id": todo_id,
    }

    print(f"[delete_todo] Deleted todo: id={todo_id}")
    return result
