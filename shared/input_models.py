"""入力パラメータモデル定義

EventBridgeからのリクエストパラメータを型安全に扱うためのPydanticモデル。
各ハンドラーのInputモデルはこのモジュールで定義する。

Usage:
    from shared.input_models import CreateTodoInput

    class CreateTodoHandler(BaseHandler):
        def handle(self, event: dict, context) -> dict:
            input_data = CreateTodoInput(**self.get_detail(event))
            # input_data.title, input_data.description などで型安全にアクセス
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class BaseInput(BaseModel):
    """入力パラメータの基底クラス

    共通設定:
    - extra="forbid": 未定義フィールドを禁止（タイポ検出）
    - frozen=True: イミュータブル（意図しない変更を防止）
    """

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
    )


# =============================================================================
# Todo系ハンドラーの入力モデル
# =============================================================================


class CreateTodoInput(BaseInput):
    """Todo新規作成のリクエストパラメータ"""

    title: str = Field(..., min_length=1, max_length=100, description="Todoのタイトル（必須）")
    description: str = Field(default="", max_length=500, description="Todoの説明")
    completed: bool = Field(default=False, description="完了フラグ")


class GetTodoInput(BaseInput):
    """Todo取得のリクエストパラメータ"""

    id: int = Field(..., gt=0, description="TodoのID（必須）")


class CompleteTodoInput(BaseInput):
    """Todo完了のリクエストパラメータ"""

    id: int = Field(..., gt=0, description="TodoのID（必須）")


class DeleteTodoInput(BaseInput):
    """Todo削除のリクエストパラメータ"""

    id: int = Field(..., gt=0, description="TodoのID（必須）")


# =============================================================================
# バッチ系ハンドラーの入力モデル
# =============================================================================


class BatchProcessInput(BaseInput):
    """バッチ処理のリクエストパラメータ"""

    action: Literal[
        "delete_completed",
        "reset_all",
        "get_count",
        "get_completion_rate",
        "get_stats",
    ] = Field(..., description="実行するアクション")


class CompanyBatchInput(BaseInput):
    """会社別バッチ処理のリクエストパラメータ"""

    company_code: str = Field(..., min_length=1, description="会社コード（必須）")
    process_type: Literal[
        "daily_summary",
        "monthly_close",
        "data_sync",
    ] = Field(..., description="処理タイプ")
    target_date: str | None = Field(default=None, description="対象日付（オプション）")
