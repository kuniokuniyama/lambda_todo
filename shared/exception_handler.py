"""グローバル例外ハンドラー

Java/Spring Boot の @ControllerAdvice + @ExceptionHandler に相当する
例外処理の一元管理を提供します。

Usage:
    from shared.exception_handler import ExceptionHandler
    from shared.log_utils import logger

    # BaseHandler内で使用
    self.exception_handler = ExceptionHandler(logger)

    except Exception as e:
        return self.exception_handler.handle(e, start_time)

    # カスタムハンドラーの登録
    exception_handler.register(CustomError, handle_custom_error)

Examples:
    # 1. カスタム例外ハンドラーの登録
    # ----------------------------------
    from shared.exception_handler import ExceptionHandler
    from shared.exceptions import DatabaseError
    from shared.log_utils import logger, LogContext

    def handle_database_error(
        error: DatabaseError, start_time: float, log_context: LogContext
    ) -> dict:
        '''DB接続エラー専用のハンドラー'''
        logger.error(
            f"[{log_context.batch_id}] - DatabaseError",
            extra={"error_message": str(error)},
        )
        return {
            "success": False,
            "error": {
                "error_code": "DATABASE_ERROR",
                "message": "データベース接続に失敗しました",
            },
        }

    exception_handler.register(DatabaseError, handle_database_error)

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
            #   exception_handler.handle() に委譲される

    # 3. 例外ハンドラーの評価順序
    # ----------------------------------
    # 登録順に評価されるため、継承関係に注意:
    #
    #   BatchError (基底)
    #     ├── ValidationError
    #     ├── NotFoundError
    #     └── DatabaseError
    #
    # NG: BatchError を先に登録すると、すべての派生例外が BatchError で処理される
    # OK: 具体的な例外（DatabaseError等）を先に登録する

    # 4. テスト時のモック
    # ----------------------------------
    from unittest.mock import MagicMock

    mock_logger = MagicMock()
    mock_handler = ExceptionHandler(mock_logger)
    mock_handler.register(Exception, lambda e, t, ctx: {"success": False, "mocked": True})
    handler.exception_handler = mock_handler  # テスト用に差し替え
"""

import time
from dataclasses import asdict
from datetime import datetime, timezone
from typing import Callable, Type

from shared.exceptions import (
    BatchError,
    BusinessError,
    ConnectionError,
    DatabaseError,
    DuplicateRecordError,
    NotFoundError,
    ValidationError,
)
from shared.log_utils import ContextualLogger, LogContext, logger as default_logger


# 例外ハンドラーの型定義
# (exception, start_time, log_context) -> dict
ExceptionHandlerFunc = Callable[[Exception, float, LogContext], dict]


class ExceptionHandler:
    """
    グローバル例外ハンドラー

    例外タイプごとにハンドラーを登録し、発生した例外を適切なハンドラーに委譲します。
    Spring の @ControllerAdvice に相当する機能を提供します。

    Args:
        logger: ログ出力用のロガー（DI）

    Note:
        ハンドラーは登録順に評価されます。
        より具体的な例外タイプを先に登録してください。
    """

    def __init__(self, logger: ContextualLogger):
        self._handlers: list[tuple[Type[Exception], ExceptionHandlerFunc]] = []
        self._logger = logger

    def register(
        self, exception_type: Type[Exception], handler: ExceptionHandlerFunc
    ) -> "ExceptionHandler":
        """
        例外タイプとハンドラーを登録

        Args:
            exception_type: 捕捉する例外タイプ
            handler: 例外を処理する関数 (exception, start_time, log_context) -> dict

        Returns:
            self（メソッドチェーン用）

        Example:
            handler.register(BatchError, handle_batch_error)
                   .register(Exception, handle_unexpected)
        """
        self._handlers.append((exception_type, handler))
        return self

    def handle(self, exception: Exception, start_time: float) -> dict:
        """
        例外を適切なハンドラーに委譲

        Args:
            exception: 発生した例外
            start_time: 処理開始時刻（time.time()）

        Returns:
            エラーレスポンス辞書

        Raises:
            Exception: 登録されていない例外タイプの場合は再送出
        """
        log_context = self._logger.log_context
        for exc_type, handler in self._handlers:
            if isinstance(exception, exc_type):
                return handler(exception, start_time, log_context)

        # 未登録の例外は再送出
        raise exception


