"""カスタム例外クラス"""


class DatabaseError(Exception):
    """データベースエラーの基底クラス"""
    pass


class ConnectionError(DatabaseError):
    """接続エラー"""
    pass


class RecordNotFoundError(DatabaseError):
    """レコード未検出エラー"""
    pass


class DuplicateRecordError(DatabaseError):
    """重複レコードエラー"""
    pass
