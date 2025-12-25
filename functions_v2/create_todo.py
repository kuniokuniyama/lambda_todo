"""Todo新規作成 Lambda（クラスベース版）"""

from aws_lambda_powertools.utilities.typing import LambdaContext
from pydantic import Field

from shared.base_handler import BaseHandler
from shared.base_input import BaseInput
from shared.db import execute_sql_file, transaction


class CreateTodoInput(BaseInput):
    """Todo新規作成のリクエストパラメータ"""

    title: str = Field(..., description="Todoのタイトル（必須）")
    description: str = Field(default="", description="Todoの説明")
    completed: str = Field(default="false", description="完了フラグ（文字列）")


class CreateTodoHandler(BaseHandler):
    """新規Todoを作成するハンドラー"""

    @property
    def batch_id(self) -> str:
        return "BATCH-TODO-002"

    @property
    def batch_name(self) -> str:
        return "Todo新規作成"

    def handle(self, event: dict, context: LambdaContext) -> dict:
        """新規Todoを作成する"""
        # 入力パラメータをパース＆バリデーション
        input_data = CreateTodoInput.from_event(event)

        params = {
            "title": input_data.title,
            "description": input_data.description,
            "completed": input_data.completed.lower() == "true",
        }

        with transaction() as cur:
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
