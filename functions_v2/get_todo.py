"""Todo1件取得 Lambda（クラスベース版）"""

from shared.base_handler import BaseHandler
from shared.db_connection import get_cursor
from shared.exceptions import NotFoundError, ValidationError
from shared.logger import logger
from shared.sql_loader import execute_sql_file


class GetTodoHandler(BaseHandler):
    """指定IDのTodoを取得するハンドラー"""

    @property
    def batch_id(self) -> str:
        return "BATCH-TODO-003"

    @property
    def batch_name(self) -> str:
        return "Todo取得"

    def handle(self, event: dict, context) -> dict:
        """指定IDのTodoを取得する"""
        detail = self.get_detail(event)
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
                    f"Todo(id={todo_id})が見つかりません", resource="Todo", resource_id=todo_id
                )

            todo = dict(rows[0])
            todo["created_at"] = todo["created_at"].isoformat()
            todo["updated_at"] = todo["updated_at"].isoformat()

        return {
            "success": True,
            "todo": todo,
        }


# Lambdaエントリーポイント
lambda_handler = GetTodoHandler()
