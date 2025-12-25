# DB例外ハンドリング設計書

## 1. 概要

### 1.1 背景
- DB例外、S3例外、SFTP例外、ファイル例外を順次実装予定
- 本設計書ではDB例外から対応する
- 自動復旧可能なエラーはEventBridgeでリトライする（最大5回）

### 1.2 技術スタック
- DBアクセス: psycopg（PostgreSQL）
- 実行環境: AWS Lambda + EventBridge

### 1.3 設計方針
- `BatchError`クラスに`retryable`属性を追加し、すべての例外で統一的にリトライ可否を判定
- リトライ可能なエラー → 例外をスロー → Lambda失敗 → EventBridgeがリトライ
- リトライ不可能なエラー → 正常終了 → Lambda成功 → リトライされない
- psycopgのエラーは`db_connection.py`でカスタム例外に変換（Spring Bootの@ControllerAdvice相当の処理は`exception_handler.py`で実施）

---

## 2. アーキテクチャ

### 2.1 例外処理フロー

```
┌─────────────────────────────────────────────────────────────────────────┐
│ Lambda Handler (functions_v2/*.py)                                      │
│                                                                         │
│   with transaction() as cur:                                            │
│       execute_sql_file(cur, "insert.sql", params)                       │
│           │                                                             │
│           ▼ psycopg例外発生                                              │
└───────────┼─────────────────────────────────────────────────────────────┘
            │
            ▼
┌─────────────────────────────────────────────────────────────────────────┐
│ db_connection.py                                                        │
│                                                                         │
│   @contextmanager                                                       │
│   def transaction():                                                    │
│       try:                                                              │
│           yield cur                                                     │
│       except pg_errors.UniqueViolation:    ──→ DuplicateRecordError     │
│       except pg_errors.ForeignKeyViolation: ─→ ForeignKeyError          │
│       except pg_errors.DeadlockDetected:   ──→ DeadlockError            │
│       except psycopg.Error:                ──→ DataAccessError          │
│                                                                         │
│   【責務】psycopg例外 → カスタム例外への変換                               │
└───────────┼─────────────────────────────────────────────────────────────┘
            │ カスタム例外
            ▼
┌─────────────────────────────────────────────────────────────────────────┐
│ BaseHandler.__call__()                                                  │
│                                                                         │
│   try:                                                                  │
│       result = self.handle(event, context)                              │
│   except Exception as e:                                                │
│       return self.exception_handler.handle(e, start_time)               │
│                      │                                                  │
└──────────────────────┼──────────────────────────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────────────────────────┐
│ exception_handler.py                                                    │
│                                                                         │
│   def handle(exception, start_time):                                    │
│       # 1. ログ出力                                                      │
│       # 2. retryable判定                                                 │
│       if exception.retryable:                                           │
│           raise  # Lambda失敗 → EventBridgeリトライ                       │
│       else:                                                             │
│           return {"success": False, ...}  # Lambda成功 → リトライなし     │
│                                                                         │
│   【責務】ログ出力、リトライ判定、レスポンス生成                             │
└─────────────────────────────────────────────────────────────────────────┘
```

### 2.2 各レイヤーの責務

| レイヤー | 責務 |
|---------|------|
| `db_connection.py` | psycopg例外をカスタム例外に変換 |
| `exception_handler.py` | ログ出力、retryable判定、レスポンス生成/再スロー |
| `BaseHandler` | 例外を`exception_handler`に委譲 |

---

## 3. 例外クラス設計

### 3.1 例外階層

```
BatchError (基底クラス、retryable=False)
│
├── ValidationError              # 入力バリデーションエラー
├── NotFoundError                # リソース未検出
│   └── RecordNotFoundError      # DBレコード未検出
├── BusinessError                # 業務ロジックエラー
│
└── DatabaseError                # DB関連エラー基底
    │
    ├── [リトライ可能: retryable=True]
    │   ├── ConnectionError          # 接続失敗
    │   ├── QueryTimeoutError        # クエリタイムアウト
    │   └── TransactionConflictError # 競合・デッドロック
    │
    └── [リトライ不可: retryable=False]
        ├── IntegrityConstraintError # 制約違反（基底）
        │   ├── DuplicateRecordError # 一意制約違反
        │   ├── ForeignKeyError      # 外部キー違反
        │   └── CheckConstraintError # CHECK/NotNull違反
        │
        ├── QueryError               # SQL実行エラー（基底）
        │   ├── SqlSyntaxError       # SQL構文エラー
        │   └── InvalidObjectError   # テーブル/カラム不在
        │
        └── DataAccessError          # その他DBエラー
```

