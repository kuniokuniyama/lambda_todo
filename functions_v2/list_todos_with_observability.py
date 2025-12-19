"""Todo一覧取得 Lambda（Tracer/Metrics統合版サンプル）

BaseHandlerWithObservability を使用した実装例。
X-Ray トレーシングと CloudWatch メトリクスが自動的に記録される。
"""

from aws_lambda_powertools.metrics import MetricUnit

from shared.base_handler_with_observability import BaseHandlerWithObservability
from shared.db_connection import get_cursor
from shared.sql_loader import execute_sql_file


class ListTodosHandlerWithObservability(BaseHandlerWithObservability):
    """Todo一覧を取得するハンドラー（Observability統合版）"""

    @property
    def batch_id(self) -> str:
        return "BATCH-TODO-001"

    @property
    def batch_name(self) -> str:
        return "Todo一覧取得"

    def handle(self, event: dict, context) -> dict:
        """Todo一覧を取得する"""

        # X-Ray: DB操作をサブセグメントで追跡
        with self.trace_method("fetch_todos"):
            with get_cursor() as (conn, cur):
                rows = execute_sql_file(cur, "select_todos.sql")

                todos = []
                for row in rows:
                    todo = dict(row)
                    todo["created_at"] = todo["created_at"].isoformat()
                    todo["updated_at"] = todo["updated_at"].isoformat()
                    todos.append(todo)

        # カスタムメトリクス: 取得件数を記録
        self.add_metric("TodosFetched", len(todos), MetricUnit.Count)

        # X-Ray: メタデータとして件数を記録
        self.add_trace_metadata("todos_count", len(todos))

        return {
            "success": True,
            "todos": todos,
            "count": len(todos),
        }


# Lambdaエントリーポイント
lambda_handler = ListTodosHandlerWithObservability()
