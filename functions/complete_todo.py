"""Todo完了処理 Lambda（EventBridge起動対応）"""
from shared.db_connection import transaction


def lambda_handler(event, context):
    """
    Todoを完了にする（トランザクション管理）

    EventBridge Event:
        detail:
            id: int (required) - Todo ID
    """
    # EventBridgeからのパラメータを取得
    detail = event.get("detail", {})
    todo_id = detail.get("id")

    print(f"[complete_todo] Parameters: id={todo_id}")

    if not todo_id:
        raise ValueError("id is required in detail")

    with transaction() as (_, cur):
        # Todo を完了に更新
        cur.execute(
            "UPDATE todos SET completed = true, updated_at = CURRENT_TIMESTAMP WHERE id = %s RETURNING *",
            (todo_id,)
        )
        updated = cur.fetchone()

        if not updated:
            raise LookupError(f"Todo not found: id={todo_id}")

        # 正常終了 → 自動 commit

    todo = dict(updated)
    todo["created_at"] = todo["created_at"].isoformat()
    todo["updated_at"] = todo["updated_at"].isoformat()

    result = {
        "success": True,
        "todo": todo,
    }

    print(f"[complete_todo] Completed todo: id={todo['id']}")
    return result