# =============================================================================
# デフォルト例外ハンドラー関数
# =============================================================================


def _build_error_extra(start_time: float, log_context: LogContext, **kwargs) -> dict:
    """エラーログ用の共通 extra フィールドを構築

    LogContext のフィールド（batch_id, batch_name, module_name, company_code）と
    start_time, end_time, elapsed_ms を必ず出力する。

    Args:
        start_time: 処理開始時刻（time.time()）
        log_context: ログコンテキスト（LogContext インスタンス）
        **kwargs: 追加フィールド

    Note:
        LogContext のフィールドは dataclasses.fields() で動的に取得するため、
        LogContext にフィールドを追加しても、このメソッドは自動的に追従する。
    """
    start_datetime = datetime.fromtimestamp(start_time, tz=timezone.utc)
    end_time = time.time()
    end_datetime = datetime.fromtimestamp(end_time, tz=timezone.utc)
    elapsed_ms = round((end_time - start_time) * 1000, 2)

    # log_context から LogContext のフィールドを取得
    base = asdict(log_context)

    # 時刻フィールドを追加
    base.update({
        "start_time": start_datetime.isoformat(),
        "end_time": end_datetime.isoformat(),
        "elapsed_ms": elapsed_ms,
    })
    base.update(kwargs)
    return base


def _get_log_prefix(log_context: LogContext) -> str:
    """ログ出力用のプレフィックスを取得（[batch_id] batch_name 形式）"""
    return f"[{log_context.batch_id}] {log_context.batch_name}"


def handle_validation_error(
    error: ValidationError, start_time: float, log_context: LogContext
) -> dict:
    """
    ValidationError（入力バリデーションエラー）の処理

    ユーザー入力の不正に対するエラー。
    ログレベル: WARNING（ユーザー起因のため）
    """
    default_logger.warning(
        f"{_get_log_prefix(log_context)} - ValidationError",
        extra=_build_error_extra(
            start_time,
            log_context,
            error_code=error.error_code,
            error_message=error.message,
            field=error.field,
        ),
    )
    return {"success": False, "error": error.to_dict()}


def handle_not_found_error(
    error: NotFoundError, start_time: float, log_context: LogContext
) -> dict:
    """
    NotFoundError（リソース未検出エラー）の処理

    指定されたリソースが見つからない場合のエラー。
    ログレベル: WARNING
    """
    default_logger.warning(
        f"{_get_log_prefix(log_context)} - NotFoundError",
        extra=_build_error_extra(
            start_time,
            log_context,
            error_code=error.error_code,
            error_message=error.message,
            error_details=error.details,
        ),
    )
    return {"success": False, "error": error.to_dict()}


def handle_business_error(
    error: BusinessError, start_time: float, log_context: LogContext
) -> dict:
    """
    BusinessError（業務ロジックエラー）の処理

    業務ルール違反などのエラー。
    ログレベル: WARNING
    """
    default_logger.warning(
        f"{_get_log_prefix(log_context)} - BusinessError",
        extra=_build_error_extra(
            start_time,
            log_context,
            error_code=error.error_code,
            error_message=error.message,
            error_details=error.details,
        ),
    )
    return {"success": False, "error": error.to_dict()}


def handle_connection_error(
    error: ConnectionError, start_time: float, log_context: LogContext
) -> dict:
    """
    ConnectionError（DB接続エラー）の処理

    データベースへの接続に失敗した場合のエラー。
    ログレベル: ERROR（システム障害の可能性）
    """
    default_logger.error(
        f"{_get_log_prefix(log_context)} - ConnectionError",
        extra=_build_error_extra(
            start_time,
            log_context,
            error_code=error.error_code,
            error_message=error.message,
        ),
    )
    return {"success": False, "error": error.to_dict()}


