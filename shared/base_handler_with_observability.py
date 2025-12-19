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
        def batch_id(self) -> str:
            return "BATCH-TODO-001"

        @property
        def batch_name(self) -> str:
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
from typing import Any, TypeVar

from aws_lambda_powertools.metrics import MetricUnit
from pydantic import BaseModel
from pydantic import ValidationError as PydanticValidationError

from shared.company_schema import get_schema_for_company
from shared.exception_handler import ExceptionContext, global_exception_handler
from shared.exceptions import AppError, ValidationError
from shared.log_utils import logger, metrics, tracer

# 入力モデルの型変数
T = TypeVar("T", bound=BaseModel)


class BaseHandlerWithObservability(ABC):
    """
    Lambda関数のベースハンドラー（Tracer/Metrics統合版）

    Attributes:
        batch_id (str): バッチID（一意識別子、サブクラスで実装必須）
        batch_name (str): バッチ処理名（ログ表示用、サブクラスで実装必須）
        logger: ロガーインスタンス
        tracer: X-Ray Tracerインスタンス
        metrics: CloudWatch Metricsインスタンス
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
        self.tracer = tracer
        self.metrics = metrics
        self.exception_handler = global_exception_handler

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
        batch_id = self.batch_id
        batch_name = self.batch_name
        module_name = self.__class__.__module__

        try:
            # EventBridgeのdetailからコンテキストを自動抽出
            self._setup_context(event)

            # 開始ログ
            self._log_start(batch_id, batch_name, module_name)

            # X-Ray: バッチ名でサブセグメント作成
            with self.tracer.provider.in_subsegment(batch_name) as subsegment:
                # X-Ray: アノテーション追加（フィルタリング用）
                subsegment.put_annotation("batch_id", batch_id)
                subsegment.put_annotation("batch_name", batch_name)
                subsegment.put_annotation("module", module_name)

                # ライフサイクルフック: 前処理
                self.before_handle(event, context)

                # メイン処理実行
                result = self.handle(event, context)

                # ライフサイクルフック: 後処理
                result = self.after_handle(event, context, result)

            # メトリクス: 成功カウント
            self._record_success_metrics(start_time, batch_id, batch_name)

            # 終了ログ
            self._log_end(start_time, batch_id, batch_name, module_name)

            return result

        except Exception as e:
            # エラーメトリクスを記録
            error_type = "AppError" if isinstance(e, AppError) else "UnexpectedError"
            self._record_error_metrics(start_time, batch_id, batch_name, error_type)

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

    def _log_start(self, batch_id: str, batch_name: str, module_name: str) -> None:
        """開始ログを出力"""
        self.logger.info(
            f"{batch_name} - Start",
            extra={
                "batch_id": batch_id,
                "batch_name": batch_name,
                "module": module_name,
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
                "module": module_name,
                "elapsed_ms": round(elapsed_ms, 2),
                "success": True,
            },
        )

    def _record_success_metrics(self, start_time: float, batch_id: str, batch_name: str) -> None:
        """成功時のメトリクスを記録"""
        elapsed_ms = (time.time() - start_time) * 1000

        self.metrics.add_dimension(name="BatchId", value=batch_id)
        self.metrics.add_dimension(name="BatchName", value=batch_name)
        self.metrics.add_metric(name="SuccessCount", value=1, unit=MetricUnit.Count)
        self.metrics.add_metric(name="Duration", value=elapsed_ms, unit=MetricUnit.Milliseconds)

    def _record_error_metrics(self, start_time: float, batch_id: str, batch_name: str, error_type: str) -> None:
        """エラー時のメトリクスを記録"""
        elapsed_ms = (time.time() - start_time) * 1000

        self.metrics.add_dimension(name="BatchId", value=batch_id)
        self.metrics.add_dimension(name="BatchName", value=batch_name)
        self.metrics.add_dimension(name="ErrorType", value=error_type)
        self.metrics.add_metric(name="ErrorCount", value=1, unit=MetricUnit.Count)
        self.metrics.add_metric(name="Duration", value=elapsed_ms, unit=MetricUnit.Milliseconds)

