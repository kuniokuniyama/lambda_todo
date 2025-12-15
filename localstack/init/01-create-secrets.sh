#!/bin/bash
# LocalStack起動時にSecrets Managerにシークレットを作成

echo "Creating secrets in LocalStack..."

# DB接続情報のシークレットを作成
# 会社コードに対応するスキーマを定義
# テスト用: 全スキーマがtododbを使用（実環境では会社ごとに異なるDB）
awslocal secretsmanager create-secret \
  --name /myapp/db/config \
  --description "Database connection configuration for multiple company schemas" \
  --secret-string '{
    "host": "host.docker.internal",
    "port": 5432,
    "schemas": {
      "default": {
        "database": "tododb",
        "username": "postgres",
        "password": "postgres"
      },
      "company_a": {
        "database": "tododb",
        "username": "postgres",
        "password": "postgres"
      },
      "company_b": {
        "database": "tododb",
        "username": "postgres",
        "password": "postgres"
      },
      "company_c": {
        "database": "tododb",
        "username": "postgres",
        "password": "postgres"
      },
      "company_d": {
        "database": "tododb",
        "username": "postgres",
        "password": "postgres"
      },
      "company_e": {
        "database": "tododb",
        "username": "postgres",
        "password": "postgres"
      },
      "company_f": {
        "database": "tododb",
        "username": "postgres",
        "password": "postgres"
      },
      "company_g": {
        "database": "tododb",
        "username": "postgres",
        "password": "postgres"
      }
    }
  }'

echo "Secret created successfully!"

# 確認
awslocal secretsmanager list-secrets
