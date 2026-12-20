RUN = cd apps/mcp-server-py && uv run --locked
.PHONY: test lint check
test:
	$(RUN) pytest -q
lint:
	$(RUN) ruff check .
	$(RUN) ruff format --check .
	$(RUN) mypy src tests
check: lint test
