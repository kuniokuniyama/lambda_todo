"""Secrets Manager から DB 接続情報を取得するモジュール"""
import os
import json
from functools import lru_cache
from typing import Optional


# ローカル開発用のDB設定をキャッシュ
_local_db_config: Optional[dict] = None


def _load_local_config() -> dict:
    """ローカル開発用の設定を環境変数から読み込む"""
    global _local_db_config

    if _local_db_config is not None:
        return _local_db_config

    # 環境変数 DB_SCHEMAS_CONFIG が設定されている場合はJSONとしてパース
    schemas_config = os.environ.get("DB_SCHEMAS_CONFIG")
    if schemas_config:
        _local_db_config = json.loads(schemas_config)
        return _local_db_config

    # 従来の環境変数形式（後方互換性）
    _local_db_config = {
        "host": os.environ.get("DB_HOST", "localhost"),
        "port": int(os.environ.get("DB_PORT", "5432")),
        "schemas": {
            "default": {
                "database": os.environ.get("DB_NAME", "tododb"),
                "username": os.environ.get("DB_USER", "postgres"),
                "password": os.environ.get("DB_PASSWORD", "postgres"),
            }
        }
    }
    return _local_db_config


def _is_local_environment() -> bool:
    """ローカル開発環境かどうかを判定"""
    return os.environ.get("AWS_SAM_LOCAL") == "true"


@lru_cache(maxsize=1)
def _get_secret_from_aws(secret_name: str) -> dict:
    """
    Secrets Manager からシークレットを取得（キャッシュ付き）

    Note:
        lru_cacheによりLambda実行環境内でキャッシュされる。
        コールドスタート時のみSecrets Manager APIを呼び出す。
    """
    import boto3
    from botocore.exceptions import ClientError

    client = boto3.client("secretsmanager")

    try:
        response = client.get_secret_value(SecretId=secret_name)
        return json.loads(response["SecretString"])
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
        secret_name: Secrets Manager のシークレット名（本番環境用）
                    ローカル環境では無視される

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
    if _is_local_environment():
        return _load_local_config()

    # 本番環境: Secrets Manager から取得
    if not secret_name:
        secret_name = os.environ.get("DB_SECRET_NAME", "/myapp/db/config")

    return _get_secret_from_aws(secret_name)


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
        "database": schema_config["database"],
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
    global _local_db_config
    _local_db_config = None
    _get_secret_from_aws.cache_clear()
