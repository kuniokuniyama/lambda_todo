"""Shared modules"""

from .db_connection import (
    get_connection,
    get_cursor,
    multi_schema_transaction,
    transaction,
)
from .exceptions import (
    ConnectionError,
    DatabaseError,
    DuplicateRecordError,
    RecordNotFoundError,
)
from .response import (
    bad_request_response,
    error_response,
    not_found_response,
    success_response,
)
from .secret_manager import (
    get_db_config,
    get_schema_connection_params,
    list_available_schemas,
)
from .sql_loader import execute_sql_file, load_sql

__all__ = [
    # DB接続
    "get_connection",
    "get_cursor",
    "transaction",
    "multi_schema_transaction",
    # SQL
    "load_sql",
    "execute_sql_file",
    # 例外
    "DatabaseError",
    "ConnectionError",
    "RecordNotFoundError",
    "DuplicateRecordError",
    # レスポンス
    "success_response",
    "error_response",
    "not_found_response",
    "bad_request_response",
    # Secret Manager
    "get_db_config",
    "get_schema_connection_params",
    "list_available_schemas",
]
