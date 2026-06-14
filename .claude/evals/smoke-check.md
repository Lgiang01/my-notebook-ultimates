# Smoke Check Eval

## Purpose

Get fast confidence that the local baseline still boots and exposes safe public
configuration behavior.

## Commands

Run the narrowest relevant subset:

```bash
uv run pytest tests/api/test_app.py -q
uv run pytest tests/api/test_config.py -q
cd frontend && npm run test -- src/lib/api/health.test.ts
```

## Pass Criteria

- API app creation and health/readiness behavior pass.
- Config tests do not expose secrets.
- Frontend health API client tests pass when frontend API surface changed.

## Unverified Surface

This eval does not prove migrations, full endpoint contracts, prompt behavior,
frontend route rendering, dependency security, or full build health.

## Stop Conditions

- Any smoke command fails.
- Failure suggests startup/config/privacy behavior changed unexpectedly.
- The task touches a higher-risk surface that needs a targeted eval instead of
  smoke-only confidence.
