"""Lambda関数用ベースハンドラー（Tracer/Metrics統合版）

BaseHandlerに AWS Lambda Powertools の Tracer と Metrics を統合したサンプル。
本番環境での可観測性（Observability）を向上させるための実装例。

機能:
- 処理開始/終了の自動ログ出力
- 処理時間の自動計測
- X-Ray トレーシング（Tracer）
- CloudWatch メトリクス（Metrics）
- EventBridgeのdetailからコンテキスト自動抽出
- エラーハンドリング（AppError系は適切なレスポンスに変換）
- ライフサイクルフック（before_handle, after_handle）

Usage:
    class ListTodosHandler(BaseHandlerWithObservability):
        @property
        def name(self) -> str:
            return "Todo一覧取得"

        def handle(self, event: dict, context) -> dict:
            return {"success": True, "todos": [...]}

    lambda_handler = ListTodosHandler()

環境変数:
    POWERTOOLS_SERVICE_NAME: サービス名（例: todo-api）
    POWERTOOLS_METRICS_NAMESPACE: メトリクス名前空間（例: TodoApp）
"""

import time
from abc import ABC, abstractmethod
from typing import Any

from aws_lambda_powertools.metrics import MetricUnit

from shared.company_schema import get_schema_for_company
from shared.exceptions import AppError
from shared.logger import logger, metrics, tracer


