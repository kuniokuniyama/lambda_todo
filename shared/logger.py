"""ロガー共通モジュール（AWS Lambda Powertools 統合）

Logger, Tracer, Metrics を統合して提供。

Note:
    ContextualLogger の実装は shared/log_utils.py に移動しました。
    このファイルは後方互換性のために再エクスポートを提供します。
    新規実装では BaseHandler パターンを推奨します。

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

# log_utils から再エクスポート（後方互換性）
from shared.log_utils import ContextualLogger, logger, metrics, tracer

from shared.exceptions import AppError

# 後方互換性のためのエイリアス
AppLogger = ContextualLogger


def handler_wrapper(name: Optional[str] = None, log_event: bool = False) -> Callable:
    """
    Lambda関数用統合デコレータ

    Note:
        このデコレータは後方互換性のために残しています。
        新規実装では BaseHandler パターンを推奨します。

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
