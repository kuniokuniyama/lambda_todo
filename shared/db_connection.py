"""PostgreSQL 接続管理モジュール（エラーハンドリング強化版）"""
import os
import psycopg2
from psycopg2 import errors as pg_errors
from psycopg2.extras import RealDictCursor
from contextlib import contextmanager

from .exceptions import ConnectionError, DatabaseError, DuplicateRecordError


def get_db_config() -> dict:
    """環境変数からDB接続情報を取得"""
    return {
        "host": os.environ.get("DB_HOST", "localhost"),
        "port": os.environ.get("DB_PORT", "5432"),
        "database": os.environ.get("DB_NAME", "tododb"),
        "user": os.environ.get("DB_USER", "postgres"),
        "password": os.environ.get("DB_PASSWORD", "postgres"),
        "connect_timeout": int(os.environ.get("DB_CONNECT_TIMEOUT", "10")),
    }


def get_connection():
    """DB接続を取得"""
    config = get_db_config()
    try:
        return psycopg2.connect(**config)
    except psycopg2.OperationalError as e:
        raise ConnectionError(f"Database connection failed: {e}")


@contextmanager
def get_cursor(dict_cursor: bool = True):
    """カーソルをコンテキストマネージャーで取得"""
    conn = None
    try:
        conn = get_connection()
        cursor_factory = RealDictCursor if dict_cursor else None
        cur = conn.cursor(cursor_factory=cursor_factory)
        yield conn, cur
    except psycopg2.OperationalError as e:
        raise ConnectionError(f"Database operation failed: {e}")
    except pg_errors.UniqueViolation as e:
        raise DuplicateRecordError(f"Duplicate record: {e}")
    except psycopg2.Error as e:
        raise DatabaseError(f"Database error: {e}")
    finally:
        if conn:
            conn.close()


@contextmanager
def transaction():
    """トランザクション管理用コンテキストマネージャー"""
    conn = None
    try:
        conn = get_connection()
        cur = conn.cursor(cursor_factory=RealDictCursor)
        yield conn, cur
        conn.commit()
    except psycopg2.OperationalError as e:
        if conn:
            conn.rollback()
        raise ConnectionError(f"Database operation failed: {e}")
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
