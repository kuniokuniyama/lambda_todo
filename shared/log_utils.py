"""ロガー共通モジュール（AWS Lambda Powertools 統合）

Logger, Tracer, Metrics を統合して提供。
BaseHandler および exception_handler で使用する純粋なロギングユーティリティ。

Usage:
    from shared.log_utils import logger, tracer, metrics

    # ログ出力
    logger.info("message")

    # トレーシング
    @tracer.capture_method
    def my_function():
        ...

    # メトリクス
    metrics.add_metric(name="Count", value=1, unit=MetricUnit.Count)
"""

import time
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Any

from aws_lambda_powertools import Logger, Metrics, Tracer


@dataclass
class LogContext:
    """ログ出力用の共通コンテキスト

    全ログに自動付与される共通フィールドを定義。
    BaseHandler で設定し、処理中の全ログに含まれる。

    Attributes:
        batch_id: バッチID（一意識別子）
        batch_name: バッチ処理名（ログ表示用）
        module_name: モジュール名（__module__）
        company_code: 会社コード
    """

    batch_id: str
    batch_name: str
    module_name: str
    company_code: str

# ベースロガー
_base_logger = Logger(service="todo-api")


class ContextualLogger:
    """
    アプリケーション用カスタムロガー

    機能:
    - 会社コード・スキーマなどのコンテキスト管理
    - 処理開始/終了の自動ログ出力
    - 処理時間の自動計測
    - エラー時のコンテキスト自動付与
    """

    def __init__(self):
        self._logger = _base_logger
        self._context: dict[str, Any] = {}

    def set_context(self, ctx: LogContext) -> None:
        """
        ログコンテキストを設定する

        Args:
            ctx: ログコンテキスト（全ログに自動付与される）
        """
        self._context = asdict(ctx)
        self._logger.append_keys(**self._context)

    @property
    def context(self) -> dict[str, Any]:
        """現在のコンテキストを取得"""
        return self._context.copy()

    def clear_context(self) -> None:
        """コンテキストをクリアする"""
        keys_to_remove = list(self._context.keys())
        self._context = {}
        if keys_to_remove:
            self._logger.remove_keys(keys_to_remove)

    def _merge_extra(self, extra: dict | None = None) -> dict:
        """コンテキストとextraをマージする"""
        merged = {**self._context}
        if extra:
            merged.update(extra)
        return merged

    def info(self, message: str, extra: dict | None = None) -> None:
        """INFOレベルのログを出力"""
        self._logger.info(message, extra=self._merge_extra(extra))

    def warning(self, message: str, extra: dict | None = None) -> None:
        """WARNINGレベルのログを出力"""
        self._logger.warning(message, extra=self._merge_extra(extra))

    def error(self, message: str, extra: dict | None = None) -> None:
        """ERRORレベルのログを出力"""
        self._logger.error(message, extra=self._merge_extra(extra))

    def exception(self, message: str, extra: dict | None = None) -> None:
        """例外情報付きでERRORログを出力"""
        self._logger.exception(message, extra=self._merge_extra(extra))

    def debug(self, message: str, extra: dict | None = None) -> None:
        """DEBUGレベルのログを出力"""
        self._logger.debug(message, extra=self._merge_extra(extra))

    def log_start(self, start_time: float) -> None:
        """
        処理開始ログを出力

        Args:
            start_time: 処理開始時刻（time.time()）
        """
        start_datetime = datetime.fromtimestamp(start_time, tz=timezone.utc)
        batch_name = self._context.get("batch_name", "")
        self._logger.info(
            f"{batch_name} - Start",
            extra={"start_time": start_datetime.isoformat()},
        )

    def log_end(self, start_time: float, success: bool = True) -> None:
        """
        処理終了ログを出力

        Args:
            start_time: 処理開始時刻（time.time()）
            success: 成功フラグ
        """
        end_time = time.time()
        end_datetime = datetime.fromtimestamp(end_time, tz=timezone.utc)
        elapsed_ms = (end_time - start_time) * 1000
        batch_name = self._context.get("batch_name", "")
        status = "Completed" if success else "Failed"
        self._logger.info(
            f"{batch_name} - {status}",
            extra={
                "end_time": end_datetime.isoformat(),
                "elapsed_ms": round(elapsed_ms, 2),
                "success": success,
            },
        )


# シングルトンインスタンス
logger = ContextualLogger()

# Tracer インスタンス（X-Ray トレーシング用）
# 環境変数 POWERTOOLS_SERVICE_NAME でサービス名を設定
tracer = Tracer()

# Metrics インスタンス（CloudWatch メトリクス用）
# 環境変数 POWERTOOLS_METRICS_NAMESPACE で名前空間を設定
metrics = Metrics()
