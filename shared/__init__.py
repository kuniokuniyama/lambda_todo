"""Shared modules"""
from .db_connection import (
    get_connection,
    get_cursor,
    transaction,
    multi_schema_transaction,
)
from .sql_loader import load_sql, execute_sql_file
from .exceptions import (
    DatabaseError,
    ConnectionError,
    RecordNotFoundError,
    DuplicateRecordError,
)
from .response import (
    success_response,
    error_response,
    not_found_response,
    bad_request_response,
)
from .secret_manager import (
    get_db_config,
    get_schema_connection_params,
    list_available_schemas,
)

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
