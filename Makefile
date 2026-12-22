# Common commands. Run `make` to see the list.
PY      := backend/.venv/bin/python
BIN     := .venv/bin
NPM     := npm --prefix frontend

.DEFAULT_GOAL := help
.PHONY: help setup dev dev-backend dev-frontend test test-backend test-frontend test-postgres e2e \
        lint fmt demo build migrate api-types

help: ## Show this help
	@grep -hE '^[a-z0-9-]+:.*## ' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  %-16s %s\n", $$1, $$2}'

setup: ## Create the Python virtualenv and install all dependencies
	test -x $(PY) || python3 -m venv backend/.venv
	$(PY) -m pip install -q -r backend/requirements-dev.txt
	$(NPM) ci

dev: ## Run backend (8000) and frontend (5173) together
	$(MAKE) -j2 dev-backend dev-frontend

# One key for the whole run. The server would make up a new one at every reload, and that ends the session.
dev-backend: migrate
	cd backend && SECRET_KEY=$$($(BIN)/python -c "import secrets; print(secrets.token_hex(32))") \
		COOKIE_SECURE=false $(BIN)/uvicorn app.main:app --reload --port 8000

dev-frontend:
	$(NPM) run dev

migrate: ## Apply database migrations
	cd backend && $(BIN)/alembic upgrade head

test: test-backend test-frontend ## Run all unit and integration tests

test-backend:
	cd backend && $(BIN)/pytest

test-frontend:
	$(NPM) test

test-postgres: ## Run backend tests on PostgreSQL (set TEST_POSTGRES_URL)
	cd backend && $(BIN)/pytest

e2e: ## Browser tests (Playwright) against a demo database
	$(NPM) run e2e
	$(NPM) run e2e:telegram

lint: ## Static checks: ruff, mypy, ESLint, TypeScript
	cd backend && $(BIN)/ruff check . ../sintetik && $(BIN)/ruff format --check . ../sintetik && $(BIN)/mypy
	$(NPM) run lint
	$(NPM) run typecheck

fmt: ## Format backend code
	cd backend && $(BIN)/ruff check --fix . ../sintetik && $(BIN)/ruff format . ../sintetik

demo: migrate ## Fill the local database with synthetic data and write sample import files
	cd backend && $(BIN)/python -m app.cli demo

api-types: ## Regenerate frontend API types from the OpenAPI schema
	cd backend && $(BIN)/python -m app.cli openapi > ../frontend/src/api/openapi.json
	$(NPM) run api-types

build: ## Build the production Docker image
	docker build -f deploy/Dockerfile -t tta-panel:latest .