def handle_duplicate_record_error(
    error: DuplicateRecordError, start_time: float, log_context: LogContext
) -> dict:
    """
    DuplicateRecordError（重複レコードエラー）の処理

    一意制約違反によるエラー。
    ログレベル: WARNING（ユーザー操作起因の可能性）
    """
    default_logger.warning(
        f"{_get_log_prefix(log_context)} - DuplicateRecordError",
        extra=_build_error_extra(
            start_time,
            log_context,
            error_code=error.error_code,
            error_message=error.message,
        ),
    )
    return {"success": False, "error": error.to_dict()}


def handle_database_error(
    error: DatabaseError, start_time: float, log_context: LogContext
) -> dict:
    """
    DatabaseError（データベースエラー）の処理

    その他のデータベース関連エラー。
    ログレベル: ERROR
    """
    default_logger.error(
        f"{_get_log_prefix(log_context)} - DatabaseError",
        extra=_build_error_extra(
            start_time,
            log_context,
            error_code=error.error_code,
            error_message=error.message,
        ),
    )
    return {"success": False, "error": error.to_dict()}


def handle_batch_error(
    error: BatchError, start_time: float, log_context: LogContext
) -> dict:
    """
    BatchError（想定内エラー）の処理

    その他のバッチ処理エラー（基底クラス用フォールバック）。
    ログレベル: WARNING
    """
    default_logger.warning(
        f"{_get_log_prefix(log_context)} - BatchError",
        extra=_build_error_extra(
            start_time,
            log_context,
            error_code=error.error_code,
            error_message=error.message,
            error_details=error.details,
        ),
    )
    return {"success": False, "error": error.to_dict()}


def handle_unexpected_error(
    error: Exception, start_time: float, log_context: LogContext
) -> dict:
    """
    予期しないエラーの処理

    システムエラー、外部サービスエラーなど、
    想定外のエラーを処理します。
    スタックトレースをログに出力します。
    ログレベル: ERROR（スタックトレース付き）
    """
    default_logger.exception(
        f"{_get_log_prefix(log_context)} - UnexpectedError",
        extra=_build_error_extra(
            start_time,
            log_context,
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
# ファクトリ関数
# =============================================================================


def create_exception_handler(logger: ContextualLogger) -> ExceptionHandler:
    """
    デフォルト設定の ExceptionHandler を作成

    登録順序: 具体的な例外 → 基底例外 → Exception

    例外階層:
      BatchError
      ├── ValidationError
      ├── NotFoundError
      │   └── RecordNotFoundError（NotFoundError で処理）
      ├── BusinessError
      └── DatabaseError
          ├── ConnectionError
          └── DuplicateRecordError

    Args:
        logger: ログ出力用のロガー

    Returns:
        設定済みの ExceptionHandler
    """
    handler = ExceptionHandler(logger)

    # 1. 最も具体的な例外（DB関連）
    handler.register(ConnectionError, handle_connection_error)
    handler.register(DuplicateRecordError, handle_duplicate_record_error)
    handler.register(DatabaseError, handle_database_error)

    # 2. ビジネスロジック関連
    handler.register(ValidationError, handle_validation_error)
    handler.register(NotFoundError, handle_not_found_error)  # RecordNotFoundError も含む
    handler.register(BusinessError, handle_business_error)

    # 3. 基底クラス（フォールバック）
    handler.register(BatchError, handle_batch_error)

    # 4. 想定外エラー（最後に評価）
    handler.register(Exception, handle_unexpected_error)

    return handler


# =============================================================================
# デフォルトインスタンス（シングルトン）
# =============================================================================

# グローバル例外ハンドラー
# BaseHandler から参照される
default_exception_handler = create_exception_handler(default_logger)
