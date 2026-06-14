# My Notebook

AI Personal Knowledge Cockpit, built as a local-first personal workspace for private notes, sources, search, recipes, and exports.

This repository is currently scaffolded from `docs/personal-local-private-build-plan.md`. The first milestone is the project structure for the planned FastAPI backend, Next.js cockpit, SurrealDB storage, local model adapters, and Personal Data Lock Engine.

## Repository Map

```text
api/                         FastAPI entrypoints, routers, and services
my_notebook/                 Core domain, database, graph, and utility modules
frontend/                    Next.js workspace UI
docs/                        Product and development documentation
tests/                       Backend, frontend, and E2E test suites
```

## Local Baseline

1. Copy `.env.example` to `.env`.
2. Set `MY_NOTEBOOK_ENCRYPTION_KEY` before storing credentials.
3. Start SurrealDB:

   ```bash
   make database
   ```

4. Start the API:

   ```bash
   make api
   ```

5. Start the frontend in another terminal:

   ```bash
   make frontend
   ```

6. Open `http://localhost:3000` and check `http://localhost:5055/health`.

The MVP must default to local/private data handling. External providers are optional and require explicit opt-in.

## Development Commands

```bash
uv sync
make verify
make stop-all
```

Local data lives in ignored folders:

- `surreal_data/`
- `notebook_data/`
- `ollama_models/`

Node.js `>=20.9.0` is required by the current Next.js baseline.
