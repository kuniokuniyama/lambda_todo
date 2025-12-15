"""Todo新規作成 Lambda（EventBridge起動対応）"""
from shared.db_connection import transaction
from shared.sql_loader import execute_sql_file


def lambda_handler(event, context):
    """
    新規Todoを作成する

    EventBridge Event:
        detail:
            title: str (required) - Todoタイトル
            description: str (optional) - 説明
            completed: bool (optional) - 完了状態（デフォルト: False）
    """
    # EventBridgeからのパラメータを取得
    detail = event.get("detail", {})
    title = detail.get("title")
    description = detail.get("description", "")
    completed = detail.get("completed", False)

    print(f"[create_todo] Parameters: title={title}, description={description}, completed={completed}")

    if not title:
        raise ValueError("title is required in detail")

    params = {
        "title": title,
        "description": description,
        "completed": completed,
    }

    with transaction() as (_, cur):
        rows = execute_sql_file(cur, "insert_todo.sql", params)
        todo = dict(rows[0])
        todo["created_at"] = todo["created_at"].isoformat()
        todo["updated_at"] = todo["updated_at"].isoformat()

    result = {
        "success": True,
        "todo": todo,
    }

    print(f"[create_todo] Created todo: id={todo['id']}")
    return result
