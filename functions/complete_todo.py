"""Todo完了処理（トランザクション例）"""
import json
from shared.db_connection import transaction


def lambda_handler(event, context):
    """Todoを完了にする（トランザクション管理）"""
    try:
        path_params = event.get("pathParameters", {}) or {}
        todo_id = path_params.get("id")

        if not todo_id:
            return {
                "statusCode": 400,
                "headers": {"Content-Type": "application/json"},
                "body": json.dumps({"error": "id is required"}),
            }

        with transaction() as (conn, cur):
            # 1. Todo を完了に更新
            cur.execute(
                "UPDATE todos SET completed = true, updated_at = CURRENT_TIMESTAMP WHERE id = %s RETURNING *",
                (todo_id,)
            )
            updated = cur.fetchone()

            if not updated:
                # rollback は transaction() が自動で行う
                return {
                    "statusCode": 404,
                    "headers": {"Content-Type": "application/json"},
                    "body": json.dumps({"error": "Todo not found"}),
                }

            # 2. 履歴テーブルに記録（存在する場合）
            # cur.execute(
            #     "INSERT INTO todo_history (todo_id, action) VALUES (%s, %s)",
            #     (todo_id, "completed")
            # )

            # 正常終了 → 自動 commit

        todo = dict(updated)
        todo["created_at"] = todo["created_at"].isoformat()
        todo["updated_at"] = todo["updated_at"].isoformat()

        return {
            "statusCode": 200,
            "headers": {"Content-Type": "application/json"},
            "body": json.dumps(todo, ensure_ascii=False),
        }

    except Exception as e:
        # 例外発生 → 自動 rollback 済み
        return {
            "statusCode": 500,
            "headers": {"Content-Type": "application/json"},
            "body": json.dumps({"error": str(e)}),
        }
