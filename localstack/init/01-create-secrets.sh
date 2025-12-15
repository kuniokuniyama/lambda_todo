#!/bin/bash
# LocalStack起動時にSecrets Managerにシークレットを作成

echo "Creating secrets in LocalStack..."

# DB接続情報のシークレットを作成
awslocal secretsmanager create-secret \
  --name /myapp/db/config \
  --description "Database connection configuration for multiple schemas" \
  --secret-string '{
    "host": "host.docker.internal",
    "port": 5432,
    "schemas": {
      "default": {
        "database": "tododb",
        "username": "postgres",
        "password": "postgres"
      },
      "order": {
        "database": "orderdb",
        "username": "order_user",
        "password": "order_pass"
      },
      "inventory": {
        "database": "inventorydb",
        "username": "inv_user",
        "password": "inv_pass"
      },
      "customer": {
        "database": "customerdb",
        "username": "cust_user",
        "password": "cust_pass"
      },
      "product": {
        "database": "productdb",
        "username": "prod_user",
        "password": "prod_pass"
      },
      "payment": {
        "database": "paymentdb",
        "username": "pay_user",
        "password": "pay_pass"
      },
      "shipping": {
        "database": "shippingdb",
        "username": "ship_user",
        "password": "ship_pass"
      }
    }
  }'

echo "Secret created successfully!"

# 確認
awslocal secretsmanager list-secrets
