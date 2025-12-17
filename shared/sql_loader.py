"""SQLファイル読み込みモジュール"""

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
