"""Lambda関数用ベースハンドラー（クラスベース版）

デコレータ版 @handler_wrapper と同等の機能をクラスベースで提供。
Javaライクな継承パターンを好むチーム向け。

機能:
- 処理開始/終了の自動ログ出力
- 処理時間の自動計測
- EventBridgeのdetailからコンテキスト自動抽出
- エラーハンドリング（BatchError系は適切なレスポンスに変換）
- ライフサイクルフック（before_handle, after_handle）

Usage:
    class ListTodosHandler(BaseHandler):
        @property
        def batch_id(self) -> str:
            return "BATCH-TODO-001"

        @property
        def batch_name(self) -> str:
            return "Todo一覧取得"

        def handle(self, event: dict, context: LambdaContext) -> dict:
            return {"success": True, "todos": [...]}

    lambda_handler = ListTodosHandler()
"""

import time
from abc import ABC, abstractmethod

from aws_lambda_powertools.utilities.typing import LambdaContext

from shared.exception_handler import default_exception_handler
from shared.log_utils import LogContext, logger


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
        self.exception_handler = default_exception_handler

    def __call__(self, event: dict, context: LambdaContext) -> dict:
        """
        Lambda関数のエントリーポイント（Template Method）

        処理フロー:
        1. コンテキスト設定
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

        try:
            # コンテキスト設定（全ログに共通フィールドが自動付与される）
            detail = event.get("detail", {})
            log_ctx = LogContext(
                batch_id=self.batch_id,
                batch_name=self.batch_name,
                module_name=self.__class__.__module__,
                company_code=detail.get("company_code", ""),
            )
            self.logger.set_context(log_ctx)

            # 開始ログ
            self.logger.log_start(start_time)

            # ライフサイクルフック: 前処理
            self.before_handle(event, context)

            # メイン処理実行
            result = self.handle(event, context)

            # ライフサイクルフック: 後処理
            result = self.after_handle(event, context, result)

            # 終了ログ
            self.logger.log_end(start_time)

            return result

        except Exception as e:
            # 全ての例外を ExceptionHandler に委譲
            return self.exception_handler.handle(e, start_time)

        finally:
            # コンテキストをクリア
            self.logger.clear_context()

    @abstractmethod
    def handle(self, event: dict, context: LambdaContext) -> dict:
        """
        メイン処理（サブクラスで実装必須）

        Args:
            event: Lambdaイベント
            context: Lambdaコンテキスト

        Returns:
            処理結果（success: Trueを含むdict）

        Raises:
            BatchError: ビジネスエラー（ValidationError, NotFoundError等）
        """
        pass

    def before_handle(self, event: dict, context: LambdaContext) -> None:
        """
        前処理フック（オプション）

        handle()の前に実行される。バリデーションや前処理に使用。
        デフォルトは何もしない。サブクラスでオーバーライド可能。

        Args:
            event: Lambdaイベント
            context: Lambdaコンテキスト
        """
        pass

    def after_handle(self, event: dict, context: LambdaContext, result: dict) -> dict:
        """
        後処理フック（オプション）

        handle()の後に実行される。結果の加工やクリーンアップに使用。
        デフォルトは結果をそのまま返す。サブクラスでオーバーライド可能。

        Args:
            event: Lambdaイベント
            context: Lambdaコンテキスト
            result: handle()の戻り値

        Returns:
            最終的な結果（修正可能）
        """
        return result

    # =========================================================================
    # TODO: バッチ実行管理テーブルへの記録処理（プライベートメソッド）
    # =========================================================================
    # def _record_batch_start(self, event: dict, start_time: float) -> None:
    #     """バッチ開始時間をDBに記録（多重起動防止チェック含む）"""
    #     pass
    #
    # def _record_batch_end(self, event: dict, start_time: float) -> None:
    #     """バッチ終了時間をDBに記録"""
    #     pass

