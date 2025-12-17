.PHONY: help install install-ci lock-check lint format test clean docker-up docker-down sam-local sam-invoke sam-build

# デフォルトターゲット
help:
	@echo "利用可能なコマンド:"
	@echo ""
	@echo "  セットアップ"
	@echo "    make install       - 依存関係をインストール"
	@echo "    make install-ci    - CI用インストール (lockファイル検証付き)"
	@echo "    make lock-check    - poetry.lock の整合性チェック"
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
	@echo "    make sam-build     - SAM ビルド"
	@echo "    make sam-local     - SAM ローカル API 起動"
	@echo "    make sam-invoke    - Lambda 単体実行 (FUNC=関数名 EVENT=イベントファイル)"
	@echo ""
	@echo "  クリーンアップ"
	@echo "    make clean         - キャッシュ/ビルド成果物削除"

# =============================================================================
# セットアップ
# =============================================================================
install:
	poetry install

install-ci:
	poetry install --no-interaction --sync
	@echo "✅ 依存関係のインストール完了"

lock-check:
	@echo "🔍 poetry.lock の整合性をチェック中..."
	poetry check --lock
	@echo "✅ poetry.lock は pyproject.toml と整合しています"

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

# =============================================================================
# クリーンアップ
# =============================================================================
clean:
	rm -rf .aws-sam/
	rm -rf .pytest_cache/
	rm -rf .ruff_cache/
	rm -rf __pycache__/
	rm -rf functions/__pycache__/
	rm -rf shared/__pycache__/
	rm -rf tests/__pycache__/
	rm -rf .coverage
	rm -rf htmlcov/
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete 2>/dev/null || true
