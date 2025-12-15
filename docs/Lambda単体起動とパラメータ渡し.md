# Lambda単体起動とパラメータ渡し

## 概要

EventBridgeからLambda関数を起動する際、パラメータを渡してバッチ処理を制御できます。
ローカル開発時は `sam local invoke` コマンドでこの動作をシミュレートします。

---

## 1. パラメータの渡し方

### 方法1: イベントJSONファイルを使用（推奨）

```bash
sam local invoke 関数名 --env-vars env.json -e イベントファイル.json
```

**例:**
```bash
sam local invoke BatchProcessFunction --env-vars env.json -e events/batch_process.json
```

### 方法2: パイプで直接JSONを渡す

```bash
echo '{"key": "value"}' | sam local invoke 関数名 --env-vars env.json
```

**例:**
```bash
echo '{"process_type": "cleanup", "target_date": "2024-01-15"}' | sam local invoke BatchProcessFunction --env-vars env.json
```

### 方法3: ヒアドキュメントで複数行JSONを渡す

```bash
sam local invoke BatchProcessFunction --env-vars env.json <<EOF
{
  "process_type": "daily_summary",
  "parameters": {
    "start_date": "2024-01-01",
    "end_date": "2024-01-31"
  }
}
EOF
```

---

## 2. EventBridgeイベントの形式

EventBridgeから起動される場合、Lambda関数は以下の形式のイベントを受け取ります：

```json
{
  "version": "0",
  "id": "12345678-1234-1234-1234-123456789012",
  "detail-type": "Scheduled Event",
  "source": "aws.events",
  "account": "123456789012",
  "time": "2024-01-15T09:00:00Z",
  "region": "ap-northeast-1",
  "resources": [
    "arn:aws:events:ap-northeast-1:123456789012:rule/MyScheduledRule"
  ],
  "detail": {
    "process_type": "daily_batch",
    "target_date": "2024-01-15"
  }
}
```

**ポイント:**
- カスタムパラメータは `detail` フィールドに格納される
- Lambda関数内では `event["detail"]` でパラメータにアクセス

---

## 3. イベントファイルの作成例

### events/eventbridge_daily.json（日次バッチ用）

```json
{
  "version": "0",
  "id": "test-event-001",
  "detail-type": "Scheduled Event",
  "source": "aws.events",
  "account": "123456789012",
  "time": "2024-01-15T09:00:00Z",
  "region": "ap-northeast-1",
  "resources": [],
  "detail": {
    "process_type": "daily_batch",
    "target_date": "2024-01-15"
  }
}
```

### events/eventbridge_cleanup.json（クリーンアップ用）

```json
{
  "version": "0",
  "id": "test-event-002",
  "detail-type": "Scheduled Event",
  "source": "aws.events",
  "account": "123456789012",
  "time": "2024-01-15T23:00:00Z",
  "region": "ap-northeast-1",
  "resources": [],
  "detail": {
    "process_type": "cleanup",
    "retention_days": 30
  }
}
```

### events/simple_params.json（簡易版：detailのみ）

開発時は簡易的にパラメータだけ渡すことも可能です：

```json
{
  "detail": {
    "process_type": "daily_batch",
    "target_date": "2024-01-15"
  }
}
```

---

## 4. Lambda関数でのパラメータ受け取り

```python
def lambda_handler(event, context):
    # EventBridgeからのパラメータを取得
    detail = event.get("detail", {})

    # パラメータを取り出す
    process_type = detail.get("process_type", "default")
    target_date = detail.get("target_date")

    print(f"Process type: {process_type}")
    print(f"Target date: {target_date}")

    # パラメータに応じた処理分岐
    if process_type == "daily_batch":
        return run_daily_batch(target_date)
    elif process_type == "cleanup":
        retention_days = detail.get("retention_days", 30)
        return run_cleanup(retention_days)
    else:
        return {"statusCode": 400, "body": "Unknown process type"}
```

---

## 5. 実践的なテストコマンド

### PostgreSQL接続を伴うバッチ処理のテスト

```bash
# 1. PostgreSQLコンテナが起動していることを確認
docker-compose ps

# 2. ビルド
sam build --use-container

# 3. イベントファイルを指定して実行
sam local invoke BatchProcessFunction \
  --env-vars env.json \
  -e events/eventbridge_daily.json

# 4. パイプで直接パラメータを渡して実行
echo '{"detail": {"process_type": "cleanup", "retention_days": 7}}' | \
  sam local invoke BatchProcessFunction --env-vars env.json
```

### デバッグ出力付きで実行

```bash
sam local invoke BatchProcessFunction \
  --env-vars env.json \
  -e events/eventbridge_daily.json \
  --debug
```

### タイムアウトを指定して実行

```bash
sam local invoke BatchProcessFunction \
  --env-vars env.json \
  -e events/eventbridge_daily.json \
  --timeout 600
```

---

## 6. よくあるパターン

### パターン1: 日付を動的に生成してテスト

```bash
# 今日の日付をパラメータとして渡す
echo "{\"detail\": {\"process_type\": \"daily_batch\", \"target_date\": \"$(date +%Y-%m-%d)\"}}" | \
  sam local invoke BatchProcessFunction --env-vars env.json
```

### パターン2: 複数のテストケースを連続実行

```bash
# テストスクリプト: run_tests.sh
#!/bin/bash
for event_file in events/eventbridge_*.json; do
  echo "=== Testing with $event_file ==="
  sam local invoke BatchProcessFunction --env-vars env.json -e "$event_file"
  echo ""
done
```

### パターン3: 環境ごとに異なるパラメータ

```bash
# 開発環境
sam local invoke BatchProcessFunction \
  --env-vars env.json \
  -e events/dev/daily_batch.json

# 本番相当のテスト
sam local invoke BatchProcessFunction \
  --env-vars env.json \
  -e events/prod/daily_batch.json
```

---

## 7. トラブルシューティング

### イベントが空で渡される

**症状:** `event` が `{}` になる

**原因:** イベントファイルのパスが間違っている、またはファイルが存在しない

**対処:**
```bash
# ファイルの存在確認
ls -la events/

# 絶対パスで指定してみる
sam local invoke BatchProcessFunction \
  --env-vars env.json \
  -e /full/path/to/events/eventbridge_daily.json
```

### JSONパースエラー

**症状:** `json.decoder.JSONDecodeError`

**原因:** イベントJSONの形式が不正

**対処:**
```bash
# JSONの検証
cat events/eventbridge_daily.json | python -m json.tool
```

### パラメータが取得できない

**症状:** `detail.get("key")` が `None` を返す

**原因:** イベント構造の階層が違う

**対処:** Lambda関数内でイベント全体をログ出力して確認
```python
import json
print(f"Received event: {json.dumps(event, indent=2)}")
```
