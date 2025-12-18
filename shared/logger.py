"""ロガー共通モジュール（AWS Lambda Powertools 統合）

Logger, Tracer, Metrics を統合して提供。

Usage:
    from shared.logger import logger, tracer, metrics

    # ログ出力
    logger.info("message")

    # トレーシング
    @tracer.capture_method
    def my_function():
        ...

    # メトリクス
    metrics.add_metric(name="Count", value=1, unit=MetricUnit.Count)
"""

import functools
import time
from typing import Any, Callable, Optional

from aws_lambda_powertools import Logger, Metrics, Tracer

from shared.exceptions import AppError

# ベースロガー
_base_logger = Logger(service="todo-api")


class AppLogger:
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
logger = AppLogger()

# Tracer インスタンス（X-Ray トレーシング用）
# 環境変数 POWERTOOLS_SERVICE_NAME でサービス名を設定
tracer = Tracer()

# Metrics インスタンス（CloudWatch メトリクス用）
# 環境変数 POWERTOOLS_METRICS_NAMESPACE で名前空間を設定
metrics = Metrics()


def handler_wrapper(name: Optional[str] = None, log_event: bool = False) -> Callable:
    """
    Lambda関数用統合デコレータ

    機能:
    - 処理開始/終了の自動ログ出力
    - 処理時間の自動計測
    - エラーハンドリング（AppError系は適切なレスポンスに変換）
    - EventBridgeのdetailからコンテキスト自動抽出

    Args:
        name: 処理名（省略時は関数名）
        log_event: イベント内容をログ出力するか

    Usage:
        @handler_wrapper(name="Todo一覧取得")
        def lambda_handler(event, context):
            ...

    エラーレスポンス形式:
        {
            "success": False,
            "error": {
                "error_code": "VALIDATION_ERROR",
                "message": "titleは必須です",
                "details": {"field": "title"}
            }
        }
    """

    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(event: dict, context: Any) -> dict:
            handler_name = name or func.__name__
            module_name = func.__module__
            start_time = time.time()

            # EventBridgeのdetailからコンテキストを自動抽出
            detail = event.get("detail", {})
            company_code = detail.get("company_code")
            if company_code:
                from shared.company_schema import get_schema_for_company

                try:
                    schema = get_schema_for_company(company_code)
                    logger.set_context(company_code=company_code, schema=schema)
                except ValueError:
                    logger.set_context(company_code=company_code)

            # 開始ログ
            start_extra = {"handler": handler_name, "module": module_name}
            if log_event:
                start_extra["event"] = event
            logger.info(f"{handler_name} - Start", extra=start_extra)

            try:
                # 関数実行
                result = func(event, context)

                # 終了ログ
                elapsed_ms = (time.time() - start_time) * 1000
                logger.info(
                    f"{handler_name} - Completed",
                    extra={
                        "handler": handler_name,
                        "module": module_name,
                        "elapsed_ms": round(elapsed_ms, 2),
                        "success": True,
                    },
                )
                return result

            except AppError as e:
                # アプリケーションエラー（想定内エラー）
                elapsed_ms = (time.time() - start_time) * 1000
                logger.warning(
                    f"{handler_name} - AppError",
                    extra={
                        "handler": handler_name,
                        "module": module_name,
                        "elapsed_ms": round(elapsed_ms, 2),
                        "error_code": e.error_code,
                        "error_message": e.message,
                        "error_details": e.details,
                        "success": False,
                    },
                )
                return {"success": False, "error": e.to_dict()}

            except Exception as e:
                # 予期しないエラー
                elapsed_ms = (time.time() - start_time) * 1000
                logger.exception(
                    f"{handler_name} - UnexpectedError",
                    extra={
                        "handler": handler_name,
                        "module": module_name,
                        "elapsed_ms": round(elapsed_ms, 2),
                        "error_type": type(e).__name__,
                        "error_message": str(e),
                        "success": False,
                    },
                )
                return {
                    "success": False,
                    "error": {
                        "error_code": "INTERNAL_ERROR",
                        "message": "予期しないエラーが発生しました",
                        "details": {"error_type": type(e).__name__, "error_message": str(e)},
                    },
                }

            finally:
                # コンテキストをクリア
                logger.clear_context()

        return wrapper

    return decorator
