"""カスタム例外クラス"""

from typing import Any


class BatchError(Exception):
    """バッチ処理エラーの基底クラス"""

    retryable: bool = False  # デフォルトはリトライ不可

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


# =============================================================================
# ビジネスロジック系エラー
# =============================================================================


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


class RecordNotFoundError(NotFoundError):
    """DBレコード未検出エラー"""

    def __init__(self, message: str, resource: str = None, resource_id: Any = None):
        super().__init__(message, resource, resource_id)
        self.error_code = "RECORD_NOT_FOUND"


# =============================================================================
# データベース系エラー
# =============================================================================


class DatabaseError(BatchError):
    """データベースエラーの基底クラス"""

    def __init__(self, message: str, error_code: str = "DATABASE_ERROR", details: dict = None):
        super().__init__(message, error_code, details)


# -----------------------------------------------------------------------------
# リトライ可能なDBエラー
# -----------------------------------------------------------------------------


class ConnectionError(DatabaseError):
    """DB接続エラー"""

    retryable = True

    def __init__(self, message: str = "データベース接続に失敗しました", details: dict = None):
        super().__init__(message, "DB_CONNECTION_ERROR", details)


class QueryTimeoutError(DatabaseError):
    """クエリタイムアウトエラー"""

    retryable = True

    def __init__(self, message: str = "クエリがタイムアウトしました", details: dict = None):
        super().__init__(message, "QUERY_TIMEOUT", details)


class TransactionConflictError(DatabaseError):
    """トランザクション競合エラー（SerializationFailure/Deadlock）"""

    retryable = True

    def __init__(self, message: str, error_code: str = "TRANSACTION_CONFLICT", details: dict = None):
        super().__init__(message, error_code, details)


# -----------------------------------------------------------------------------
# 制約違反エラー（リトライ不可）
# -----------------------------------------------------------------------------


class IntegrityConstraintError(DatabaseError):
    """整合性制約違反の基底クラス"""

    def __init__(self, message: str, error_code: str = "INTEGRITY_CONSTRAINT_ERROR", details: dict = None):
        super().__init__(message, error_code, details)


class DuplicateRecordError(IntegrityConstraintError):
    """一意制約違反エラー"""

    def __init__(self, message: str = "レコードが重複しています", details: dict = None):
        super().__init__(message, "DUPLICATE_RECORD", details)


class ForeignKeyError(IntegrityConstraintError):
    """外部キー制約違反エラー"""

    def __init__(self, message: str = "参照先のレコードが存在しません", details: dict = None):
        super().__init__(message, "FOREIGN_KEY_VIOLATION", details)


class CheckConstraintError(IntegrityConstraintError):
    """CHECK/NotNull制約違反エラー"""

    def __init__(self, message: str, error_code: str = "CHECK_CONSTRAINT_VIOLATION", details: dict = None):
        super().__init__(message, error_code, details)


# -----------------------------------------------------------------------------
# SQLエラー（リトライ不可）
# -----------------------------------------------------------------------------


class QueryError(DatabaseError):
    """SQL実行エラーの基底クラス"""

    def __init__(self, message: str, error_code: str = "QUERY_ERROR", details: dict = None):
        super().__init__(message, error_code, details)


class SqlSyntaxError(QueryError):
    """SQL構文エラー"""

    def __init__(self, message: str, details: dict = None):
        super().__init__(message, "SQL_SYNTAX_ERROR", details)


class InvalidObjectError(QueryError):
    """無効なオブジェクト参照エラー（テーブル/カラム不在）"""

    def __init__(self, message: str, error_code: str = "INVALID_OBJECT", details: dict = None):
        super().__init__(message, error_code, details)


# -----------------------------------------------------------------------------
# その他DBエラー（リトライ不可）
# -----------------------------------------------------------------------------


class DataAccessError(DatabaseError):
    """その他のデータアクセスエラー"""

    def __init__(self, message: str, details: dict = None):
        super().__init__(message, "DATA_ACCESS_ERROR", details)
