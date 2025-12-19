"""Todo新規作成 Lambda（Tracer/Metrics統合版サンプル）

@tracer.capture_method デコレータを使用した実装例。
メソッド単位で自動的にX-Rayサブセグメントが作成される。
"""

from aws_lambda_powertools.metrics import MetricUnit

from shared.base_handler_with_observability import BaseHandlerWithObservability
from shared.db_connection import transaction
from shared.exceptions import ValidationError
from shared.logger import tracer
from shared.sql_loader import execute_sql_file


class CreateTodoHandlerWithObservability(BaseHandlerWithObservability):
    """新規Todoを作成するハンドラー（Observability統合版）

    @tracer.capture_method の使用例:
    - validate_input: バリデーション処理を追跡
    - save_todo: DB保存処理を追跡
    - format_response: レスポンス整形を追跡
    """

    @property
    def batch_id(self) -> str:
        return "BATCH-TODO-002"

    @property
    def batch_name(self) -> str:
        return "Todo新規作成"

    def handle(self, event: dict, context) -> dict:
        """新規Todoを作成する"""
        detail = self.get_detail(event)

        # バリデーション（自動追跡）
        params = self._validate_input(detail)

        # DB保存（自動追跡）
        todo = self._save_todo(params)

        # レスポンス整形（自動追跡）
        formatted_todo = self._format_response(todo)

        # カスタムメトリクス
        self.add_metric("TodosCreated", 1, MetricUnit.Count)

        return {
            "success": True,
            "todo": formatted_todo,
        }

    @tracer.capture_method
    def _validate_input(self, detail: dict) -> dict:
        """
        入力バリデーション

        X-Ray で "CreateTodoHandlerWithObservability._validate_input" として表示される
        """
        title = detail.get("title")
        description = detail.get("description", "")
        completed = detail.get("completed", False)

        if not title:
            raise ValidationError("titleは必須です", field="title")

        if len(title) > 100:
            raise ValidationError("titleは100文字以内です", field="title")

        # アノテーション追加（フィルタリング用）
        tracer.put_annotation("title_length", len(title))

        return {
            "title": title,
            "description": description,
            "completed": completed,
        }

    @tracer.capture_method
    def _save_todo(self, params: dict) -> dict:
        """
        TodoをDBに保存

        X-Ray で "CreateTodoHandlerWithObservability._save_todo" として表示される
        DB操作の時間が可視化される
        """
        with transaction() as (conn, cur):
            rows = execute_sql_file(cur, "insert_todo.sql", params)
            todo = dict(rows[0])

        # メタデータ追加（詳細情報）
        tracer.put_metadata("created_todo_id", todo.get("id"))

        return todo

    @tracer.capture_method
    def _format_response(self, todo: dict) -> dict:
        """
        レスポンス用にフォーマット

        X-Ray で "CreateTodoHandlerWithObservability._format_response" として表示される
        """
        formatted = dict(todo)
        formatted["created_at"] = formatted["created_at"].isoformat()
        formatted["updated_at"] = formatted["updated_at"].isoformat()
        return formatted


# Lambdaエントリーポイント
lambda_handler = CreateTodoHandlerWithObservability()
