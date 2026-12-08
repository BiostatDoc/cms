.PHONY: format lint test pre-pr

format:
	uv run ruff format .

lint:
	uv run ruff check .

test:
	uv run pytest

pre-pr: format lint test
