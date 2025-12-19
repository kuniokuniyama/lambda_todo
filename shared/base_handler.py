"""Lambda関数用ベースハンドラー（クラスベース版）

デコレータ版 @handler_wrapper と同等の機能をクラスベースで提供。
Javaライクな継承パターンを好むチーム向け。

機能:
- 処理開始/終了の自動ログ出力
- 処理時間の自動計測
- EventBridgeのdetailからコンテキスト自動抽出
- エラーハンドリング（AppError系は適切なレスポンスに変換）
- ライフサイクルフック（before_handle, after_handle）

Usage:
    class ListTodosHandler(BaseHandler):
        @property
        def batch_id(self) -> str:
            return "BATCH-TODO-001"

        @property
        def batch_name(self) -> str:
            return "Todo一覧取得"

        def handle(self, event: dict, context) -> dict:
            return {"success": True, "todos": [...]}

    lambda_handler = ListTodosHandler()
"""

import time
from abc import ABC, abstractmethod
from typing import Any, TypeVar

from pydantic import BaseModel
from pydantic import ValidationError as PydanticValidationError

from shared.company_schema import get_schema_for_company
from shared.exception_handler import ExceptionContext, global_exception_handler
from shared.exceptions import ValidationError
from shared.log_utils import logger

# 入力モデルの型変数
T = TypeVar("T", bound=BaseModel)


class BaseHandler(ABC):
    """
    Lambda関数のベースハンドラー（Template Methodパターン）

    Attributes:
        batch_id (str): バッチID（一意識別子、サブクラスで実装必須）
        batch_name (str): バッチ処理名（ログ表示用、サブクラスで実装必須）
        logger: ロガーインスタンス
    """

    @property
    @abstractmethod
    def batch_id(self) -> str:
        """バッチID（一意識別子、サブクラスで実装必須）"""
        pass

    @property
    @abstractmethod
    def batch_name(self) -> str:
        """バッチ処理名（ログ表示用、サブクラスで実装必須）"""
        pass

    def __init__(self):
        """コンストラクタ（依存性の注入）"""
        self.logger = logger
        self.exception_handler = global_exception_handler

    def __call__(self, event: dict, context: Any) -> dict:
        """
        Lambda関数のエントリーポイント（Template Method）

        処理フロー:
        1. コンテキスト抽出・設定
        2. 開始ログ出力
        3. before_handle() フック
        4. handle() 実行
        5. after_handle() フック
        6. 終了ログ出力
        7. (finally) コンテキストクリア

        Args:
            event: Lambdaイベント
            context: Lambdaコンテキスト

        Returns:
            ハンドラーの結果またはエラーレスポンス
        """
        start_time = time.time()
        batch_id = self.batch_id
        batch_name = self.batch_name
        module_name = self.__class__.__module__

        try:
            # EventBridgeのdetailからコンテキストを自動抽出
            self._setup_context(event)

            # 開始ログ
            self._log_start(batch_id, batch_name, module_name)

            # ライフサイクルフック: 前処理
            self.before_handle(event, context)

            # メイン処理実行
            result = self.handle(event, context)

            # ライフサイクルフック: 後処理
            result = self.after_handle(event, context, result)

            # 終了ログ
            self._log_end(start_time, batch_id, batch_name, module_name)

            return result

        except Exception as e:
            # 全ての例外を ExceptionHandler に委譲
            ctx = ExceptionContext(
                start_time=start_time,
                batch_id=batch_id,
                batch_name=batch_name,
                module_name=module_name,
                logger=self.logger,
            )
            return self.exception_handler.handle(e, ctx)

        finally:
            # コンテキストをクリア
            self.logger.clear_context()

    @abstractmethod
    def handle(self, event: dict, context: Any) -> dict:
        """
        メイン処理（サブクラスで実装必須）

        Args:
            event: Lambdaイベント
            context: Lambdaコンテキスト

        Returns:
            処理結果（success: Trueを含むdict）

        Raises:
            AppError: ビジネスエラー（ValidationError, NotFoundError等）
        """
        pass

    def before_handle(self, event: dict, context: Any) -> None:
        """
        前処理フック（オプション）

        handle()の前に実行される。バリデーションや前処理に使用。
        デフォルトは何もしない。

        Args:
            event: Lambdaイベント
            context: Lambdaコンテキスト
        """
        pass

    def after_handle(self, event: dict, context: Any, result: dict) -> dict:
        """
        後処理フック（オプション）

        handle()の後に実行される。結果の加工やクリーンアップに使用。
        デフォルトは結果をそのまま返す。

        Args:
            event: Lambdaイベント
            context: Lambdaコンテキスト
            result: handle()の戻り値

        Returns:
            最終的な結果（修正可能）
        """
        return result

    def get_detail(self, event: dict) -> dict:
        """
        EventBridgeイベントからdetailを取得するヘルパー

        Args:
            event: Lambdaイベント

        Returns:
            event.detail の内容（存在しない場合は空dict）
        """
        return event.get("detail", {})

    def parse_input(self, event: dict, model: type[T]) -> T:
        """
        EventBridgeイベントからパラメータを取得し、Pydanticモデルでバリデーション

        Args:
            event: Lambdaイベント
            model: Pydanticモデルクラス

        Returns:
            バリデーション済みの入力モデルインスタンス

        Raises:
            ValidationError: バリデーションエラー時

        Usage:
            from shared.input_models import CreateTodoInput

            def handle(self, event: dict, context) -> dict:
                input_data = self.parse_input(event, CreateTodoInput)
                # input_data.title, input_data.description などで型安全にアクセス
        """
        detail = self.get_detail(event)
        try:
            return model(**detail)
        except PydanticValidationError as e:
            # Pydanticのエラーをアプリのエラーに変換
            errors = e.errors()
            if errors:
                first_error = errors[0]
                field = ".".join(str(loc) for loc in first_error.get("loc", []))
                message = first_error.get("msg", "バリデーションエラー")
                raise ValidationError(
                    message=f"{field}: {message}" if field else message,
                    field=field or None,
                    details={"errors": errors},
                ) from e
            raise ValidationError(message="バリデーションエラー") from e

    # ========== 内部メソッド ==========

    def _setup_context(self, event: dict) -> None:
        """EventBridgeのdetailからコンテキストを自動抽出・設定"""
        detail = event.get("detail", {})
        company_code = detail.get("company_code")

        if company_code:
            try:
                schema = get_schema_for_company(company_code)
                self.logger.set_context(company_code=company_code, schema=schema)
            except ValueError:
                # 不明な会社コードでもcompany_codeだけは設定
                self.logger.set_context(company_code=company_code)

    def _log_start(self, batch_id: str, batch_name: str, module_name: str) -> None:
        """開始ログを出力"""
        self.logger.info(
            f"{batch_name} - Start",
            extra={
                "batch_id": batch_id,
                "batch_name": batch_name,
                "module_name": module_name,
            },
        )

    def _log_end(self, start_time: float, batch_id: str, batch_name: str, module_name: str) -> None:
        """成功時の終了ログを出力"""
        elapsed_ms = (time.time() - start_time) * 1000
        self.logger.info(
            f"{batch_name} - Completed",
            extra={
                "batch_id": batch_id,
                "batch_name": batch_name,
                "module_name": module_name,
                "elapsed_ms": round(elapsed_ms, 2),
                "success": True,
            },
        )

