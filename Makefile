.PHONY: dev install lint format test up down migrate load-sample mcp chat api api-demo parse-cmf crosscheck ingest evals evals-live market bourse cmf web web-test web-e2e web-demo refresh deploy-build deploy-data deploy deploy-backup

dev:
	uv run python -m backend.dev

install:
	uv sync

lint:
	uv run ruff check .
	uv run ruff format --check .

format:
	uv run ruff format .
	uv run ruff check --fix .

test:
	uv run pytest

up:
	docker compose up -d

down:
	docker compose down

migrate:
	uv run alembic upgrade head

load-sample:
	uv run python -m backend.data.load_csv

mcp:
	uv run python -m backend.calculator.mcp_server --sample

chat:
	uv run python -m backend.agents.cli --sample

api:
	uv run uvicorn backend.api.main:app --reload

api-demo:
	CHECKPOINTER=memory API_DATA=sample uv run uvicorn backend.api.main:app --reload

web:
	cd frontend && npm install && npm run dev

web-test:
	cd frontend && npm run lint && npm run typecheck && npm run coverage

web-e2e:
	cd frontend && npm run e2e

web-demo:
	cd frontend && npm run demo

parse-cmf:
	uv run python -m backend.data.cmf_parser $(ARGS)

crosscheck:
	uv run python -m backend.data.crosscheck $(ARGS)

market:
	uv run python -m backend.market.refresh $(ARGS)

bourse:
	uv run python -m backend.bourse.refresh $(ARGS)

cmf:
	uv run python -m backend.data.cmf_fetch
	uv run python -m backend.data.cmf_vl

# Every collector once, following API_DATA and EXCHANGE_ENABLED
refresh:
	uv run python -m backend.jobs --once

ingest:
	uv run python -m backend.rag.ingest $(ARGS)

evals:
	uv run python -m backend.evals $(ARGS)

evals-live:
	uv run python -m backend.evals --live $(ARGS)

# --- The public site, on its server (docs/DEPLOY.md) ---
SITE = docker compose -f deploy/docker-compose.yml

deploy-build:
	$(SITE) build

deploy-data:
	$(SITE) run --rm --no-deps refresh python -m backend.jobs --once

deploy:
	$(SITE) up -d --build --wait

deploy-backup:
	mkdir -p backups
	$(SITE) exec -T api python -m backend.market.backup > backups/market-$$(date +%F).db
