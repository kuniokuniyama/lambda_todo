"""Secrets Manager から DB 接続情報を取得するモジュール"""

import json
import os
from functools import lru_cache
from typing import Optional

from shared.log_utils import logger


def _get_localstack_endpoint() -> Optional[str]:
    """
    LocalStackのエンドポイントURLを取得

    Returns:
        エンドポイントURL。未設定の場合はNone（本番Secrets Manager使用）
    """
    return os.environ.get("LOCALSTACK_ENDPOINT")


def _create_secrets_client():
    """
    Secrets Managerクライアントを作成

    LOCALSTACK_ENDPOINT が設定されている場合はLocalStackを使用
    未設定の場合は本番Secrets Managerを使用
    """
    import boto3

    endpoint_url = _get_localstack_endpoint()

    if endpoint_url:
        logger.debug(f"Using LocalStack endpoint: {endpoint_url}")
        return boto3.client(
            "secretsmanager",
            endpoint_url=endpoint_url,
            region_name=os.environ.get("AWS_REGION", "ap-northeast-1"),
            aws_access_key_id="dummy",
            aws_secret_access_key="dummy",
        )

    logger.debug("Using AWS Secrets Manager")
    return boto3.client("secretsmanager")


@lru_cache(maxsize=16)
def _get_secret(secret_name: str) -> dict:
    """
    Secrets Manager からシークレットを取得（キャッシュ付き）

    Note:
        lru_cacheによりLambda実行環境内でキャッシュされる。
        コールドスタート時のみSecrets Manager APIを呼び出す。
    """
    from botocore.exceptions import ClientError

    client = _create_secrets_client()

    try:
        logger.debug(f"Fetching secret: {secret_name}")
        response = client.get_secret_value(SecretId=secret_name)
        secret_data = json.loads(response["SecretString"])
        logger.debug("Secret fetched successfully")
        return secret_data
    except ClientError as e:
        error_code = e.response.get("Error", {}).get("Code", "")
        if error_code == "ResourceNotFoundException":
            raise ValueError(f"Secret not found: {secret_name}")
        elif error_code == "AccessDeniedException":
            raise PermissionError(f"Access denied to secret: {secret_name}")
        else:
            raise


def get_db_config(secret_name: str = None) -> dict:
    """
    DB接続情報を取得する

    Args:
        secret_name: Secrets Manager のシークレット名
                    省略時は環境変数 DB_SECRET_NAME を使用

    Returns:
        DB接続情報の辞書
        {
            "host": "...",
            "port": 5432,
            "companies": {
                "A001": {
                    "schema": "company_a",
                    "dbname": "...",
                    "username": "...",
                    "password": "..."
                },
                ...
            }
        }
    """
    if not secret_name:
        secret_name = os.environ.get("DB_SECRET_NAME", "/myapp/db/config")

    return _get_secret(secret_name)


def get_connection_params(company_code: str, secret_name: str = None) -> dict:
    """
    指定会社コードのDB接続パラメータを取得する

    Args:
        company_code: 会社コード（例: "A001", "B001"）または "default"
        secret_name: Secrets Manager のシークレット名

    Returns:
        psycopg.connect() に渡せる形式の辞書
        {
            "host": "...",
            "port": 5432,
            "dbname": "...",
            "user": "...",
            "password": "...",
            "options": "-c search_path=schema_name"
        }
    """
    config = get_db_config(secret_name)

    if company_code not in config.get("companies", {}):
        available = list(config.get("companies", {}).keys())
        raise ValueError(f"Unknown company code: {company_code}. Available: {available}")

    company_config = config["companies"][company_code]

    return {
        "host": config["host"],
        "port": config["port"],
        "dbname": company_config["dbname"],
        "user": company_config["username"],
        "password": company_config["password"],
        "options": f"-c search_path={company_config['schema']}",
        "connect_timeout": int(os.environ.get("DB_CONNECT_TIMEOUT", "10")),
    }


def list_company_codes(secret_name: str = None) -> list[str]:
    """
    利用可能な会社コード一覧を取得する

    Returns:
        会社コードのリスト
    """
    config = get_db_config(secret_name)
    return list(config.get("companies", {}).keys())


def clear_cache():
    """
    キャッシュをクリアする（テスト用）
    """
    _get_secret.cache_clear()
