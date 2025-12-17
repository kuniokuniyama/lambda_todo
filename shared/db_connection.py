"""PostgreSQL 接続管理モジュール（複数スキーマ対応版）"""

import os
from contextlib import contextmanager

import psycopg2
from psycopg2 import errors as pg_errors
from psycopg2.extras import RealDictCursor

from .exceptions import ConnectionError, DatabaseError, DuplicateRecordError
from .secret_manager import get_schema_connection_params

# デフォルトスキーマ名
DEFAULT_SCHEMA = "default"


def get_db_config(schema: str = None) -> dict:
    """
    DB接続情報を取得

    Args:
        schema: スキーマ名（省略時は環境変数または"default"）

    Returns:
        psycopg2.connect()に渡せる辞書
    """
    if schema is None:
        schema = os.environ.get("DB_DEFAULT_SCHEMA", DEFAULT_SCHEMA)

    return get_schema_connection_params(schema)


def get_connection(schema: str = None):
    """
    DB接続を取得

    Args:
        schema: スキーマ名（省略時はデフォルト）
    """
    config = get_db_config(schema)
    try:
        return psycopg2.connect(**config)
    except psycopg2.OperationalError as e:
        raise ConnectionError(f"Database connection failed (schema={schema}): {e}")


@contextmanager
def get_cursor(schema: str = None, dict_cursor: bool = True):
    """
    カーソルをコンテキストマネージャーで取得

    Args:
        schema: スキーマ名（省略時はデフォルト）
        dict_cursor: True の場合 RealDictCursor を使用

    Usage:
        with get_cursor("order") as (conn, cur):
            cur.execute("SELECT * FROM orders")
            rows = cur.fetchall()
    """
    conn = None
    schema_name = schema or os.environ.get("DB_DEFAULT_SCHEMA", DEFAULT_SCHEMA)

    try:
        conn = get_connection(schema_name)
        cursor_factory = RealDictCursor if dict_cursor else None
        cur = conn.cursor(cursor_factory=cursor_factory)
        yield conn, cur
    except psycopg2.OperationalError as e:
        raise ConnectionError(f"Database operation failed (schema={schema_name}): {e}")
    except pg_errors.UniqueViolation as e:
        raise DuplicateRecordError(f"Duplicate record: {e}")
    except psycopg2.Error as e:
        raise DatabaseError(f"Database error: {e}")
    finally:
        if conn:
            conn.close()


@contextmanager
def transaction(schema: str = None):
    """
    トランザクション管理用コンテキストマネージャー

    Args:
        schema: スキーマ名（省略時はデフォルト）

    Usage:
        with transaction("order") as (conn, cur):
            cur.execute("INSERT INTO orders ...")
            cur.execute("UPDATE inventory ...")
            # 正常終了で自動commit、例外発生で自動rollback
    """
    conn = None
    schema_name = schema or os.environ.get("DB_DEFAULT_SCHEMA", DEFAULT_SCHEMA)

    try:
        conn = get_connection(schema_name)
        cur = conn.cursor(cursor_factory=RealDictCursor)
        yield conn, cur
        conn.commit()
    except psycopg2.OperationalError as e:
        if conn:
            conn.rollback()
        raise ConnectionError(f"Database operation failed (schema={schema_name}): {e}")
    except pg_errors.UniqueViolation as e:
        if conn:
            conn.rollback()
        raise DuplicateRecordError(f"Duplicate record: {e}")
    except psycopg2.Error as e:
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
def multi_schema_transaction(schemas: list):
    """
    複数スキーマにまたがるトランザクション管理

    Args:
        schemas: スキーマ名のリスト

    Usage:
        with multi_schema_transaction(["order", "inventory"]) as connections:
            order_cur = connections["order"]["cursor"]
            inv_cur = connections["inventory"]["cursor"]

            order_cur.execute("INSERT INTO orders ...")
            inv_cur.execute("UPDATE inventory ...")
            # 全て成功で全commit、いずれか失敗で全rollback

    Note:
        分散トランザクションではないため、完全な原子性は保証されない。
        厳密な一貫性が必要な場合は別のアプローチを検討。
    """
    connections = {}

    try:
        # 全スキーマに接続
        for schema in schemas:
            conn = get_connection(schema)
            cur = conn.cursor(cursor_factory=RealDictCursor)
            connections[schema] = {"connection": conn, "cursor": cur}

        yield connections

        # 全接続をcommit
        for schema, ctx in connections.items():
            ctx["connection"].commit()

    except Exception:
        # いずれかで例外発生時は全接続をrollback
        for schema, ctx in connections.items():
            try:
                ctx["connection"].rollback()
            except Exception:
                pass
        raise

    finally:
        # 全接続をclose
        for schema, ctx in connections.items():
            try:
                ctx["connection"].close()
            except Exception:
                pass
