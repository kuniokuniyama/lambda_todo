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

    # EventBridge イベントからパース
    input_data = CreateTodoInput.from_event(event)
"""

from typing import Self

from pydantic import BaseModel, ConfigDict
from pydantic import ValidationError as PydanticValidationError

from shared.exceptions import ValidationError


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

    @classmethod
    def from_event(cls, event: dict) -> Self:
        """
        EventBridge イベントからインスタンスを生成

        Args:
            event: Lambda イベント（EventBridge形式）

        Returns:
            バリデーション済みの入力モデルインスタンス

        Raises:
            ValidationError: バリデーションエラー時

        Usage:
            input_data = CreateTodoInput.from_event(event)
        """
        detail = event.get("detail", {})
        try:
            return cls(**detail)
        except PydanticValidationError as e:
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
