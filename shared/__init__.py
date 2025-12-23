"""Shared modules"""

# DB関連
from .db import (
    execute_sql_file,
    get_connection,
    get_cursor,
    get_db_config,
    get_schema_connection_params,
    get_schema_for_company,
    list_available_schemas,
    load_sql,
    multi_schema_transaction,
    transaction,
)

# 例外
from .exceptions import (
    AppError,
    BusinessError,
    ConnectionError,
    DatabaseError,
    DuplicateRecordError,
    NotFoundError,
    RecordNotFoundError,
    ValidationError,
)

# Handler関連
from .base_handler import BaseHandler
from .base_input import BaseInput
from .response import (
    bad_request_response,
    error_response,
    not_found_response,
    success_response,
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
    # スキーマ
    "get_schema_for_company",
    # Secret Manager
    "get_db_config",
    "get_schema_connection_params",
    "list_available_schemas",
    # 例外
    "AppError",
    "ValidationError",
    "NotFoundError",
    "BusinessError",
    "DatabaseError",
    "ConnectionError",
    "RecordNotFoundError",
    "DuplicateRecordError",
    # Handler
    "BaseHandler",
    "BaseInput",
    # レスポンス
    "success_response",
    "error_response",
    "not_found_response",
    "bad_request_response",
]
