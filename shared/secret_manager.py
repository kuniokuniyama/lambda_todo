"""Secrets Manager から DB 接続情報を取得するモジュール"""

import json
import os
from functools import lru_cache
from typing import Optional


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
        print(f"[secret_manager] Using LocalStack endpoint: {endpoint_url}")
        return boto3.client(
            "secretsmanager",
            endpoint_url=endpoint_url,
            region_name=os.environ.get("AWS_REGION", "ap-northeast-1"),
            aws_access_key_id="dummy",
            aws_secret_access_key="dummy",
        )

    print("[secret_manager] Using AWS Secrets Manager")
    return boto3.client("secretsmanager")


@lru_cache(maxsize=1)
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
        print(f"[secret_manager] Fetching secret: {secret_name}")
        response = client.get_secret_value(SecretId=secret_name)
        secret_data = json.loads(response["SecretString"])
        print("[secret_manager] Secret fetched successfully")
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
            "schemas": {
                "schema_name": {
                    "database": "...",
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


def get_schema_connection_params(schema: str, secret_name: str = None) -> dict:
    """
    指定スキーマのDB接続パラメータを取得する

    Args:
        schema: スキーマ名（例: "order", "inventory", "customer"）
        secret_name: Secrets Manager のシークレット名

    Returns:
        psycopg2.connect() に渡せる形式の辞書
        {
            "host": "...",
            "port": 5432,
            "database": "...",
            "user": "...",
            "password": "..."
        }
    """
    config = get_db_config(secret_name)

    if schema not in config.get("schemas", {}):
        available = list(config.get("schemas", {}).keys())
        raise ValueError(f"Unknown schema: {schema}. Available: {available}")

    schema_config = config["schemas"][schema]

    return {
        "host": config["host"],
        "port": config["port"],
        "dbname": schema_config.get("dbname") or schema_config.get("database"),
        "user": schema_config["username"],
        "password": schema_config["password"],
        "connect_timeout": int(os.environ.get("DB_CONNECT_TIMEOUT", "10")),
    }


def list_available_schemas(secret_name: str = None) -> list:
    """
    利用可能なスキーマ一覧を取得する

    Returns:
        スキーマ名のリスト
    """
    config = get_db_config(secret_name)
    return list(config.get("schemas", {}).keys())


def clear_cache():
    """
    キャッシュをクリアする（テスト用）
    """
    _get_secret.cache_clear()
