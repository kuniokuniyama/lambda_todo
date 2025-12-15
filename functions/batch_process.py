"""バッチ処理 Lambda（EventBridge起動対応）"""
from shared.db_connection import transaction, get_cursor


def call_procedure(cursor, procedure_name: str, params: tuple = None):
    """
    ストアドプロシージャを呼び出す（CALL文）

    Args:
        cursor: DBカーソル
        procedure_name: プロシージャ名
        params: パラメータ（タプル）
    """
    if params:
        cursor.execute(f"CALL {procedure_name}(%s)", params)
    else:
        cursor.execute(f"CALL {procedure_name}()")


def call_function(cursor, function_name: str, params: tuple = None):
    """
    ストアド関数を呼び出す（SELECT文）

    Args:
        cursor: DBカーソル
        function_name: 関数名
        params: パラメータ（タプル）

    Returns:
        関数の戻り値
    """
    if params:
        cursor.execute(f"SELECT {function_name}(%s)", params)
    else:
        cursor.execute(f"SELECT {function_name}()")

    result = cursor.fetchone()
    # RealDictCursor の場合は関数名がキーになる
    if result:
        return result.get(function_name) or list(result.values())[0]
    return None


def lambda_handler(event, context):
    """
    バッチ処理を実行する

    EventBridge Event:
        detail:
            action: str (required) - 実行するアクション
                - delete_completed: 完了済みTodoを削除
                - reset_all: 全Todoを未完了にリセット
                - get_count: Todo件数を取得
                - get_completion_rate: 完了率を取得
                - get_stats: 統計情報を一括取得
    """
    # EventBridgeからのパラメータを取得
    detail = event.get("detail", {})
    action = detail.get("action")

    print(f"[batch_process] Action: {action}")

    if not action:
        raise ValueError("action is required in detail")

    result = {"action": action}

    if action == "delete_completed":
        # 完了済みTodoを削除（プロシージャ）
        with transaction() as (_, cur):
            call_procedure(cur, "delete_completed_todos")
            result["message"] = "Completed todos deleted"

    elif action == "reset_all":
        # 全Todoを未完了にリセット（プロシージャ）
        with transaction() as (_, cur):
            call_procedure(cur, "reset_all_todos")
            result["message"] = "All todos reset to incomplete"

    elif action == "get_count":
        # Todo件数を取得（関数）
        with get_cursor() as (_, cur):
            count = call_function(cur, "get_todo_count")
            result["count"] = count

    elif action == "get_completion_rate":
        # 完了率を取得（関数）
        with get_cursor() as (_, cur):
            rate = call_function(cur, "get_completion_rate")
            result["completion_rate"] = float(rate)

    elif action == "get_stats":
        # 統計情報を一括取得（複数関数呼び出し）
        with get_cursor() as (_, cur):
            count = call_function(cur, "get_todo_count")
            rate = call_function(cur, "get_completion_rate")
            result["stats"] = {
                "total_count": count,
                "completion_rate": float(rate),
            }

    else:
        valid_actions = [
            "delete_completed",
            "reset_all",
            "get_count",
            "get_completion_rate",
            "get_stats",
        ]
        raise ValueError(f"Invalid action: {action}. Valid actions: {valid_actions}")

    result["success"] = True
    print(f"[batch_process] Result: {result}")
    return result
