"""会社別バッチ処理 Lambda（クラスベース版）

before_handle()フックの使用例を含むサンプル
"""

from shared.base_handler import BaseHandler
from shared.company_schema import get_schema_for_company
from shared.db_connection import get_cursor, transaction
from shared.exceptions import ValidationError
from shared.logger import logger


class CompanyBatchHandler(BaseHandler):
    """会社コードに応じたスキーマでバッチ処理を実行するハンドラー

    before_handle()でバリデーションを行う例
    """

    @property
    def batch_id(self) -> str:
        return "BATCH-COMPANY-001"

    @property
    def batch_name(self) -> str:
        return "会社別バッチ処理"

    VALID_PROCESS_TYPES = ["daily_summary", "monthly_close", "data_sync"]

    def before_handle(self, event: dict, context) -> None:
        """前処理: バリデーション"""
        detail = self.get_detail(event)

        if not detail.get("company_code"):
            raise ValidationError("company_codeは必須です", field="company_code")
        if not detail.get("process_type"):
            raise ValidationError("process_typeは必須です", field="process_type")

        process_type = detail.get("process_type")
        if process_type not in self.VALID_PROCESS_TYPES:
            raise ValidationError(
                f"無効なprocess_typeです: {process_type}",
                field="process_type",
                details={"valid_types": self.VALID_PROCESS_TYPES},
            )

    def handle(self, event: dict, context) -> dict:
        """会社コードに応じたスキーマでバッチ処理を実行する"""
        detail = self.get_detail(event)
        company_code = detail.get("company_code")
        process_type = detail.get("process_type")
        target_date = detail.get("target_date")

        # 会社コードからスキーマを決定（BaseHandlerで自動設定済み）
        schema = get_schema_for_company(company_code)

        # 処理タイプに応じた処理を実行
        if process_type == "daily_summary":
            result = self._execute_daily_summary(schema, target_date)
        elif process_type == "monthly_close":
            result = self._execute_monthly_close(schema, target_date)
        elif process_type == "data_sync":
            result = self._execute_data_sync(schema)

        result["company_code"] = company_code
        result["schema"] = schema
        result["process_type"] = process_type
        result["success"] = True

        return result

    def _execute_daily_summary(self, schema: str, target_date: str = None) -> dict:
        """日次集計処理"""
        logger.info("日次集計処理 開始", extra={"target_date": target_date})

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
        logger.info("月次締め処理 開始", extra={"target_date": target_date})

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

        logger.info("月次締め処理 完了", extra={"closed_count": len(closed_ids)})

        return {
            "message": "Monthly close completed",
            "target_month": target_date,
            "closed_count": len(closed_ids),
            "closed_ids": closed_ids,
        }

    def _execute_data_sync(self, schema: str) -> dict:
        """データ同期処理"""
        logger.info("データ同期処理 開始")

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

        logger.info("データ同期処理 完了", extra={"total_records": total_count})

        return {
            "message": "Data sync completed",
            "total_records": total_count,
            "recent_records": recent_records,
        }


# Lambdaエントリーポイント
lambda_handler = CompanyBatchHandler()
