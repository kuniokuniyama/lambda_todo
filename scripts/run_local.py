#!/usr/bin/env python3
"""Lambda関数をローカルで直接実行するスクリプト

SAMビルド不要で高速にテスト可能。

使い方:
    python scripts/run_local.py list_todos
    python scripts/run_local.py create_todo
    python scripts/run_local.py get_todo
    python scripts/run_local.py company_batch
"""

import importlib
import json
import os
import sys
from pathlib import Path

# プロジェクトルートをパスに追加
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

# 環境変数設定（ローカル実行用）
os.environ.setdefault("AWS_DEFAULT_REGION", "ap-northeast-1")
os.environ.setdefault("LOCALSTACK_ENDPOINT", "http://host.docker.internal:4566")
os.environ.setdefault("POWERTOOLS_SERVICE_NAME", "todo-api")
os.environ.setdefault("POWERTOOLS_METRICS_NAMESPACE", "TodoApi")
os.environ.setdefault("LOG_LEVEL", "DEBUG")

# 関数名とモジュール/イベントのマッピング
FUNCTIONS = {
    "list_todos": ("functions_v2.list_todos", "events/list_todos.json"),
    "create_todo": ("functions_v2.create_todo", "events/create_todo.json"),
    "get_todo": ("functions_v2.get_todo", "events/get_todo.json"),
    "delete_todo": ("functions_v2.delete_todo", "events/delete_todo.json"),
    "complete_todo": ("functions_v2.complete_todo", "events/complete_todo.json"),
    "batch_process": ("functions_v2.batch_process", "events/batch_process_stats.json"),
    "company_batch": ("functions_v2.company_batch", "events/company_batch_daily.json"),
}


class MockContext:
    """Lambda Contextのモック"""
    function_name = "local-test"
    function_version = "$LATEST"
    invoked_function_arn = "arn:aws:lambda:ap-northeast-1:123456789012:function:local-test"
    memory_limit_in_mb = 256
    aws_request_id = "local-request-id"
    log_group_name = "/aws/lambda/local-test"
    log_stream_name = "local-stream"

    def get_remaining_time_in_millis(self):
        return 300000


def main():
    if len(sys.argv) < 2:
        print("使い方: python scripts/run_local.py <function_name>")
        print("\n利用可能な関数:")
        for name in FUNCTIONS:
            print(f"  - {name}")
        sys.exit(1)

    func_name = sys.argv[1]

    if func_name not in FUNCTIONS:
        print(f"Error: Unknown function '{func_name}'")
        print(f"Available: {', '.join(FUNCTIONS.keys())}")
        sys.exit(1)

    module_path, event_file = FUNCTIONS[func_name]

    # イベント読み込み
    event_path = project_root / event_file
    with open(event_path) as f:
        event = json.load(f)

    print(f"=== {func_name} ===")
    print(f"Event: {json.dumps(event, ensure_ascii=False)}")
    print()

    # ハンドラー実行
    module = importlib.import_module(module_path)
    result = module.lambda_handler(event, MockContext())

    print()
    print("=== Result ===")
    print(json.dumps(result, indent=2, ensure_ascii=False, default=str))


if __name__ == "__main__":
    main()
