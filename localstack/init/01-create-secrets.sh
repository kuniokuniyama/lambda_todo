#!/bin/bash
# LocalStack起動時にSecrets Managerにシークレットを作成

echo "Creating secrets in LocalStack..."

# DB接続情報のシークレットを作成
# 会社コードをキーにして、スキーマ名と接続情報を管理
awslocal secretsmanager create-secret \
  --name /myapp/db/config \
  --description "Database connection configuration by company code" \
  --secret-string '{
    "host": "host.docker.internal",
    "port": 5432,
    "companies": {
      "default": {
        "schema": "public",
        "dbname": "tododb",
        "username": "postgres",
        "password": "postgres"
      },
      "A001": {
        "schema": "company_a",
        "dbname": "tododb",
        "username": "postgres",
        "password": "postgres"
      },
      "A002": {
        "schema": "company_b",
        "dbname": "tododb",
        "username": "postgres",
        "password": "postgres"
      },
      "B001": {
        "schema": "company_c",
        "dbname": "tododb",
        "username": "postgres",
        "password": "postgres"
      },
      "B002": {
        "schema": "company_d",
        "dbname": "tododb",
        "username": "postgres",
        "password": "postgres"
      },
      "C001": {
        "schema": "company_e",
        "dbname": "tododb",
        "username": "postgres",
        "password": "postgres"
      },
      "C002": {
        "schema": "company_f",
        "dbname": "tododb",
        "username": "postgres",
        "password": "postgres"
      },
      "D001": {
        "schema": "company_g",
        "dbname": "tododb",
        "username": "postgres",
        "password": "postgres"
      }
    }
  }'

echo "Secret created successfully!"

# 確認
awslocal secretsmanager list-secrets
