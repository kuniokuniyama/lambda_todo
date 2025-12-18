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
        def name(self) -> str:
            return "Todo一覧取得"

        def handle(self, event: dict, context) -> dict:
            return {"success": True, "todos": [...]}

    lambda_handler = ListTodosHandler()
"""

import time
from abc import ABC, abstractmethod
from typing import Any

from shared.company_schema import get_schema_for_company
from shared.exceptions import AppError
from shared.logger import logger


class BaseHandler(ABC):
    """
    Lambda関数のベースハンドラー（Template Methodパターン）

    Attributes:
        name (str): ハンドラーの表示名（サブクラスで実装必須）
        logger: ロガーインスタンス
    """

    @property
    @abstractmethod
    def name(self) -> str:
        """ハンドラーの表示名（サブクラスで実装必須）"""
        pass

    def __init__(self):
        """コンストラクタ"""
        self.logger = logger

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
        handler_name = self.name
        module_name = self.__class__.__module__

        try:
            # EventBridgeのdetailからコンテキストを自動抽出
            self._setup_context(event)

            # 開始ログ
            self._log_start(handler_name, module_name)

            # ライフサイクルフック: 前処理
            self.before_handle(event, context)

            # メイン処理実行
            result = self.handle(event, context)

            # ライフサイクルフック: 後処理
            result = self.after_handle(event, context, result)

            # 終了ログ
            self._log_success(start_time, handler_name, module_name)

            return result

        except AppError as e:
            # アプリケーションエラー（想定内エラー）
            return self._handle_app_error(e, start_time, handler_name, module_name)

        except Exception as e:
            # 予期しないエラー
            return self._handle_unexpected_error(e, start_time, handler_name, module_name)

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

    def _log_start(self, handler_name: str, module_name: str) -> None:
        """開始ログを出力"""
        self.logger.info(
            f"{handler_name} - Start",
            extra={"handler": handler_name, "module": module_name},
        )

    def _log_success(self, start_time: float, handler_name: str, module_name: str) -> None:
        """成功時の終了ログを出力"""
        elapsed_ms = (time.time() - start_time) * 1000
        self.logger.info(
            f"{handler_name} - Completed",
            extra={
                "handler": handler_name,
                "module": module_name,
                "elapsed_ms": round(elapsed_ms, 2),
                "success": True,
            },
        )

    def _handle_app_error(
        self, e: AppError, start_time: float, handler_name: str, module_name: str
    ) -> dict:
        """AppErrorの処理"""
        elapsed_ms = (time.time() - start_time) * 1000
        self.logger.warning(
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

    def _handle_unexpected_error(
        self, e: Exception, start_time: float, handler_name: str, module_name: str
    ) -> dict:
        """予期しないエラーの処理"""
        elapsed_ms = (time.time() - start_time) * 1000
        self.logger.exception(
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