### 3.2 BatchError基底クラス

```python
class BatchError(Exception):
    """バッチ処理エラーの基底クラス"""

    retryable: bool = False  # デフォルトはリトライ不可

    def __init__(
        self,
        message: str,
        error_code: str = "BATCH_ERROR",
        details: dict = None
    ):
        super().__init__(message)
        self.message = message
        self.error_code = error_code
        self.details = details or {}

    def to_dict(self) -> dict:
        return {
            "error_code": self.error_code,
            "message": self.message,
            "details": self.details,
        }
```

### 3.3 psycopg例外マッピング

| psycopg例外 | カスタム例外 | error_code | retryable |
|------------|-------------|------------|-----------|
| `OperationalError`（接続系） | `ConnectionError` | `DB_CONNECTION_ERROR` | ✅ True |
| `OperationalError`（タイムアウト） | `QueryTimeoutError` | `QUERY_TIMEOUT` | ✅ True |
| `SerializationFailure` | `TransactionConflictError` | `TRANSACTION_CONFLICT` | ✅ True |
| `DeadlockDetected` | `TransactionConflictError` | `DEADLOCK_DETECTED` | ✅ True |
| `UniqueViolation` | `DuplicateRecordError` | `DUPLICATE_RECORD` | ❌ False |
| `ForeignKeyViolation` | `ForeignKeyError` | `FOREIGN_KEY_VIOLATION` | ❌ False |
| `CheckViolation` | `CheckConstraintError` | `CHECK_CONSTRAINT_VIOLATION` | ❌ False |
| `NotNullViolation` | `CheckConstraintError` | `NOT_NULL_VIOLATION` | ❌ False |
| `SyntaxError` | `SqlSyntaxError` | `SQL_SYNTAX_ERROR` | ❌ False |
| `UndefinedTable` | `InvalidObjectError` | `UNDEFINED_TABLE` | ❌ False |
| `UndefinedColumn` | `InvalidObjectError` | `UNDEFINED_COLUMN` | ❌ False |
| その他 `psycopg.Error` | `DataAccessError` | `DATA_ACCESS_ERROR` | ❌ False |

---

## 4. リトライ可否の判断基準

### 4.1 リトライ可能（retryable=True）

| エラー種別 | 理由 |
|-----------|------|
| 接続エラー | ネットワーク一時障害、DB再起動など。時間をおけば回復する可能性が高い |
| タイムアウト | 一時的な高負荷。リトライで成功する可能性がある |
| トランザクション競合 | 同時実行の衝突。リトライすれば最新データで再計算され成功する |
| デッドロック | ロック競合。リトライでロック順序が変わり成功する |

### 4.2 リトライ不可（retryable=False）

| エラー種別 | 理由 |
|-----------|------|
| 一意制約違反 | 同じデータを再投入しても必ず失敗する |
| 外部キー違反 | 参照先が存在しない限り必ず失敗する |
| CHECK制約違反 | 入力データが不正。データを修正しない限り失敗する |
| SQL構文エラー | プログラムのバグ。リトライしても同じエラーが発生する |
| テーブル/カラム不在 | スキーマの問題。リトライしても解決しない |

---

## 5. 詳細設計

### 5.1 exceptions.py（変更）

```python
"""カスタム例外クラス"""

from typing import Any


class BatchError(Exception):
    """バッチ処理エラーの基底クラス"""

    retryable: bool = False  # クラス属性としてデフォルト値を定義

    def __init__(
        self,
        message: str,
        error_code: str = "BATCH_ERROR",
        details: dict = None
    ):
        super().__init__(message)
        self.message = message
        self.error_code = error_code
        self.details = details or {}

    def to_dict(self) -> dict:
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


class RecordNotFoundError(NotFoundError):
    """DBレコード未検出エラー"""

    def __init__(self, message: str, resource: str = None, resource_id: Any = None):
        super().__init__(message, resource, resource_id)
        self.error_code = "RECORD_NOT_FOUND"
```

### 5.2 db_connection.py（変更）

