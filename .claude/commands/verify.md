---
name: verify
description: Select and run the right verification depth for My Notebook.
disable-model-invocation: true
---

## Purpose

Select the smallest verification depth that can confirm the changed behavior.

Verify scope:

`$ARGUMENTS`

## When to use

Use after any code, prompt, config, migration, workflow, or documentation change
that affects execution. Always use before `/checkpoint` and final handoff.

## Required context

- Changed files and intended behavior.
- Touched runtime layer: `api`, `database`, `frontend`, `prompt`, `privacy`,
  `config`, `workflow`, or `full`.
- Risk level and whether the change crosses privacy/provider/export boundaries.
- Prior command failures, if any.

## Procedure

1. Map changed files to the narrowest scope.
2. Run the fastest relevant command first.
3. Capture pass/fail and important warnings.
4. Stop on first failure and re-enter Discover/Plan with the failure evidence.
5. Broaden only when targeted checks pass or cross-surface risk requires it.
6. Consult `.claude/evals/README.md` and the relevant eval doc for touched
   surfaces before reporting final status.

## Allowed operations

Run local verification commands already supported by repo policy/settings. Do
not start long-running servers unless required for the check; if started, report
the process state and cleanup plan.

## Verification

- `api`: targeted backend tests first, then wider API tests when needed:
  - `uv run pytest tests/api/test_config.py -q`
  - `uv run pytest tests/api/test_review_findings.py -q`
  - `uv run pytest tests/api -q`
- `database`: migration tests:
  - `uv run pytest tests/database -q`
- `frontend`: Vitest/build checks:
  - `cd frontend && npm run test`
  - `cd frontend && npm run build`
- `config` or `.claude`: static validation and config-sensitive tests:
  - `python -m json.tool .claude/settings.json >/dev/null`
  - `python -m json.tool .claude/settings.local.json >/dev/null`
  - `uv run pytest tests/api/test_config.py -q`
- `workflow` or docs: markdown/frontmatter sanity, secret/privacy scan, and
  `/anti-drift` review.
- `full`: local release gate:
  - `make verify`

Static JSON validation confirms syntax only; it is not behavioral verification.
There is no dedicated Python lint/typecheck target or frontend lint script in
the current repo. Report those gaps when relevant.

## Output format

```md
Scope:
Commands run:
Pass/fail:
Warnings:
Eval docs consulted:
Unverified surface:
Next verification step:
```

## Stop conditions

- First failing command.
- Flaky or ambiguous result.
- A command would exceed approved scope or mutate local state unnecessarily.
- Required privacy/security evidence is missing.

## Failure modes

- Choosing a broad suite before a targeted check.
- Treating config syntax validation as behavioral proof.
- Hiding unrun lint/typecheck/e2e coverage.
- Continuing after a failed narrow check without re-planning.
