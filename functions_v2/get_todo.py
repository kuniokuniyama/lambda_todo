"""Todo1件取得 Lambda（クラスベース版）"""

from aws_lambda_powertools.utilities.typing import LambdaContext
from pydantic import Field

from shared.base_handler import BaseHandler
from shared.base_input import BaseInput
from shared.db import execute_sql_file, get_cursor
from shared.exceptions import NotFoundError


class GetTodoInput(BaseInput):
    """Todo取得のリクエストパラメータ"""

    id: str = Field(..., description="TodoのID（必須）")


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
        # 入力パラメータをパース＆バリデーション
        input_data = GetTodoInput.from_event(event)

        # 途中ログ: パラメータ確認
        self.logger.info("パラメータ取得完了", extra={"todo_id": input_data.id})

        with get_cursor() as cur:
            rows = execute_sql_file(cur, "select_todo_by_id.sql", {"id": input_data.id})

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
lambda_handler = GetTodoHandler()
