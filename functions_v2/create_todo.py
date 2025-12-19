"""Todo新規作成 Lambda（クラスベース版）"""

from shared.base_handler import BaseHandler
from shared.db_connection import transaction
from shared.exceptions import ValidationError
from shared.sql_loader import execute_sql_file


class CreateTodoHandler(BaseHandler):
    """新規Todoを作成するハンドラー"""

    @property
    def batch_id(self) -> str:
        return "BATCH-TODO-002"

    @property
    def batch_name(self) -> str:
        return "Todo新規作成"

    def handle(self, event: dict, context) -> dict:
        """新規Todoを作成する"""
        detail = self.get_detail(event)
        title = detail.get("title")
        description = detail.get("description", "")
        completed = detail.get("completed", False)

        # バリデーション
        if not title:
            raise ValidationError("titleは必須です", field="title")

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

        return {
            "success": True,
            "todo": todo,
        }


# Lambdaエントリーポイント
lambda_handler = CreateTodoHandler()
