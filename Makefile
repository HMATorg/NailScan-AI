.PHONY: install-artifacts dev-api dev-web test-api test-web docker-up docker-down

install-artifacts:
	python scripts/install_artifacts.py

dev-api:
	cd apps/api && uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

dev-web:
	cd apps/web && npm run dev

test-api:
	cd apps/api && uv run pytest -v

test-web:
	cd apps/web && npm run typecheck && npm run test

docker-up:
	docker compose up --build

docker-down:
	docker compose down
