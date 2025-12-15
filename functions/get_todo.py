"""Todo1件取得 Lambda（EventBridge起動対応）"""
from shared.db_connection import get_cursor
from shared.sql_loader import execute_sql_file
from shared.logger import log_handler, logger


@log_handler(name="Todo取得")
def lambda_handler(event, context):
    """指定IDのTodoを取得する"""
    detail = event.get("detail", {})
    todo_id = detail.get("id")

    # 途中ログ: パラメータ確認
    logger.info("パラメータ取得完了", extra={"todo_id": todo_id})

    with get_cursor() as (conn, cur):
        # 途中ログ: DB接続成功
        logger.debug("DB接続成功")

        rows = execute_sql_file(cur, "select_todo_by_id.sql", {"id": todo_id})

        # 途中ログ: クエリ結果確認
        logger.info("クエリ実行完了", extra={"found": len(rows) > 0})

        todo = dict(rows[0])
        todo["created_at"] = todo["created_at"].isoformat()
        todo["updated_at"] = todo["updated_at"].isoformat()

    return {
        "success": True,
        "todo": todo,
    }
