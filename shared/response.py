"""APIレスポンス生成ユーティリティ"""

import json
from typing import Any


def success_response(body: Any, status_code: int = 200) -> dict:
    """成功レスポンスを生成"""
    return {
        "statusCode": status_code,
        "headers": {
            "Content-Type": "application/json",
            "Access-Control-Allow-Origin": "*",
        },
        "body": json.dumps(body, ensure_ascii=False, default=str),
    }


def error_response(message: str, status_code: int = 500, details: Any = None) -> dict:
    """エラーレスポンスを生成"""
    body = {"error": message}
    if details:
        body["details"] = details

    return {
        "statusCode": status_code,
        "headers": {
            "Content-Type": "application/json",
            "Access-Control-Allow-Origin": "*",
        },
        "body": json.dumps(body, ensure_ascii=False),
    }


def not_found_response(resource: str = "Resource") -> dict:
    """404レスポンスを生成"""
    return error_response(f"{resource} not found", 404)


def bad_request_response(message: str) -> dict:
    """400レスポンスを生成"""
    return error_response(message, 400)
