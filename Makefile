.PHONY: database api frontend start-all stop-all status verify

database:
	docker compose up -d surrealdb

api:
	uv run python run_api.py

frontend:
	cd frontend && npm run dev

start-all:
	docker compose up -d surrealdb
	@sh -c 'API_RELOAD=false uv run python run_api.py & api_pid=$$!; cd frontend && npm run dev & frontend_pid=$$!; trap "kill $$api_pid $$frontend_pid 2>/dev/null || true" INT TERM EXIT; wait'

stop-all:
	docker compose down

status:
	docker compose ps
	@curl -fsS http://localhost:5055/health || true
	@printf "\n"

verify:
	uv sync
	uv run python -m compileall api my_notebook
	uv run pytest tests/api tests/database
	docker compose config >/dev/null
	cd frontend && npm install
	cd frontend && npm run test
	cd frontend && npm run build
	cd frontend && npm audit --audit-level=moderate
