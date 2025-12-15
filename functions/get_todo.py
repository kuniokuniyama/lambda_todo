"""Todo1件取得 Lambda（EventBridge起動対応）"""
from shared.db_connection import get_cursor
from shared.sql_loader import execute_sql_file


def lambda_handler(event, context):
    """
    指定IDのTodoを取得する

    EventBridge Event:
        detail:
            id: int (required) - Todo ID
    """
    # EventBridgeからのパラメータを取得
    detail = event.get("detail", {})
    todo_id = detail.get("id")

    print(f"[get_todo] Parameters: id={todo_id}")

    if not todo_id:
        raise ValueError("id is required in detail")

    with get_cursor() as (_, cur):
        rows = execute_sql_file(cur, "select_todo_by_id.sql", {"id": todo_id})

        if not rows:
            raise LookupError(f"Todo not found: id={todo_id}")

        todo = dict(rows[0])
        todo["created_at"] = todo["created_at"].isoformat()
        todo["updated_at"] = todo["updated_at"].isoformat()

    result = {
        "success": True,
        "todo": todo,
    }

    print(f"[get_todo] Found todo: id={todo['id']}, title={todo['title']}")
    return result
