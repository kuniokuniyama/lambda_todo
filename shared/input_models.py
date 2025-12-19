"""入力パラメータモデル定義

EventBridgeからのリクエストパラメータを型安全に扱うためのPydanticモデル。
各ハンドラーのInputモデルはこのモジュールで定義する。

Note:
    - 現行シェルからは基本文字列で渡されるため、パラメータは基本str型
    - バリデーションは必須チェックのみ（詳細なバリデーションはビジネスロジック側で実施）

Usage:
    from shared.input_models import CreateTodoInput

    class CreateTodoHandler(BaseHandler):
        def handle(self, event: dict, context) -> dict:
            input_data = self.parse_input(event, CreateTodoInput)
            # input_data.title, input_data.description などで型安全にアクセス
"""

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

    title: str = Field(..., description="Todoのタイトル（必須）")
    description: str = Field(default="", description="Todoの説明")
    completed: str = Field(default="false", description="完了フラグ（文字列）")


class GetTodoInput(BaseInput):
    """Todo取得のリクエストパラメータ"""

    id: str = Field(..., description="TodoのID（必須）")


class CompleteTodoInput(BaseInput):
    """Todo完了のリクエストパラメータ"""

    id: str = Field(..., description="TodoのID（必須）")


class DeleteTodoInput(BaseInput):
    """Todo削除のリクエストパラメータ"""

    id: str = Field(..., description="TodoのID（必須）")


# =============================================================================
# バッチ系ハンドラーの入力モデル
# =============================================================================


class BatchProcessInput(BaseInput):
    """バッチ処理のリクエストパラメータ"""

    action: str = Field(..., description="実行するアクション（必須）")


class CompanyBatchInput(BaseInput):
    """会社別バッチ処理のリクエストパラメータ"""

    company_code: str = Field(..., description="会社コード（必須）")
    process_type: str = Field(..., description="処理タイプ（必須）")
    target_date: str | None = Field(default=None, description="対象日付（オプション）")
