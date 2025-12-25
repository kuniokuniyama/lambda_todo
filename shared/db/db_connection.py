"""PostgreSQL 接続管理モジュール（会社コード対応版）"""

import os
from contextlib import contextmanager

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

# デフォルト会社コード
DEFAULT_COMPANY = "default"


def _convert_psycopg_error(e: psycopg.Error, company_code: str) -> Exception:
    """
    psycopg例外をカスタム例外に変換

    Args:
        e: psycopg例外
        company_code: 会社コード（エラー詳細用）

    Returns:
        対応するカスタム例外
    """
    error_message = str(e)
    details = {"company_code": company_code, "original_error": error_message}

    # トランザクション競合（リトライ可能）
    if isinstance(e, pg_errors.SerializationFailure):
        return TransactionConflictError(
            f"トランザクション競合が発生しました: {error_message}",
            "SERIALIZATION_FAILURE",
            details,
        )
    if isinstance(e, pg_errors.DeadlockDetected):
        return TransactionConflictError(
            f"デッドロックが検出されました: {error_message}",
            "DEADLOCK_DETECTED",
            details,
        )

    # 制約違反
    if isinstance(e, pg_errors.UniqueViolation):
        return DuplicateRecordError(f"レコードが重複しています: {error_message}", details)
    if isinstance(e, pg_errors.ForeignKeyViolation):
        return ForeignKeyError(f"参照先のレコードが存在しません: {error_message}", details)
    if isinstance(e, pg_errors.CheckViolation):
        return CheckConstraintError(
            f"CHECK制約違反: {error_message}",
            "CHECK_VIOLATION",
            details,
        )
    if isinstance(e, pg_errors.NotNullViolation):
        return CheckConstraintError(
            f"NOT NULL制約違反: {error_message}",
            "NOT_NULL_VIOLATION",
            details,
        )

    # SQL構文・オブジェクトエラー
    if isinstance(e, pg_errors.SyntaxError):
        return SqlSyntaxError(f"SQL構文エラー: {error_message}", details)
    if isinstance(e, pg_errors.UndefinedTable):
        return InvalidObjectError(
            f"テーブルが存在しません: {error_message}",
            "UNDEFINED_TABLE",
            details,
        )
    if isinstance(e, pg_errors.UndefinedColumn):
        return InvalidObjectError(
            f"カラムが存在しません: {error_message}",
            "UNDEFINED_COLUMN",
            details,
        )

    # 接続・タイムアウト
    if isinstance(e, psycopg.OperationalError):
        if "timeout" in error_message.lower():
            return QueryTimeoutError(f"クエリタイムアウト: {error_message}", details)
        return ConnectionError(f"DB接続エラー: {error_message}", details)

    # その他
    return DataAccessError(f"データベースエラー: {error_message}", details)


def get_connection(company_code: str = None):
    """
    DB接続を取得

    Args:
        company_code: 会社コード（省略時はデフォルト）
    """
    if company_code is None:
        company_code = os.environ.get("DB_DEFAULT_COMPANY", DEFAULT_COMPANY)

    config = get_connection_params(company_code)
    try:
        return psycopg.connect(**config)
    except psycopg.Error as e:
        raise _convert_psycopg_error(e, company_code)


@contextmanager
def get_cursor(company_code: str = None, dict_cursor: bool = True):
    """
    カーソルをコンテキストマネージャーで取得（読み取り用）

    Args:
        company_code: 会社コード（省略時はデフォルト）
        dict_cursor: True の場合 dict_row を使用

    Usage:
        with get_cursor("A001") as cur:
            cur.execute("SELECT * FROM orders")
            rows = cur.fetchall()
    """
    conn = None
    code = company_code or os.environ.get("DB_DEFAULT_COMPANY", DEFAULT_COMPANY)

    try:
        conn = get_connection(code)
        row_factory = dict_row if dict_cursor else None
        cur = conn.cursor(row_factory=row_factory)
        yield cur
    except psycopg.Error as e:
        raise _convert_psycopg_error(e, code)
    finally:
        if conn:
            conn.close()


@contextmanager
def transaction(company_code: str = None):
    """
    トランザクション管理用コンテキストマネージャー

    Args:
        company_code: 会社コード（省略時はデフォルト）

    Usage:
        with transaction("A001") as cur:
            cur.execute("INSERT INTO orders ...")
            cur.execute("UPDATE inventory ...")
            # 正常終了で自動commit、例外発生で自動rollback
    """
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


@contextmanager
def multi_transaction(company_codes: list[str]):
    """
    複数会社にまたがるトランザクション管理

    Args:
        company_codes: 会社コードのリスト

    Usage:
        with multi_transaction(["A001", "B001"]) as connections:
            a001_cur = connections["A001"]["cursor"]
            b001_cur = connections["B001"]["cursor"]

            a001_cur.execute("INSERT INTO orders ...")
            b001_cur.execute("UPDATE inventory ...")
            # 全て成功で全commit、いずれか失敗で全rollback

    Note:
        分散トランザクションではないため、完全な原子性は保証されない。
        厳密な一貫性が必要な場合は別のアプローチを検討。
    """
    connections = {}

    try:
        # 全会社に接続
        for code in company_codes:
            conn = get_connection(code)
            cur = conn.cursor(row_factory=dict_row)
            connections[code] = {"connection": conn, "cursor": cur}

        yield connections

        # 全接続をcommit
        for code, ctx in connections.items():
            ctx["connection"].commit()

    except psycopg.Error as e:
        # psycopg例外はカスタム例外に変換
        for code, ctx in connections.items():
            try:
                ctx["connection"].rollback()
            except Exception:
                pass
        # 最後のcompany_codeを使用（どの会社で発生したか特定は困難）
        raise _convert_psycopg_error(e, code if connections else "unknown")

    except Exception:
        # その他の例外はそのまま送出
        for code, ctx in connections.items():
            try:
                ctx["connection"].rollback()
            except Exception:
                pass
        raise

    finally:
        # 全接続をclose
        for code, ctx in connections.items():
            try:
                ctx["connection"].close()
            except Exception:
                pass
