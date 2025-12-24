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

Examples:
    # 1. カスタム例外ハンドラーの登録
    # ----------------------------------
    from shared.exception_handler import (
        ExceptionContext,
        ExceptionHandler,
        global_exception_handler,
    )
    from shared.exceptions import DatabaseError

    def handle_database_error(error: DatabaseError, ctx: ExceptionContext) -> dict:
        '''DB接続エラー専用のハンドラー'''
        ctx.logger.error(
            f"{ctx.batch_name} - DatabaseError",
            extra={
                "batch_id": ctx.batch_id,
                "error_message": str(error),
            },
        )
        return {
            "success": False,
            "error": {
                "error_code": "DATABASE_ERROR",
                "message": "データベース接続に失敗しました",
            },
        }

    # DatabaseError を AppError より先に登録（より具体的な例外を先に）
    global_exception_handler.register(DatabaseError, handle_database_error)

    # 2. ハンドラー内での例外処理フロー
    # ----------------------------------
    class MyHandler(BaseHandler):
        def handle(self, event: dict, context: LambdaContext) -> dict:
            # ビジネスロジック内で例外を発生させる
            if not input_data.id:
                raise ValidationError("IDは必須です", field="id")

            todo = get_todo(input_data.id)
            if not todo:
                raise NotFoundError("Todoが見つかりません", resource="Todo")

            # → これらは BaseHandler.__call__ で捕捉され、
            #   global_exception_handler.handle() に委譲される

    # 3. 例外ハンドラーの評価順序
    # ----------------------------------
    # 登録順に評価されるため、継承関係に注意:
    #
    #   AppError (基底)
    #     ├── ValidationError
    #     ├── NotFoundError
    #     └── DatabaseError
    #
    # NG: AppError を先に登録すると、すべての派生例外が AppError で処理される
    # OK: 具体的な例外（DatabaseError等）を先に登録する
    #
    # handler.register(DatabaseError, handle_db)    # 先に評価
    # handler.register(AppError, handle_app)        # 後に評価
    # handler.register(Exception, handle_unexpected)  # 最後に評価

    # 4. テスト時のモック
    # ----------------------------------
    from unittest.mock import MagicMock

    mock_handler = ExceptionHandler()
    mock_handler.register(Exception, lambda e, ctx: {"success": False, "mocked": True})
    handler.exception_handler = mock_handler  # テスト用に差し替え
