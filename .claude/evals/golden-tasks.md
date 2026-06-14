# Golden Tasks

Golden tasks are manual, user-visible workflow checks. They do not replace
deterministic tests; they explain what the tests are meant to protect.

## G1: Local API Health

- Trigger: API startup, config, auth/CORS, or deployment docs changed.
- Evidence: `uv run pytest tests/api/test_app.py -q`.
- Expected: health/readiness behavior works without exposing secrets.
- Failure meaning: local baseline or safe public config regressed.

## G2: Safe Config Surface

- Trigger: `my_notebook/config.py`, `.env.example`, auth, or frontend config client changed.
- Evidence: `uv run pytest tests/api/test_config.py -q` and frontend health/config tests when applicable.
- Expected: provider mode and localhost state are visible; secrets are never returned.
- Failure meaning: public config contract is unsafe or broken.

## G3: Privacy Gate Blocks Unsafe Sends

- Trigger: privacy scan, provider mode, export, AI graph, or recipe flow changed.
- Evidence: `uv run pytest tests/api/test_privacy_scan.py -q`.
- Expected: secrets are detected; external-provider sends are blocked unless explicitly allowed.
- Failure meaning: local-first/private-by-default boundary is weakened.

## G4: Prompt Citation Contract

- Trigger: `prompts/`, source chat, ask, context builder, or trace metadata changed.
- Evidence: prompt-drift eval plus relevant service/graph tests when present.
- Expected: answers over private sources require concrete source/note/chunk IDs or say evidence is missing.
- Failure meaning: traceable answer contract is weakened.

## G5: Frontend Cockpit Reflects Backend State

- Trigger: frontend routes/components/API clients changed.
- Evidence: `cd frontend && npm run test`; add `cd frontend && npm run build` for route/component changes.
- Expected: UI does not invent backend privacy/provider state or hide unsafe actions.
- Failure meaning: cockpit can mislead the user about local/private workflow state.
