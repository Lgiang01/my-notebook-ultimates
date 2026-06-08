# ONP - Personal Open Notebook

AI Personal Knowledge Cockpit, built as a local-first personal workspace for private notes, sources, search, recipes, and exports.

This repository is currently scaffolded from `docs/personal-local-private-build-plan.md`. The first milestone is the project structure for the planned FastAPI backend, Next.js cockpit, SurrealDB storage, local model adapters, and Personal Data Lock Engine.

## Repository Map

```text
api/                         FastAPI entrypoints, routers, and services
open_notebook/               Core domain, database, graph, and utility modules
frontend/                    Next.js workspace UI
docs/                        Product and development documentation
tests/                       Backend, frontend, and E2E test suites
```

## Local Baseline

1. Copy `.env.example` to `.env`.
2. Set `OPEN_NOTEBOOK_ENCRYPTION_KEY` before storing credentials.
3. Start local services with Docker Compose when implementation is ready.

The MVP must default to local/private data handling. External providers are optional and require explicit opt-in.