"""

import time
from dataclasses import dataclass
from typing import Callable, Type

from shared.exceptions import (
    AppError,
    BusinessError,
    ConnectionError,
    DatabaseError,
    DuplicateRecordError,
    NotFoundError,
    RecordNotFoundError,
    ValidationError,
)
from shared.log_utils import ContextualLogger


@dataclass
class ExceptionContext:
    """例外処理に必要なコンテキスト情報"""

    start_time: float
    batch_id: str
    batch_name: str
    module_name: str
    logger: ContextualLogger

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


def _build_error_extra(ctx: ExceptionContext, error: Exception, **kwargs) -> dict:
    """エラーログ用の共通 extra フィールドを構築"""
    base = {
        "batch_id": ctx.batch_id,
        "batch_name": ctx.batch_name,
        "module_name": ctx.module_name,
        "elapsed_ms": ctx.elapsed_ms,
        "success": False,
    }
    base.update(kwargs)
    return base


def handle_validation_error(error: ValidationError, ctx: ExceptionContext) -> dict:
    """
    ValidationError（入力バリデーションエラー）の処理

    ユーザー入力の不正に対するエラー。
    ログレベル: WARNING（ユーザー起因のため）
    """
    ctx.logger.warning(
        f"{ctx.batch_name} - ValidationError",
        extra=_build_error_extra(
            ctx,
            error,
            error_code=error.error_code,
            error_message=error.message,
            field=error.field,
        ),
    )
    return {"success": False, "error": error.to_dict()}


def handle_not_found_error(error: NotFoundError, ctx: ExceptionContext) -> dict:
    """
    NotFoundError（リソース未検出エラー）の処理

    指定されたリソースが見つからない場合のエラー。
    ログレベル: WARNING
    """
    ctx.logger.warning(
        f"{ctx.batch_name} - NotFoundError",
        extra=_build_error_extra(
            ctx,
            error,
            error_code=error.error_code,
            error_message=error.message,
            error_details=error.details,
        ),
    )
    return {"success": False, "error": error.to_dict()}


def handle_business_error(error: BusinessError, ctx: ExceptionContext) -> dict:
    """
    BusinessError（業務ロジックエラー）の処理

    業務ルール違反などのエラー。
    ログレベル: WARNING
    """
    ctx.logger.warning(
        f"{ctx.batch_name} - BusinessError",
        extra=_build_error_extra(
            ctx,
            error,
            error_code=error.error_code,
            error_message=error.message,
            error_details=error.details,
        ),
    )
    return {"success": False, "error": error.to_dict()}


def handle_connection_error(error: ConnectionError, ctx: ExceptionContext) -> dict:
    """
    ConnectionError（DB接続エラー）の処理

    データベースへの接続に失敗した場合のエラー。
    ログレベル: ERROR（システム障害の可能性）
    """
    ctx.logger.error(
        f"{ctx.batch_name} - ConnectionError",
        extra=_build_error_extra(
            ctx,
            error,
            error_code=error.error_code,
            error_message=error.message,
        ),
    )
    return {"success": False, "error": error.to_dict()}


def handle_duplicate_record_error(error: DuplicateRecordError, ctx: ExceptionContext) -> dict:
    """
    DuplicateRecordError（重複レコードエラー）の処理

    一意制約違反によるエラー。
    ログレベル: WARNING（ユーザー操作起因の可能性）
    """
    ctx.logger.warning(
        f"{ctx.batch_name} - DuplicateRecordError",
        extra=_build_error_extra(
            ctx,
            error,
            error_code=error.error_code,
            error_message=error.message,
        ),
    )
    return {"success": False, "error": error.to_dict()}


def handle_database_error(error: DatabaseError, ctx: ExceptionContext) -> dict:
    """
    DatabaseError（データベースエラー）の処理

    その他のデータベース関連エラー。
    ログレベル: ERROR
    """
    ctx.logger.error(
        f"{ctx.batch_name} - DatabaseError",
        extra=_build_error_extra(
            ctx,
            error,
            error_code=error.error_code,
            error_message=error.message,
        ),
    )
    return {"success": False, "error": error.to_dict()}


def handle_app_error(error: AppError, ctx: ExceptionContext) -> dict:
    """
    AppError（想定内エラー）の処理

    その他のアプリケーションエラー（基底クラス用フォールバック）。
    ログレベル: WARNING
    """
    ctx.logger.warning(
        f"{ctx.batch_name} - AppError",
        extra=_build_error_extra(
            ctx,
            error,
            error_code=error.error_code,
            error_message=error.message,
            error_details=error.details,
        ),
    )
    return {"success": False, "error": error.to_dict()}


def handle_unexpected_error(error: Exception, ctx: ExceptionContext) -> dict:
    """
    予期しないエラーの処理

    システムエラー、外部サービスエラーなど、
    想定外のエラーを処理します。
    スタックトレースをログに出力します。
    ログレベル: ERROR（スタックトレース付き）
    """
    ctx.logger.exception(
        f"{ctx.batch_name} - UnexpectedError",
        extra=_build_error_extra(
            ctx,
            error,
            error_type=type(error).__name__,
            error_message=str(error),
        ),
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

# グローバル例外ハンドラー
# 登録順序: 具体的な例外 → 基底例外 → Exception
#
# 例外階層:
#   AppError
#   ├── ValidationError
#   ├── NotFoundError
#   │   └── RecordNotFoundError（NotFoundError で処理）
#   ├── BusinessError
#   └── DatabaseError
#       ├── ConnectionError
#       └── DuplicateRecordError
#
global_exception_handler = ExceptionHandler()

# 1. 最も具体的な例外（DB関連）
global_exception_handler.register(ConnectionError, handle_connection_error)
global_exception_handler.register(DuplicateRecordError, handle_duplicate_record_error)
global_exception_handler.register(DatabaseError, handle_database_error)

# 2. ビジネスロジック関連
global_exception_handler.register(ValidationError, handle_validation_error)
global_exception_handler.register(NotFoundError, handle_not_found_error)  # RecordNotFoundError も含む
global_exception_handler.register(BusinessError, handle_business_error)

# 3. 基底クラス（フォールバック）
global_exception_handler.register(AppError, handle_app_error)

# 4. 想定外エラー（最後に評価）
global_exception_handler.register(Exception, handle_unexpected_error)
