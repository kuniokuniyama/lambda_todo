"""入力パラメータ基底クラス

各ハンドラーのInputモデルはこのBaseInputを継承して定義する。

Note:
    - 現行シェルからは基本文字列で渡されるため、パラメータは基本str型
    - バリデーションは必須チェックのみ（詳細なバリデーションはビジネスロジック側で実施）

Usage:
    from shared.base_input import BaseInput
    from pydantic import Field

    class CreateTodoInput(BaseInput):
        title: str = Field(..., description="Todoのタイトル（必須）")
        description: str = Field(default="", description="Todoの説明")
"""

from pydantic import BaseModel, ConfigDict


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
