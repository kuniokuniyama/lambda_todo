"""バッチ処理 Lambda（EventBridge起動対応）"""
from shared.db_connection import transaction, get_cursor
from shared.logger import log_handler


def call_procedure(cursor, procedure_name: str, params: tuple = None):
    """ストアドプロシージャを呼び出す（CALL文）"""
    if params:
        cursor.execute(f"CALL {procedure_name}(%s)", params)
    else:
        cursor.execute(f"CALL {procedure_name}()")


def call_function(cursor, function_name: str, params: tuple = None):
    """ストアド関数を呼び出す（SELECT文）"""
    if params:
        cursor.execute(f"SELECT {function_name}(%s)", params)
    else:
        cursor.execute(f"SELECT {function_name}()")

    result = cursor.fetchone()
    if result:
        return result.get(function_name) or list(result.values())[0]
    return None


@log_handler(name="バッチ処理")
def lambda_handler(event, context):
    """バッチ処理を実行する"""
    detail = event.get("detail", {})
    action = detail.get("action")

    result = {"action": action}

    if action == "delete_completed":
        with transaction() as (conn, cur):
            call_procedure(cur, "delete_completed_todos")
            result["message"] = "Completed todos deleted"

    elif action == "reset_all":
        with transaction() as (conn, cur):
            call_procedure(cur, "reset_all_todos")
            result["message"] = "All todos reset to incomplete"

    elif action == "get_count":
        with get_cursor() as (conn, cur):
            count = call_function(cur, "get_todo_count")
            result["count"] = count

    elif action == "get_completion_rate":
        with get_cursor() as (conn, cur):
            rate = call_function(cur, "get_completion_rate")
            result["completion_rate"] = float(rate)

    elif action == "get_stats":
        with get_cursor() as (conn, cur):
            count = call_function(cur, "get_todo_count")
            rate = call_function(cur, "get_completion_rate")
            result["stats"] = {
                "total_count": count,
                "completion_rate": float(rate),
            }

    result["success"] = True
    return result
