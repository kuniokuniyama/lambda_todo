"""Todo完了処理 Lambda（EventBridge起動対応）"""
from shared.db_connection import transaction
from shared.sql_loader import execute_sql_file
from shared.logger import handler_wrapper
from shared.exceptions import ValidationError, NotFoundError


@handler_wrapper(name="Todo完了")
def lambda_handler(event, context):
    """Todoを完了にする"""
    detail = event.get("detail", {})
    todo_id = detail.get("id")

    # バリデーション
    if not todo_id:
        raise ValidationError("idは必須です", field="id")

    with transaction() as (conn, cur):
        rows = execute_sql_file(cur, "update_todo_complete.sql", {"id": todo_id})

        # 存在チェック
        if not rows:
            raise NotFoundError(
                f"Todo(id={todo_id})が見つかりません",
                resource="Todo",
                resource_id=todo_id
            )

        todo = dict(rows[0])
        todo["created_at"] = todo["created_at"].isoformat()
        todo["updated_at"] = todo["updated_at"].isoformat()

    return {
        "success": True,
        "todo": todo,
    }
