"""グローバル例外ハンドラー

Java/Spring Boot の @ControllerAdvice + @ExceptionHandler に相当する
例外処理の一元管理を提供します。

Usage:
    from shared.exception_handler import global_exception_handler

    # BaseHandler内で使用
    except Exception as e:
        return global_exception_handler.handle(e, context)

    # カスタムハンドラーの登録
    global_exception_handler.register(CustomError, handle_custom_error)
"""

import time
from dataclasses import dataclass
from typing import Callable, Protocol, Type

from shared.exceptions import AppError


class LoggerProtocol(Protocol):
    """Logger インターフェース"""

    def warning(self, message: str, extra: dict = None) -> None: ...
    def exception(self, message: str, extra: dict = None) -> None: ...


@dataclass
class ExceptionContext:
    """例外処理に必要なコンテキスト情報"""

    start_time: float
    handler_name: str
    module_name: str
    logger: LoggerProtocol

    @property
    def elapsed_ms(self) -> float:
        """経過時間（ミリ秒）"""
        return round((time.time() - self.start_time) * 1000, 2)


# 例外ハンドラーの型定義
ExceptionHandlerFunc = Callable[[Exception, ExceptionContext], dict]


class ExceptionHandler:
    """
    グローバル例外ハンドラー

    例外タイプごとにハンドラーを登録し、発生した例外を適切なハンドラーに委譲します。
    Spring の @ControllerAdvice に相当する機能を提供します。

    Note:
        ハンドラーは登録順に評価されます。
        より具体的な例外タイプを先に登録してください。
    """

    def __init__(self):
        self._handlers: list[tuple[Type[Exception], ExceptionHandlerFunc]] = []

    def register(
        self, exception_type: Type[Exception], handler: ExceptionHandlerFunc
    ) -> "ExceptionHandler":
        """
        例外タイプとハンドラーを登録

        Args:
            exception_type: 捕捉する例外タイプ
            handler: 例外を処理する関数

        Returns:
            self（メソッドチェーン用）

        Example:
            handler.register(AppError, handle_app_error)
                   .register(Exception, handle_unexpected)
        """
        self._handlers.append((exception_type, handler))
        return self

    def handle(self, exception: Exception, context: ExceptionContext) -> dict:
        """
        例外を適切なハンドラーに委譲

        Args:
            exception: 発生した例外
            context: 例外処理に必要なコンテキスト情報

        Returns:
            エラーレスポンス辞書

        Raises:
            Exception: 登録されていない例外タイプの場合は再送出
        """
        for exc_type, handler in self._handlers:
            if isinstance(exception, exc_type):
                return handler(exception, context)

        # 未登録の例外は再送出
        raise exception


# =============================================================================
# デフォルト例外ハンドラー関数
# =============================================================================


def handle_app_error(error: AppError, ctx: ExceptionContext) -> dict:
    """
    AppError（想定内エラー）の処理

    バリデーションエラー、ビジネスロジックエラーなど、
    アプリケーションで想定されるエラーを処理します。
    """
    ctx.logger.warning(
        f"{ctx.handler_name} - AppError",
        extra={
            "handler": ctx.handler_name,
            "handler_module": ctx.module_name,
            "elapsed_ms": ctx.elapsed_ms,
            "error_code": error.error_code,
            "error_message": error.message,
            "error_details": error.details,
            "success": False,
        },
    )
    return {"success": False, "error": error.to_dict()}


def handle_unexpected_error(error: Exception, ctx: ExceptionContext) -> dict:
    """
    予期しないエラーの処理

    システムエラー、外部サービスエラーなど、
    想定外のエラーを処理します。
    スタックトレースをログに出力します。
    """
    ctx.logger.exception(
        f"{ctx.handler_name} - UnexpectedError",
        extra={
            "handler": ctx.handler_name,
            "handler_module": ctx.module_name,
            "elapsed_ms": ctx.elapsed_ms,
            "error_type": type(error).__name__,
            "error_message": str(error),
            "success": False,
        },
    )
    return {
        "success": False,
        "error": {
            "error_code": "INTERNAL_ERROR",
            "message": "予期しないエラーが発生しました",
            "details": {
                "error_type": type(error).__name__,
                "error_message": str(error),
            },
        },
    }


# =============================================================================
# デフォルトインスタンス
# =============================================================================

# グローバル例外ハンドラー（AppError → Exception の順で登録）
global_exception_handler = ExceptionHandler()
global_exception_handler.register(AppError, handle_app_error)
global_exception_handler.register(Exception, handle_unexpected_error)
