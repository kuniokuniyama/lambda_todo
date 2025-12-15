"""Todo一覧取得 Lambda（EventBridge起動対応）"""
from shared.db_connection import get_cursor


def lambda_handler(event, context):
    """
    Todo一覧を取得する

    EventBridge Event:
        detail:
            completed: bool (optional) - 完了状態でフィルタ
            limit: int (optional) - 取得件数上限
    """
    # EventBridgeからのパラメータを取得
    detail = event.get("detail", {})
    completed_filter = detail.get("completed")  # None, True, or False
    limit = detail.get("limit")

    print(f"[list_todos] Parameters: completed={completed_filter}, limit={limit}")

    with get_cursor() as (conn, cur):
        # 基本クエリ
        query = "SELECT * FROM todos"
        params = []

        # 完了状態フィルタ
        if completed_filter is not None:
            query += " WHERE completed = %s"
            params.append(completed_filter)

        query += " ORDER BY created_at DESC"

        # 件数制限
        if limit:
            query += " LIMIT %s"
            params.append(limit)

        cur.execute(query, params if params else None)
        rows = cur.fetchall()

        # datetime を文字列に変換
        todos = []
        for row in rows:
            todo = dict(row)
            todo["created_at"] = todo["created_at"].isoformat()
            todo["updated_at"] = todo["updated_at"].isoformat()
            todos.append(todo)

    result = {
        "success": True,
        "todos": todos,
        "count": len(todos),
    }

    print(f"[list_todos] Result: {len(todos)} todos found")
    return result
