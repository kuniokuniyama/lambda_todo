"""Todo削除 Lambda（クラスベース版）"""

from aws_lambda_powertools.utilities.typing import LambdaContext
from pydantic import Field

from shared.base_handler import BaseHandler
from shared.base_input import BaseInput
from shared.db import execute_sql_file, transaction
from shared.exceptions import NotFoundError


class DeleteTodoInput(BaseInput):
    """Todo削除のリクエストパラメータ"""

    id: str = Field(..., description="TodoのID（必須）")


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
        # 入力パラメータをパース＆バリデーション
        input_data = DeleteTodoInput.from_event(event)

        with transaction() as cur:
            rows = execute_sql_file(cur, "delete_todo.sql", {"id": input_data.id})

            # 存在チェック
            if not rows:
                raise NotFoundError(
                    f"Todo(id={input_data.id})が見つかりません",
                    resource="Todo",
                    resource_id=input_data.id,
                )

        return {
            "success": True,
            "deleted_id": input_data.id,
        }


# Lambdaエントリーポイント
lambda_handler = DeleteTodoHandler()
