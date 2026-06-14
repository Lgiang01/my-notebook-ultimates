# Development Docs

The canonical build plan currently lives at `../personal-local-private-build-plan.md`.

## Gate 0 Local Baseline

Requirements:

- Python `>=3.11,<3.14`
- Node.js `>=20.9.0`
- Docker with Compose
- `uv`

Quick start:

```bash
cp .env.example .env
# Replace MY_NOTEBOOK_ENCRYPTION_KEY with a long local secret.
make database
make api
make frontend
```

Verification:

```bash
make verify
```

## Command Reference

Setup:

```bash
uv sync
cp .env.example .env
```

Services:

```bash
make database
make api
make frontend
make start-all
make stop-all
make status
```

Backend checks:

```bash
uv run python -m compileall api my_notebook
uv run pytest tests/api tests/database
```

Frontend checks:

```bash
cd frontend && npm run test
cd frontend && npm run build
```

Narrow iteration examples:

```bash
uv run pytest tests/api/test_review_findings.py -q
uv run pytest tests/api/test_config.py -q
cd frontend && npm run test -- src/lib/api/health.test.ts
```

Security notes:

- `MY_NOTEBOOK_ENCRYPTION_KEY` is required before credential storage is enabled.
- `MY_NOTEBOOK_PASSWORD` is optional on localhost and required when `API_HOST` is not localhost.
- SurrealDB and Ollama ports are bound to `127.0.0.1` in Docker Compose.
- External model providers are disabled by default through `MY_NOTEBOOK_PROVIDER_MODE=local`.

Future development docs should be organized here following the plan:

- `architecture.md`
- `api-reference.md`
- `code-standards.md`
- `development-setup.md`
- `security.md`
- `testing.md`
