"""Todo新規作成 Lambda（EventBridge起動対応）"""
from shared.db_connection import transaction
from shared.sql_loader import execute_sql_file


def lambda_handler(event, context):
    """新規Todoを作成する"""
    detail = event.get("detail", {})
    title = detail.get("title")
    description = detail.get("description", "")
    completed = detail.get("completed", False)

    print(f"[create_todo] title={title}, description={description}, completed={completed}")

    params = {
        "title": title,
        "description": description,
        "completed": completed,
    }

    with transaction() as (conn, cur):
        rows = execute_sql_file(cur, "insert_todo.sql", params)
        todo = dict(rows[0])
        todo["created_at"] = todo["created_at"].isoformat()
        todo["updated_at"] = todo["updated_at"].isoformat()

    print(f"[create_todo] Created todo: id={todo['id']}")
    return {
        "success": True,
        "todo": todo,
    }
