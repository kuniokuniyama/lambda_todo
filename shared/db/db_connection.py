"""PostgreSQL 接続管理モジュール（会社コード対応版）"""

import os
from contextlib import contextmanager

import psycopg
from psycopg import errors as pg_errors
from psycopg.rows import dict_row

from shared.exceptions import ConnectionError, DatabaseError, DuplicateRecordError

from .secret_manager import get_connection_params

# デフォルト会社コード
DEFAULT_COMPANY = "default"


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
    except psycopg.OperationalError as e:
        raise ConnectionError(f"Database connection failed (company={company_code}): {e}")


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
    except psycopg.OperationalError as e:
        raise ConnectionError(f"Database operation failed (company={code}): {e}")
    except pg_errors.UniqueViolation as e:
        raise DuplicateRecordError(f"Duplicate record: {e}")
    except psycopg.Error as e:
        raise DatabaseError(f"Database error: {e}")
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
    except psycopg.OperationalError as e:
        if conn:
            conn.rollback()
        raise ConnectionError(f"Database operation failed (company={code}): {e}")
    except pg_errors.UniqueViolation as e:
        if conn:
            conn.rollback()
        raise DuplicateRecordError(f"Duplicate record: {e}")
    except psycopg.Error as e:
        if conn:
            conn.rollback()
        raise DatabaseError(f"Database error: {e}")
    except Exception:
        if conn:
            conn.rollback()
        raise
    finally:
        if conn:
            conn.close()


@contextmanager
def multi_company_transaction(company_codes: list[str]):
    """
    複数会社にまたがるトランザクション管理

    Args:
        company_codes: 会社コードのリスト

    Usage:
        with multi_company_transaction(["A001", "B001"]) as connections:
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

    except Exception:
        # いずれかで例外発生時は全接続をrollback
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
