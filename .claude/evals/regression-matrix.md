# Regression Matrix

Use this table to choose targeted checks before broadening to `make verify`.

| Surface | Real command | Core files/symbols | Risk caught | Escalate when |
| --- | --- | --- | --- | --- |
| API startup/config/auth | `uv run pytest tests/api/test_app.py -q`; `uv run pytest tests/api/test_config.py -q` | `api/main.py`, `my_notebook/config.py`, `api/auth.py` | broken startup, unsafe config, auth/CORS regression | startup imports, auth, CORS, host/password behavior changed |
| Privacy scan/provider gate | `uv run pytest tests/api/test_privacy_scan.py -q`; `uv run pytest tests/api/test_review_findings.py -q` | `api/privacy_service.py`, `my_notebook/utils/privacy_scan.py`, provider checks | secret leakage, external-provider bypass, unsafe errors | provider/export/AI boundary changed |
| Endpoint contracts | `uv run pytest tests/api/test_endpoints.py -q` | `api/routers/**`, service modules | API shape and status-code regressions | route behavior or response envelope changed |
| Database/migrations | `uv run pytest tests/database -q` | `my_notebook/database/**`, migrations | migration ordering/schema compatibility | migrations or domain persistence changed |
| Prompt/graph/context | targeted API/graph tests if available; otherwise prompt-drift eval | `prompts/**`, `my_notebook/graphs/**`, context builders | citation, context, trace, parser regressions | prompt, context, provider, or trace contract changed |
| Frontend API client | `cd frontend && npm run test -- src/lib/api/health.test.ts` or full frontend test | `frontend/src/lib/api/**` | API client contract drift | client or backend response shape changed |
| Frontend routes/components | `cd frontend && npm run test`; `cd frontend && npm run build` | `frontend/src/app/**`, `frontend/src/components/**` | route/build/UI contract regression | route, layout, or shared component changed |
| Workflow/config docs | JSON validation, frontmatter sanity, static secret/privacy scan | `CLAUDE.md`, `.claude/**`, prompt docs | unsafe permissions, schema drift, secret/path leakage | settings, commands, agents, eval docs changed |
