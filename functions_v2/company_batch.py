"""会社別バッチ処理 Lambda（クラスベース版）

Pydantic入力モデルの使用例を含むサンプル
"""

from pydantic import Field

from shared.base_handler import BaseHandler
from shared.base_input import BaseInput
from shared.company_schema import get_schema_for_company
from shared.db_connection import get_cursor, transaction


class CompanyBatchInput(BaseInput):
    """会社別バッチ処理のリクエストパラメータ"""

    company_code: str = Field(..., description="会社コード（必須）")
    process_type: str = Field(..., description="処理タイプ（必須）")
    target_date: str | None = Field(default=None, description="対象日付（オプション）")


class CompanyBatchHandler(BaseHandler):
    """会社コードに応じたスキーマでバッチ処理を実行するハンドラー"""

    @property
    def batch_id(self) -> str:
        return "BATCH-COMPANY-001"

    @property
    def batch_name(self) -> str:
        return "会社別バッチ処理"

    def handle(self, event: dict, context) -> dict:
        """会社コードに応じたスキーマでバッチ処理を実行する"""
        # 入力パラメータをパース＆バリデーション
        input_data = self.parse_input(event, CompanyBatchInput)

        # 会社コードからスキーマを決定（BaseHandlerで自動設定済み）
        schema = get_schema_for_company(input_data.company_code)

        # 処理タイプに応じた処理を実行
        if input_data.process_type == "daily_summary":
            result = self._execute_daily_summary(schema, input_data.target_date)
        elif input_data.process_type == "monthly_close":
            result = self._execute_monthly_close(schema, input_data.target_date)
        elif input_data.process_type == "data_sync":
            result = self._execute_data_sync(schema)

        result["company_code"] = input_data.company_code
        result["schema"] = schema
        result["process_type"] = input_data.process_type
        result["success"] = True

        return result

    def _execute_daily_summary(self, schema: str, target_date: str = None) -> dict:
        """日次集計処理"""
        self.logger.info("日次集計処理 開始", extra={"target_date": target_date})

        with get_cursor(schema) as (conn, cur):
            cur.execute(
                """
                SELECT
                    COUNT(*) as total_count,
                    COUNT(*) FILTER (WHERE completed = true) as completed_count,
                    COUNT(*) FILTER (WHERE completed = false) as pending_count
                FROM todos
            """
            )
            row = cur.fetchone()

        return {
            "message": "Daily summary completed",
            "target_date": target_date,
            "summary": dict(row) if row else {},
        }

    def _execute_monthly_close(self, schema: str, target_date: str = None) -> dict:
        """月次締め処理"""
        self.logger.info("月次締め処理 開始", extra={"target_date": target_date})

        with transaction(schema) as (conn, cur):
            cur.execute(
                """
                UPDATE todos
                SET description = description || ' [CLOSED]'
                WHERE completed = true
                  AND description NOT LIKE '%[CLOSED]%'
                RETURNING id
            """
            )
            closed_ids = [row["id"] for row in cur.fetchall()]

        self.logger.info("月次締め処理 完了", extra={"closed_count": len(closed_ids)})

        return {
            "message": "Monthly close completed",
            "target_month": target_date,
            "closed_count": len(closed_ids),
            "closed_ids": closed_ids,
        }

    def _execute_data_sync(self, schema: str) -> dict:
        """データ同期処理"""
        self.logger.info("データ同期処理 開始")

        with get_cursor(schema) as (conn, cur):
            cur.execute("SELECT COUNT(*) as count FROM todos")
            row = cur.fetchone()
            total_count = row["count"] if row else 0

            cur.execute(
                """
                SELECT id, title, completed, updated_at
                FROM todos
                ORDER BY updated_at DESC
                LIMIT 5
            """
            )
            recent_records = []
            for row in cur.fetchall():
                record = dict(row)
                record["updated_at"] = record["updated_at"].isoformat()
                recent_records.append(record)

        self.logger.info("データ同期処理 完了", extra={"total_records": total_count})

        return {
            "message": "Data sync completed",
            "total_records": total_count,
            "recent_records": recent_records,
        }


# Lambdaエントリーポイント
lambda_handler = CompanyBatchHandler()
