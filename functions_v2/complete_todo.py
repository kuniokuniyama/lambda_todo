"""Todo完了処理 Lambda（クラスベース版）"""

from aws_lambda_powertools.utilities.typing import LambdaContext
from pydantic import Field

from shared.base_handler import BaseHandler
from shared.base_input import BaseInput
from shared.db import execute_sql_file, transaction
from shared.exceptions import NotFoundError


class CompleteTodoInput(BaseInput):
    """Todo完了のリクエストパラメータ"""

    id: str = Field(..., description="TodoのID（必須）")


class CompleteTodoHandler(BaseHandler):
    """Todoを完了状態に更新するハンドラー"""

    @property
    def batch_id(self) -> str:
        return "BATCH-TODO-004"

    @property
    def batch_name(self) -> str:
        return "Todo完了"

    def handle(self, event: dict, context: LambdaContext) -> dict:
        """Todoを完了にする"""
        # 入力パラメータをパース＆バリデーション
        input_data = CompleteTodoInput.from_event(event)

        with transaction() as cur:
            rows = execute_sql_file(cur, "update_todo_complete.sql", {"id": input_data.id})

            # 存在チェック
            if not rows:
                raise NotFoundError(
                    f"Todo(id={input_data.id})が見つかりません",
                    resource="Todo",
                    resource_id=input_data.id,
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
