"""Todo完了処理 Lambda（クラスベース版）"""

from shared.base_handler import BaseHandler
from shared.db_connection import transaction
from shared.exceptions import NotFoundError, ValidationError
from shared.sql_loader import execute_sql_file


class CompleteTodoHandler(BaseHandler):
    """Todoを完了状態に更新するハンドラー"""

    @property
    def batch_id(self) -> str:
        return "BATCH-TODO-004"

    @property
    def batch_name(self) -> str:
        return "Todo完了"

    def handle(self, event: dict, context) -> dict:
        """Todoを完了にする"""
        detail = self.get_detail(event)
        todo_id = detail.get("id")

        # バリデーション
        if not todo_id:
            raise ValidationError("idは必須です", field="id")

        with transaction() as (conn, cur):
            rows = execute_sql_file(cur, "update_todo_complete.sql", {"id": todo_id})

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
lambda_handler = CompleteTodoHandler()
