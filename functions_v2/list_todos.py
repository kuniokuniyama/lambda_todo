"""Todo一覧取得 Lambda（クラスベース版）"""

from shared.base_handler import BaseHandler
from shared.db_connection import get_cursor
from shared.sql_loader import execute_sql_file


class ListTodosHandler(BaseHandler):
    """Todo一覧を取得するハンドラー"""

    @property
    def batch_id(self) -> str:
        return "BATCH-TODO-001"

    @property
    def batch_name(self) -> str:
        return "Todo一覧取得"

    def handle(self, event: dict, context) -> dict:
        """Todo一覧を取得する"""
        with get_cursor() as (conn, cur):
            rows = execute_sql_file(cur, "select_todos.sql")

            todos = []
            for row in rows:
                todo = dict(row)
                todo["created_at"] = todo["created_at"].isoformat()
                todo["updated_at"] = todo["updated_at"].isoformat()
                todos.append(todo)

        return {
            "success": True,
            "todos": todos,
            "count": len(todos),
        }


# Lambdaエントリーポイント
lambda_handler = ListTodosHandler()
