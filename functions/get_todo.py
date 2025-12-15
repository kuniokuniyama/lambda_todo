"""Todo1件取得 Lambda（EventBridge起動対応）"""
from shared.db_connection import get_cursor
from shared.sql_loader import execute_sql_file
from shared.logger import handler_wrapper, logger
from shared.exceptions import ValidationError, NotFoundError


@handler_wrapper(name="Todo取得")
def lambda_handler(event, context):
    """指定IDのTodoを取得する"""
    detail = event.get("detail", {})
    todo_id = detail.get("id")

    # バリデーション
    if not todo_id:
        raise ValidationError("idは必須です", field="id")

    # 途中ログ: パラメータ確認
    logger.info("パラメータ取得完了", extra={"todo_id": todo_id})

    with get_cursor() as (conn, cur):
        rows = execute_sql_file(cur, "select_todo_by_id.sql", {"id": todo_id})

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
