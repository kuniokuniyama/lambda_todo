"""Todo削除 Lambda（EventBridge起動対応）"""
from shared.db_connection import transaction
from shared.sql_loader import execute_sql_file
from shared.logger import handler_wrapper
from shared.exceptions import ValidationError, NotFoundError


@handler_wrapper(name="Todo削除")
def lambda_handler(event, context):
    """指定IDのTodoを削除する"""
    detail = event.get("detail", {})
    todo_id = detail.get("id")

    # バリデーション
    if not todo_id:
        raise ValidationError("idは必須です", field="id")

    with transaction() as (conn, cur):
        rows = execute_sql_file(cur, "delete_todo.sql", {"id": todo_id})

        # 存在チェック
        if not rows:
            raise NotFoundError(
                f"Todo(id={todo_id})が見つかりません",
                resource="Todo",
                resource_id=todo_id
            )

    return {
        "success": True,
        "deleted_id": todo_id,
    }
