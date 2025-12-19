.PHONY: help setup install export check-env lint format test clean docker-up docker-down sam-local sam-invoke sam-build sam-build-v2 sam-invoke-v2 sam-debug-v2

# デフォルトターゲット
help:
	@echo "利用可能なコマンド:"
	@echo ""
	@echo "  セットアップ"
	@echo "    make setup         - 開発環境の初期セットアップ (DevContainer用)"
	@echo "    make install       - 依存関係をインストール (lock更新 + install)"
	@echo "    make export        - requirements.txt を生成 (SAMビルド用)"
	@echo "    make check-env     - 環境構築の確認"
	@echo ""
	@echo "  コード品質"
	@echo "    make lint          - リンター実行 (ruff)"
	@echo "    make format        - フォーマット実行 (black + isort)"
	@echo "    make check         - lint + format チェック (CI用)"
	@echo ""
	@echo "  テスト"
	@echo "    make test          - pytest 実行"
	@echo "    make test-cov      - カバレッジ付きテスト"
	@echo ""
	@echo "  Docker"
	@echo "    make docker-up     - PostgreSQL/LocalStack 起動"
	@echo "    make docker-down   - コンテナ停止"
	@echo "    make docker-logs   - ログ表示"
	@echo ""
	@echo "  SAM"
	@echo "    make sam-build     - SAM ビルド (template.yaml)"
	@echo "    make sam-local     - SAM ローカル API 起動"
	@echo "    make sam-invoke    - Lambda 単体実行 (FUNC=関数名 EVENT=イベントファイル)"
	@echo "    make sam-build-v2  - SAM ビルド (template_v2.yaml, Docker内)"
	@echo "    make sam-invoke-v2 - Lambda v2 単体実行 (FUNC=関数名 EVENT=イベントファイル)"
	@echo "    make sam-debug-v2  - Lambda v2 デバッグ起動 (FUNC=関数名 EVENT=イベントファイル)"
	@echo ""
	@echo "  クリーンアップ"
	@echo "    make clean         - キャッシュ/ビルド成果物削除"

# =============================================================================
# セットアップ
# =============================================================================
setup:
	python -m pip install --upgrade pip
	python -m pip install pipx
	pipx ensurepath
	pipx install poetry
	pipx inject poetry poetry-plugin-export
	pipx install aws-sam-cli
	poetry config virtualenvs.in-project true
	poetry install --extras dev --no-interaction

install:
	poetry lock
	poetry install --extras dev

export:
	poetry export -f requirements.txt --without-hashes --only main -o requirements.txt

check-env:
	@echo "=== 環境構築の確認 ==="
	@echo ""
	@echo "Python:"
	@python --version
	@echo ""
	@echo "Poetry:"
	@poetry --version
	@echo ""
	@echo "SAM CLI:"
	@sam --version
	@echo ""
	@echo "開発ツール:"
	@poetry run ruff --version
	@poetry run black --version
	@poetry run isort --version
	@echo ""
	@echo "poetry.lock 整合性:"
	@poetry check --lock

# =============================================================================
# コード品質
# =============================================================================
lint:
	poetry run ruff check .

lint-fix:
	poetry run ruff check . --fix

format:
	poetry run black .
	poetry run isort .

format-check:
	poetry run black --check .
	poetry run isort --check-only .

check: lint format-check

# =============================================================================
# テスト
# =============================================================================
test:
	poetry run pytest tests/ -v

test-cov:
	poetry run pytest tests/ -v --cov=functions --cov=shared --cov-report=term-missing

# =============================================================================
# Docker
# =============================================================================
docker-up:
	docker-compose up -d

docker-down:
	docker-compose down

docker-logs:
	docker-compose logs -f

docker-restart: docker-down docker-up

# =============================================================================
# SAM
# =============================================================================
sam-build:
	sam build

sam-local:
	sam local start-api --docker-network lambda-local

sam-invoke:
	@if [ -z "$(FUNC)" ]; then \
		echo "使用方法: make sam-invoke FUNC=関数名 EVENT=events/xxx.json"; \
		echo ""; \
		echo "利用可能な関数:"; \
		echo "  ListTodosFunction, CreateTodoFunction, GetTodoFunction,"; \
		echo "  DeleteTodoFunction, CompleteTodoFunction, BatchProcessFunction"; \
		exit 1; \
	fi
	sam local invoke $(FUNC) -e $(EVENT) --docker-network lambda-local

# SAM v2 (template_v2.yaml)
sam-build-v2:
	sam build -t template_v2.yaml --use-container

sam-invoke-v2:
	@if [ -z "$(FUNC)" ]; then \
		echo "使用方法: make sam-invoke-v2 FUNC=関数名 EVENT=events/xxx.json"; \
		echo ""; \
		echo "利用可能な関数 (Observability版):"; \
		echo "  ListTodosWithObservabilityFunction, CreateTodoWithObservabilityFunction"; \
		echo ""; \
		echo "利用可能な関数 (基本版):"; \
		echo "  ListTodosFunctionV2, CreateTodoFunctionV2, GetTodoFunctionV2,"; \
		echo "  DeleteTodoFunctionV2, CompleteTodoFunctionV2, BatchProcessFunctionV2"; \
		exit 1; \
	fi
	sam local invoke $(FUNC) -t .aws-sam/build/template.yaml -e $(EVENT) --docker-network lambda-local

sam-debug-v2:
	@if [ -z "$(FUNC)" ]; then \
		echo "使用方法: make sam-debug-v2 FUNC=関数名 EVENT=events/xxx.json"; \
		echo ""; \
		echo "利用可能な関数 (Observability版):"; \
		echo "  ListTodosWithObservabilityFunction, CreateTodoWithObservabilityFunction"; \
		echo ""; \
		echo "利用可能な関数 (基本版):"; \
		echo "  ListTodosFunctionV2, CreateTodoFunctionV2, GetTodoFunctionV2,"; \
		echo "  DeleteTodoFunctionV2, CompleteTodoFunctionV2, BatchProcessFunctionV2"; \
		echo ""; \
		echo "デバッガー待機後、VS Codeで 'SAM: Attach to Lambda (port 5890)' を選択してアタッチ"; \
		exit 1; \
	fi
	sam local invoke $(FUNC) -t .aws-sam/build/template.yaml -e $(EVENT) --docker-network lambda-local -d 5890 --debug-args="-m debugpy --listen 0.0.0.0:5890 --wait-for-client"

# =============================================================================
# クリーンアップ
# =============================================================================
clean:
	rm -rf .aws-sam/
	rm -rf .pytest_cache/
	rm -rf .ruff_cache/
