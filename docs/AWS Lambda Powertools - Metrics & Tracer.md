# AWS Lambda Powertools - Metrics & Tracer

## 概要

| 機能 | 用途 | 出力先 |
|------|------|--------|
| **Metrics** | カスタムメトリクス収集 | CloudWatch Metrics |
| **Tracer** | 分散トレーシング | AWS X-Ray |

---

## 1. Tracer（トレーシング）

処理の流れを可視化し、ボトルネックを特定できます。

### 基本的な使い方

```python
from aws_lambda_powertools import Tracer

tracer = Tracer()  # サービス名は環境変数 POWERTOOLS_SERVICE_NAME から

@tracer.capture_lambda_handler
def lambda_handler(event, context):
    result = some_function()
    return result

@tracer.capture_method
def some_function():
    # この関数の実行時間がX-Rayで可視化される
    return "result"
```

### サブセグメント（詳細な追跡）

```python
@tracer.capture_method
def process_order(order_id):
    # 手動でサブセグメントを追加
    with tracer.provider.in_subsegment("validate_order") as subsegment:
        subsegment.put_annotation("order_id", order_id)
        validate(order_id)

    with tracer.provider.in_subsegment("save_to_db") as subsegment:
        save_order(order_id)
```

### アノテーションとメタデータ

```python
@tracer.capture_lambda_handler
def lambda_handler(event, context):
    # アノテーション: X-Rayでフィルタリング可能
    tracer.put_annotation("user_id", "12345")

    # メタデータ: 詳細情報（フィルタリング不可）
    tracer.put_metadata("order_details", {"items": [...], "total": 100})
```

### X-Ray での表示イメージ

```
Lambda Handler (2.5s)
├── validate_input (0.1s)
├── query_database (1.8s)  ← ボトルネック発見！
└── format_response (0.2s)
```

---

## 2. Metrics（メトリクス）

CloudWatch にカスタムメトリクスを送信します。

### 基本的な使い方

```python
from aws_lambda_powertools import Metrics
from aws_lambda_powertools.metrics import MetricUnit

metrics = Metrics()  # 名前空間は環境変数 POWERTOOLS_METRICS_NAMESPACE から

@metrics.log_metrics  # 関数終了時に自動flush
def lambda_handler(event, context):
    # メトリクス追加
    metrics.add_metric(name="OrdersProcessed", unit=MetricUnit.Count, value=1)
    metrics.add_metric(name="OrderAmount", unit=MetricUnit.Count, value=150)

    return {"statusCode": 200}
```

### ディメンション（フィルタリング用）

```python
@metrics.log_metrics
def lambda_handler(event, context):
    # ディメンションを追加（CloudWatchでフィルタリング可能）
    metrics.add_dimension(name="Environment", value="production")
    metrics.add_dimension(name="Region", value="ap-northeast-1")

    metrics.add_metric(name="OrdersProcessed", unit=MetricUnit.Count, value=1)
```

### 複数メトリクスの例

```python
@metrics.log_metrics(capture_cold_start_metric=True)  # コールドスタートも計測
def lambda_handler(event, context):
    start = time.time()

    try:
        result = process_order(event)
        metrics.add_metric(name="SuccessfulOrders", unit=MetricUnit.Count, value=1)
    except Exception:
        metrics.add_metric(name="FailedOrders", unit=MetricUnit.Count, value=1)
        raise
    finally:
        elapsed = (time.time() - start) * 1000
        metrics.add_metric(name="ProcessingTime", unit=MetricUnit.Milliseconds, value=elapsed)
```

---

## 3. 組み合わせ使用例

```python
from aws_lambda_powertools import Logger, Tracer, Metrics
from aws_lambda_powertools.metrics import MetricUnit

logger = Logger()
tracer = Tracer()
metrics = Metrics()

@logger.inject_lambda_context
@tracer.capture_lambda_handler
@metrics.log_metrics(capture_cold_start_metric=True)
def lambda_handler(event, context):
    order_id = event.get("order_id")

    # ログ
    logger.info("Processing order", extra={"order_id": order_id})

    # トレーシング
    tracer.put_annotation("order_id", order_id)

    # メトリクス
    metrics.add_dimension("OrderType", "standard")
    metrics.add_metric("OrdersReceived", MetricUnit.Count, 1)

    result = process_order(order_id)

    return {"statusCode": 200, "body": result}
```

---

## 4. 環境変数設定

```yaml
# template.yaml
Globals:
  Function:
    Environment:
      Variables:
        POWERTOOLS_SERVICE_NAME: todo-api
        POWERTOOLS_METRICS_NAMESPACE: TodoApp
        LOG_LEVEL: INFO
```

---

## 5. 比較表

| 機能 | Logger | Tracer | Metrics |
|------|--------|--------|---------|
| **用途** | ログ出力 | 処理フロー追跡 | 数値計測 |
| **出力先** | CloudWatch Logs | X-Ray | CloudWatch Metrics |
| **可視化** | Logs Insights | X-Ray Console | CloudWatch Dashboard |
| **アラート** | メトリクスフィルター経由 | - | CloudWatch Alarm |
| **コスト** | ログ量に依存 | トレース量に依存 | メトリクス数に依存 |

---

## 6. いつ使うべきか

| シナリオ | 推奨 |
|---------|------|
| デバッグ・調査 | Logger |
| パフォーマンス分析 | Tracer |
| ビジネスKPI監視 | Metrics |
| 障害アラート | Metrics + CloudWatch Alarm |

---

## 7. BaseHandler への組み込み例

```python
from aws_lambda_powertools import Tracer, Metrics
from aws_lambda_powertools.metrics import MetricUnit

tracer = Tracer()
metrics = Metrics()

class BaseHandler(ABC):
    def __init__(self):
        self.logger = logger
        self.tracer = tracer
        self.metrics = metrics

    def __call__(self, event, context):
        with self.tracer.provider.in_subsegment(self.name):
            try:
                result = self.handle(event, context)
                self.metrics.add_metric("Success", MetricUnit.Count, 1)
                return result
            except Exception:
                self.metrics.add_metric("Error", MetricUnit.Count, 1)
                raise
```

---

## 参考リンク

- [AWS Lambda Powertools 公式ドキュメント](https://docs.powertools.aws.dev/lambda/python/latest/)
- [Tracer ドキュメント](https://docs.powertools.aws.dev/lambda/python/latest/core/tracer/)
- [Metrics ドキュメント](https://docs.powertools.aws.dev/lambda/python/latest/core/metrics/)
