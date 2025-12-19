"""Todo削除 Lambda（クラスベース版）"""

from shared.base_handler import BaseHandler
from shared.db_connection import transaction
from shared.exceptions import NotFoundError, ValidationError
from shared.sql_loader import execute_sql_file


class DeleteTodoHandler(BaseHandler):
    """指定IDのTodoを削除するハンドラー"""

    @property
    def batch_id(self) -> str:
        return "BATCH-TODO-005"

    @property
    def batch_name(self) -> str:
        return "Todo削除"

    def handle(self, event: dict, context) -> dict:
        """指定IDのTodoを削除する"""
        detail = self.get_detail(event)
        todo_id = detail.get("id")

        # バリデーション
        if not todo_id:
            raise ValidationError("idは必須です", field="id")

        with transaction() as (conn, cur):
            rows = execute_sql_file(cur, "delete_todo.sql", {"id": todo_id})

            # 存在チェック
            if not rows:
                raise NotFoundError(
                    f"Todo(id={todo_id})が見つかりません", resource="Todo", resource_id=todo_id
                )

        return {
            "success": True,
            "deleted_id": todo_id,
        }


# Lambdaエントリーポイント
lambda_handler = DeleteTodoHandler()