class BaseHandlerWithObservability(ABC):
    """
    Lambda関数のベースハンドラー（Tracer/Metrics統合版）

    Attributes:
        name (str): ハンドラーの表示名（サブクラスで実装必須）
        logger: ロガーインスタンス
        tracer: X-Ray Tracerインスタンス
        metrics: CloudWatch Metricsインスタンス
    """

    @property
    @abstractmethod
    def name(self) -> str:
        """ハンドラーの表示名（サブクラスで実装必須）"""
        pass

    def __init__(self):
        """コンストラクタ"""
        self.logger = logger
        self.tracer = tracer
        self.metrics = metrics

    def __call__(self, event: dict, context: Any) -> dict:
        """
        Lambda関数のエントリーポイント（Template Method）

        処理フロー:
        1. コンテキスト抽出・設定
        2. 開始ログ出力
        3. X-Ray サブセグメント開始
        4. before_handle() フック
        5. handle() 実行
        6. after_handle() フック
        7. メトリクス記録
        8. 終了ログ出力
        9. (finally) コンテキストクリア & メトリクスflush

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

            # X-Ray: ハンドラー名でサブセグメント作成
            with self.tracer.provider.in_subsegment(handler_name) as subsegment:
                # X-Ray: アノテーション追加（フィルタリング用）
                subsegment.put_annotation("handler", handler_name)
                subsegment.put_annotation("module", module_name)

                # ライフサイクルフック: 前処理
                self.before_handle(event, context)

                # メイン処理実行
                result = self.handle(event, context)

                # ライフサイクルフック: 後処理
                result = self.after_handle(event, context, result)

            # メトリクス: 成功カウント
            self._record_success_metrics(start_time, handler_name)

            # 終了ログ
            self._log_success(start_time, handler_name, module_name)

            return result

        except AppError as e:
            # アプリケーションエラー（想定内エラー）
            self._record_error_metrics(start_time, handler_name, "AppError")
            return self._handle_app_error(e, start_time, handler_name, module_name)

        except Exception as e:
            # 予期しないエラー
            self._record_error_metrics(start_time, handler_name, "UnexpectedError")
            return self._handle_unexpected_error(e, start_time, handler_name, module_name)

        finally:
            # メトリクスをCloudWatchに送信
            self.metrics.flush_metrics()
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

    # ========== トレーシング用ヘルパー ==========

    def trace_method(self, method_name: str):
        """
        メソッドをトレースするためのサブセグメントを作成

        Usage:
            with self.trace_method("validate_input"):
                validate(data)

        Args:
            method_name: サブセグメント名
        """
        return self.tracer.provider.in_subsegment(method_name)

    def add_trace_annotation(self, key: str, value: Any) -> None:
        """
        X-Ray アノテーションを追加（フィルタリング可能）

        Args:
            key: アノテーションキー
            value: アノテーション値（文字列、数値、ブール値）
        """
        self.tracer.put_annotation(key, value)

    def add_trace_metadata(self, key: str, value: Any) -> None:
        """
        X-Ray メタデータを追加（詳細情報、フィルタリング不可）

        Args:
            key: メタデータキー
            value: メタデータ値（任意の型）
        """
        self.tracer.put_metadata(key, value)

    # ========== メトリクス用ヘルパー ==========

    def add_metric(self, name: str, value: float, unit: MetricUnit = MetricUnit.Count) -> None:
        """
        カスタムメトリクスを追加

        Args:
            name: メトリクス名
            value: 値
            unit: 単位（デフォルト: Count）
        """
        self.metrics.add_metric(name=name, value=value, unit=unit)

    def add_dimension(self, name: str, value: str) -> None:
        """
        メトリクスにディメンションを追加

        Args:
            name: ディメンション名
            value: ディメンション値
        """
        self.metrics.add_dimension(name=name, value=value)

    # ========== 内部メソッド ==========

    def _setup_context(self, event: dict) -> None:
        """EventBridgeのdetailからコンテキストを自動抽出・設定"""
        detail = event.get("detail", {})
        company_code = detail.get("company_code")

        if company_code:
            try:
                schema = get_schema_for_company(company_code)
                self.logger.set_context(company_code=company_code, schema=schema)
                # X-Ray にもアノテーション追加
                self.tracer.put_annotation("company_code", company_code)
                self.tracer.put_annotation("schema", schema)
                # メトリクスにディメンション追加
                self.metrics.add_dimension(name="CompanyCode", value=company_code)
            except ValueError:
                self.logger.set_context(company_code=company_code)
                self.tracer.put_annotation("company_code", company_code)

    def _log_start(self, handler_name: str, module_name: str) -> None:
        """開始ログを出力"""
        self.logger.info(
            f"{handler_name} - Start",
            extra={"handler": handler_name, "handler_module": module_name},
        )

    def _log_success(self, start_time: float, handler_name: str, module_name: str) -> None:
        """成功時の終了ログを出力"""
        elapsed_ms = (time.time() - start_time) * 1000
        self.logger.info(
            f"{handler_name} - Completed",
            extra={
                "handler": handler_name,
                "handler_module": module_name,
                "elapsed_ms": round(elapsed_ms, 2),
                "success": True,
            },
        )

    def _record_success_metrics(self, start_time: float, handler_name: str) -> None:
        """成功時のメトリクスを記録"""
        elapsed_ms = (time.time() - start_time) * 1000

        self.metrics.add_dimension(name="Handler", value=handler_name)
        self.metrics.add_metric(name="SuccessCount", value=1, unit=MetricUnit.Count)
        self.metrics.add_metric(name="Duration", value=elapsed_ms, unit=MetricUnit.Milliseconds)

    def _record_error_metrics(self, start_time: float, handler_name: str, error_type: str) -> None:
        """エラー時のメトリクスを記録"""
        elapsed_ms = (time.time() - start_time) * 1000

        self.metrics.add_dimension(name="Handler", value=handler_name)
        self.metrics.add_dimension(name="ErrorType", value=error_type)
        self.metrics.add_metric(name="ErrorCount", value=1, unit=MetricUnit.Count)
        self.metrics.add_metric(name="Duration", value=elapsed_ms, unit=MetricUnit.Milliseconds)

    def _handle_app_error(
        self, e: AppError, start_time: float, handler_name: str, module_name: str
    ) -> dict:
        """AppErrorの処理"""
        elapsed_ms = (time.time() - start_time) * 1000
        self.logger.warning(
            f"{handler_name} - AppError",
            extra={
                "handler": handler_name,
                "handler_module": module_name,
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
                "handler_module": module_name,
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
