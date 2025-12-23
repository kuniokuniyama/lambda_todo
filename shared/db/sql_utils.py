"""SQL実行ユーティリティ

SQLファイルの読み込み・実行、ストアドプロシージャ/関数の呼び出しを提供。
"""

import os
from pathlib import Path
from typing import Any


def get_sql_dir() -> Path:
    """SQLディレクトリのパスを取得"""
    # Lambda 環境では /var/task が作業ディレクトリ
    # ローカルではプロジェクトルート
    base_dir = Path(os.environ.get("LAMBDA_TASK_ROOT", "."))
    return base_dir / "sql"


def load_sql(filename: str) -> str:
    """
    SQLファイルを読み込む

    Args:
        filename: SQLファイル名（例: "select_todos.sql"）

    Returns:
        SQL文字列
    """
    sql_path = get_sql_dir() / filename

    if not sql_path.exists():
        raise FileNotFoundError(f"SQL file not found: {sql_path}")

    with open(sql_path, "r", encoding="utf-8") as f:
        return f.read()


def execute_sql_file(cursor, filename: str, params: dict = None) -> Any:
    """
    SQLファイルを読み込んで実行

    Args:
        cursor: DBカーソル
        filename: SQLファイル名
        params: パラメータ（名前付きプレースホルダー用）

    Returns:
        実行結果
    """
    sql = load_sql(filename)
    cursor.execute(sql, params or {})

    # SELECT文の場合は結果を返す
    if cursor.description:
        return cursor.fetchall()
    return None


def call_procedure(cursor, procedure_name: str, params: tuple = None) -> None:
    """
    ストアドプロシージャを呼び出す（CALL文）

    Args:
        cursor: DBカーソル
        procedure_name: プロシージャ名
        params: パラメータ（タプル）

    Usage:
        call_procedure(cur, "update_statistics", (date,))
    """
    if params:
        placeholders = ", ".join(["%s"] * len(params))
        cursor.execute(f"CALL {procedure_name}({placeholders})", params)
    else:
        cursor.execute(f"CALL {procedure_name}()")


def call_function(cursor, function_name: str, params: tuple = None) -> Any:
    """
    ストアド関数を呼び出す（SELECT文）

    Args:
        cursor: DBカーソル
        function_name: 関数名
        params: パラメータ（タプル）

    Returns:
        関数の戻り値

    Usage:
        result = call_function(cur, "get_total_count", (company_code,))
    """
    if params:
        placeholders = ", ".join(["%s"] * len(params))
        cursor.execute(f"SELECT {function_name}({placeholders})", params)
    else:
        cursor.execute(f"SELECT {function_name}()")

    result = cursor.fetchone()
    if result:
        return result.get(function_name) or list(result.values())[0]
    return None
