"""会社コードとスキーマのマッピング"""

from typing import Optional

# 会社コード → スキーマ名のマッピング定数
COMPANY_SCHEMA_MAP = {
    "A001": "company_a",
    "A002": "company_b",
    "B001": "company_c",
    "B002": "company_d",
    "C001": "company_e",
    "C002": "company_f",
    "D001": "company_g",
}


def get_schema_for_company(company_code: str) -> str:
    """
    会社コードからスキーマ名を取得する

    Args:
        company_code: 会社コード（例: "A001", "B001"）

    Returns:
        スキーマ名（例: "company_a", "company_b"）

    Raises:
        ValueError: 不明な会社コードの場合
    """
    if not company_code:
        raise ValueError("company_code is required")

    if company_code not in COMPANY_SCHEMA_MAP:
        available = list(COMPANY_SCHEMA_MAP.keys())
        raise ValueError(f"Unknown company code: {company_code}. Available: {available}")

    return COMPANY_SCHEMA_MAP[company_code]


def get_company_code_for_schema(schema: str) -> Optional[str]:
    """
    スキーマ名から会社コードを逆引きする

    Args:
        schema: スキーマ名

    Returns:
        会社コード。見つからない場合はNone
    """
    for code, schema_name in COMPANY_SCHEMA_MAP.items():
        if schema_name == schema:
            return code
    return None


def list_company_codes() -> list[str]:
    """
    利用可能な会社コード一覧を取得する

    Returns:
        会社コードのリスト
    """
    return list(COMPANY_SCHEMA_MAP.keys())


def list_schemas() -> list[str]:
    """
    利用可能なスキーマ一覧を取得する

    Returns:
        スキーマ名のリスト
    """
    return list(COMPANY_SCHEMA_MAP.values())