```python
"""PostgreSQL 接続管理モジュール"""

from contextlib import contextmanager
import os

import psycopg
from psycopg import errors as pg_errors
from psycopg.rows import dict_row

from shared.exceptions import (
    CheckConstraintError,
    ConnectionError,
    DataAccessError,
    DuplicateRecordError,
    ForeignKeyError,
    InvalidObjectError,
    QueryTimeoutError,
    SqlSyntaxError,
    TransactionConflictError,
)
from .secret_manager import get_connection_params

DEFAULT_COMPANY = "default"


def _convert_psycopg_error(e: psycopg.Error, company_code: str) -> Exception:
    """psycopg例外をカスタム例外に変換"""

    error_message = str(e)
    details = {"company_code": company_code, "original_error": error_message}

    # トランザクション競合（リトライ可能）
    if isinstance(e, pg_errors.SerializationFailure):
        return TransactionConflictError(
            f"トランザクション競合が発生しました: {error_message}",
            "SERIALIZATION_FAILURE",
            details
        )
    if isinstance(e, pg_errors.DeadlockDetected):
        return TransactionConflictError(
            f"デッドロックが検出されました: {error_message}",
            "DEADLOCK_DETECTED",
            details
        )

    # 制約違反
    if isinstance(e, pg_errors.UniqueViolation):
        return DuplicateRecordError(f"レコードが重複しています: {error_message}", details)
    if isinstance(e, pg_errors.ForeignKeyViolation):
        return ForeignKeyError(f"参照先のレコードが存在しません: {error_message}", details)
    if isinstance(e, pg_errors.CheckViolation):
        return CheckConstraintError(f"CHECK制約違反: {error_message}", "CHECK_VIOLATION", details)
    if isinstance(e, pg_errors.NotNullViolation):
        return CheckConstraintError(f"NOT NULL制約違反: {error_message}", "NOT_NULL_VIOLATION", details)

    # SQL構文・オブジェクトエラー
    if isinstance(e, pg_errors.SyntaxError):
        return SqlSyntaxError(f"SQL構文エラー: {error_message}", details)
    if isinstance(e, pg_errors.UndefinedTable):
        return InvalidObjectError(f"テーブルが存在しません: {error_message}", "UNDEFINED_TABLE", details)
    if isinstance(e, pg_errors.UndefinedColumn):
        return InvalidObjectError(f"カラムが存在しません: {error_message}", "UNDEFINED_COLUMN", details)

    # 接続・タイムアウト
    if isinstance(e, psycopg.OperationalError):
        if "timeout" in error_message.lower():
            return QueryTimeoutError(f"クエリタイムアウト: {error_message}", details)
        return ConnectionError(f"DB接続エラー: {error_message}", details)

    # その他
    return DataAccessError(f"データベースエラー: {error_message}", details)


@contextmanager
def transaction(company_code: str = None):
    """トランザクション管理用コンテキストマネージャー"""
    conn = None
    code = company_code or os.environ.get("DB_DEFAULT_COMPANY", DEFAULT_COMPANY)

    try:
        conn = get_connection(code)
        cur = conn.cursor(row_factory=dict_row)
        yield cur
        conn.commit()
    except psycopg.Error as e:
        if conn:
            conn.rollback()
        raise _convert_psycopg_error(e, code)
    except Exception:
        if conn:
            conn.rollback()
        raise
    finally:
        if conn:
            conn.close()
```

### 5.3 exception_handler.py（変更箇所）

```python
def handle_database_error(
    error: DatabaseError, start_time: float, log_context: LogContext
) -> dict:
    """DatabaseError系の処理"""

    log_level = "error" if error.retryable else "warning"
    getattr(default_logger, log_level)(
        f"{_get_log_prefix(log_context)} - {type(error).__name__}",
        extra=_build_error_extra(
            start_time,
            log_context,
            error_code=error.error_code,
            error_message=error.message,
            retryable=error.retryable,
        ),
    )

    # リトライ可能な場合は例外を再スロー（Lambda失敗→EventBridgeリトライ）
    if error.retryable:
        raise error

    # リトライ不可の場合は正常レスポンス（Lambda成功→リトライなし）
    return {"success": False, "error": error.to_dict()}
```

---

## 6. 実装計画

### Phase 1: 例外クラスの実装
1. `exceptions.py`の`BatchError`に`retryable`クラス属性を追加
2. DB関連の新規例外クラスを追加

### Phase 2: db_connection.pyの修正
1. `_convert_psycopg_error()`関数を追加
2. 各コンテキストマネージャーの例外処理を統一

### Phase 3: exception_handler.pyの修正
1. 新規例外クラスに対応するハンドラー関数を追加
2. `retryable`判定による再スロー処理を実装
3. `create_exception_handler()`のハンドラー登録順序を更新

### Phase 4: テスト
1. 各例外クラスの単体テスト
2. psycopg例外→カスタム例外変換のテスト
3. リトライ可能エラーの再スロー動作テスト

---

## 7. 今後の拡張予定

- S3例外ハンドリング
- SFTP例外ハンドリング
- ファイル例外ハンドリング

これらも同様に`AppError`を継承し、`retryable`属性で統一的にリトライ可否を判定する。
