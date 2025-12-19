"""バッチ処理 Lambda（クラスベース版）"""

from shared.base_handler import BaseHandler
from shared.db_connection import get_cursor, transaction
from shared.exceptions import ValidationError


class BatchProcessHandler(BaseHandler):
    """バッチ処理を実行するハンドラー"""

    @property
    def batch_id(self) -> str:
        return "BATCH-SYS-001"

    @property
    def batch_name(self) -> str:
        return "バッチ処理"

    VALID_ACTIONS = [
        "delete_completed",
        "reset_all",
        "get_count",
        "get_completion_rate",
        "get_stats",
    ]

    def handle(self, event: dict, context) -> dict:
        """バッチ処理を実行する"""
        detail = self.get_detail(event)
        action = detail.get("action")

        # バリデーション
        if not action:
            raise ValidationError("actionは必須です", field="action")

        if action not in self.VALID_ACTIONS:
            raise ValidationError(
                f"無効なactionです: {action}",
                field="action",
                details={"valid_actions": self.VALID_ACTIONS},
            )

        result = {"action": action}

        if action == "delete_completed":
            result.update(self._delete_completed())
        elif action == "reset_all":
            result.update(self._reset_all())
        elif action == "get_count":
            result.update(self._get_count())
        elif action == "get_completion_rate":
            result.update(self._get_completion_rate())
        elif action == "get_stats":
            result.update(self._get_stats())

        result["success"] = True
        return result

    def _call_procedure(self, cursor, procedure_name: str, params: tuple = None) -> None:
        """ストアドプロシージャを呼び出す（CALL文）"""
        if params:
            cursor.execute(f"CALL {procedure_name}(%s)", params)
        else:
            cursor.execute(f"CALL {procedure_name}()")

    def _call_function(self, cursor, function_name: str, params: tuple = None):
        """ストアド関数を呼び出す（SELECT文）"""
        if params:
            cursor.execute(f"SELECT {function_name}(%s)", params)
        else:
            cursor.execute(f"SELECT {function_name}()")

        result = cursor.fetchone()
        if result:
            return result.get(function_name) or list(result.values())[0]
        return None

    def _delete_completed(self) -> dict:
        """完了済みTodoを削除"""
        with transaction() as (conn, cur):
            self._call_procedure(cur, "delete_completed_todos")
            return {"message": "Completed todos deleted"}

    def _reset_all(self) -> dict:
        """全Todoを未完了にリセット"""
        with transaction() as (conn, cur):
            self._call_procedure(cur, "reset_all_todos")
            return {"message": "All todos reset to incomplete"}

    def _get_count(self) -> dict:
        """Todo件数を取得"""
        with get_cursor() as (conn, cur):
            count = self._call_function(cur, "get_todo_count")
            return {"count": count}

    def _get_completion_rate(self) -> dict:
        """完了率を取得"""
        with get_cursor() as (conn, cur):
            rate = self._call_function(cur, "get_completion_rate")
            return {"completion_rate": float(rate)}

    def _get_stats(self) -> dict:
        """統計情報を取得"""
        with get_cursor() as (conn, cur):
            count = self._call_function(cur, "get_todo_count")
            rate = self._call_function(cur, "get_completion_rate")
            return {
                "stats": {
                    "total_count": count,
                    "completion_rate": float(rate),
                }
            }


# Lambdaエントリーポイント
lambda_handler = BatchProcessHandler()
