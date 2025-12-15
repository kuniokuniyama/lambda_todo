"""会社別バッチ処理 Lambda（実案件想定のサンプル）"""
from shared.db_connection import get_cursor, transaction
from shared.company_schema import get_schema_for_company


def lambda_handler(event, context):
    """会社コードに応じたスキーマでバッチ処理を実行する"""
    detail = event.get("detail", {})
    company_code = detail.get("company_code")
    process_type = detail.get("process_type")
    target_date = detail.get("target_date")

    print(f"[company_batch] company_code={company_code}, process_type={process_type}, target_date={target_date}")

    # 会社コードからスキーマを決定
    schema = get_schema_for_company(company_code)
    print(f"[company_batch] Resolved schema: {schema}")

    # 処理タイプに応じた処理を実行
    if process_type == "daily_summary":
        result = execute_daily_summary(schema, target_date)
    elif process_type == "monthly_close":
        result = execute_monthly_close(schema, target_date)
    elif process_type == "data_sync":
        result = execute_data_sync(schema)

    result["company_code"] = company_code
    result["schema"] = schema
    result["process_type"] = process_type
    result["success"] = True

    print(f"[company_batch] Result: {result}")
    return result


def execute_daily_summary(schema: str, target_date: str = None) -> dict:
    """日次集計処理"""
    print(f"[daily_summary] schema={schema}, target_date={target_date}")

    with get_cursor(schema) as (conn, cur):
        cur.execute("""
            SELECT
                COUNT(*) as total_count,
                COUNT(*) FILTER (WHERE completed = true) as completed_count,
                COUNT(*) FILTER (WHERE completed = false) as pending_count
            FROM todos
        """)
        row = cur.fetchone()

    return {
        "message": "Daily summary completed",
        "target_date": target_date,
        "summary": dict(row) if row else {}
    }


def execute_monthly_close(schema: str, target_date: str = None) -> dict:
    """月次締め処理"""
    print(f"[monthly_close] schema={schema}, target_date={target_date}")

    with transaction(schema) as (conn, cur):
        cur.execute("""
            UPDATE todos
            SET description = description || ' [CLOSED]'
            WHERE completed = true
              AND description NOT LIKE '%[CLOSED]%'
            RETURNING id
        """)
        closed_ids = [row["id"] for row in cur.fetchall()]

    return {
        "message": "Monthly close completed",
        "target_month": target_date,
        "closed_count": len(closed_ids),
        "closed_ids": closed_ids
    }


def execute_data_sync(schema: str) -> dict:
    """データ同期処理"""
    print(f"[data_sync] schema={schema}")

    with get_cursor(schema) as (conn, cur):
        cur.execute("SELECT COUNT(*) as count FROM todos")
        row = cur.fetchone()
        total_count = row["count"] if row else 0

        cur.execute("""
            SELECT id, title, completed, updated_at
            FROM todos
            ORDER BY updated_at DESC
            LIMIT 5
        """)
        recent_records = []
        for row in cur.fetchall():
            record = dict(row)
            record["updated_at"] = record["updated_at"].isoformat()
            recent_records.append(record)

    return {
        "message": "Data sync completed",
        "total_records": total_count,
        "recent_records": recent_records
    }
