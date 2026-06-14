# Quality Gate Eval

## Purpose

Choose the current repository quality gate without inventing unsupported lint or
typecheck commands.

## Narrow Gates

- Backend/API/config:
  - `uv run python -m compileall api my_notebook`
  - `uv run pytest tests/api -q`
- Database/migrations:
  - `uv run pytest tests/database -q`
- Frontend:
  - `cd frontend && npm run test`
  - `cd frontend && npm run build`
- Workflow/config docs:
  - `python -m json.tool .claude/settings.json >/dev/null`
  - `python -m json.tool .claude/settings.local.json >/dev/null`
  - markdown/frontmatter sanity checks
  - static secret/privacy scan

## Broad Gate

```bash
make verify
```

`make verify` currently runs dependency sync, Python compileall, backend/database
tests, Docker Compose config validation, frontend install, frontend tests,
frontend build, and moderate-level npm audit.

## Known Gaps To Report

- Python lint is not wired.
- Python static type checking is not wired.
- Frontend lint is not wired.
- Frontend type checking is mostly implicit through `next build`.
- E2E tests are not a proven release gate yet.
