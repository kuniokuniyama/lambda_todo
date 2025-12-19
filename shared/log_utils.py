"""ロガー共通モジュール（AWS Lambda Powertools 統合）

Logger, Tracer, Metrics を統合して提供。
BaseHandler および exception_handler で使用する純粋なロギングユーティリティ。

Note:
    handler_wrapper（デコレータ版）は shared/logger.py に残しています。
    新規実装では BaseHandler パターンを推奨します。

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

from typing import Any, Optional

from aws_lambda_powertools import Logger, Metrics, Tracer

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

    def set_context(
        self, company_code: Optional[str] = None, schema: Optional[str] = None, **kwargs
    ) -> None:
        """
        ログコンテキストを設定する

        Args:
            company_code: 会社コード
            schema: スキーマ名
            **kwargs: その他のコンテキスト情報
        """
        if company_code:
            self._context["company_code"] = company_code
        if schema:
            self._context["schema"] = schema
        self._context.update(kwargs)

        # Powertoolsのロガーにも追加
        self._logger.append_keys(**self._context)

    def clear_context(self) -> None:
        """コンテキストをクリアする"""
        keys_to_remove = list(self._context.keys())
        self._context = {}
        if keys_to_remove:
            self._logger.remove_keys(keys_to_remove)

    def _merge_extra(self, extra: Optional[dict] = None) -> dict:
        """コンテキストとextraをマージする"""
        merged = {**self._context}
        if extra:
            merged.update(extra)
        return merged

    def info(self, message: str, extra: Optional[dict] = None) -> None:
        """INFOレベルのログを出力"""
        self._logger.info(message, extra=self._merge_extra(extra))

    def warning(self, message: str, extra: Optional[dict] = None) -> None:
        """WARNINGレベルのログを出力"""
        self._logger.warning(message, extra=self._merge_extra(extra))

    def error(self, message: str, extra: Optional[dict] = None) -> None:
        """ERRORレベルのログを出力"""
        self._logger.error(message, extra=self._merge_extra(extra))

    def exception(self, message: str, extra: Optional[dict] = None) -> None:
        """例外情報付きでERRORログを出力"""
        self._logger.exception(message, extra=self._merge_extra(extra))

    def debug(self, message: str, extra: Optional[dict] = None) -> None:
        """DEBUGレベルのログを出力"""
        self._logger.debug(message, extra=self._merge_extra(extra))


# シングルトンインスタンス
logger = ContextualLogger()

# Tracer インスタンス（X-Ray トレーシング用）
# 環境変数 POWERTOOLS_SERVICE_NAME でサービス名を設定
tracer = Tracer()

# Metrics インスタンス（CloudWatch メトリクス用）
# 環境変数 POWERTOOLS_METRICS_NAMESPACE で名前空間を設定
metrics = Metrics()
