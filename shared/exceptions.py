"""カスタム例外クラス"""

from typing import Any


class BatchError(Exception):
    """バッチ処理エラーの基底クラス"""

    def __init__(self, message: str, error_code: str = "BATCH_ERROR", details: dict = None):
        super().__init__(message)
        self.message = message
        self.error_code = error_code
        self.details = details or {}

    def to_dict(self) -> dict:
        """エラーレスポンス用のdict変換"""
        return {
            "error_code": self.error_code,
            "message": self.message,
            "details": self.details,
        }


class ValidationError(BatchError):
    """入力バリデーションエラー"""

    def __init__(self, message: str, field: str = None, details: dict = None):
        super().__init__(message, "VALIDATION_ERROR", details)
        self.field = field
        if field:
            self.details["field"] = field


class NotFoundError(BatchError):
    """リソース未検出エラー"""

    def __init__(self, message: str, resource: str = None, resource_id: Any = None):
        details = {}
        if resource:
            details["resource"] = resource
        if resource_id is not None:
            details["resource_id"] = resource_id
        super().__init__(message, "NOT_FOUND", details)


class BusinessError(BatchError):
    """業務ロジックエラー"""

    def __init__(self, message: str, error_code: str = "BUSINESS_ERROR", details: dict = None):
        super().__init__(message, error_code, details)


# DB関連エラー（既存）
class DatabaseError(BatchError):
    """データベースエラーの基底クラス"""

    def __init__(self, message: str, details: dict = None):
        super().__init__(message, "DATABASE_ERROR", details)


class ConnectionError(DatabaseError):
    """接続エラー"""

    def __init__(self, message: str = "データベース接続に失敗しました"):
        super().__init__(message)
        self.error_code = "DB_CONNECTION_ERROR"


class RecordNotFoundError(NotFoundError):
    """レコード未検出エラー"""

    def __init__(self, message: str, resource: str = None, resource_id: Any = None):
        super().__init__(message, resource, resource_id)
        self.error_code = "RECORD_NOT_FOUND"


class DuplicateRecordError(DatabaseError):
    """重複レコードエラー"""

    def __init__(self, message: str = "レコードが重複しています"):
        super().__init__(message)
        self.error_code = "DUPLICATE_RECORD"
