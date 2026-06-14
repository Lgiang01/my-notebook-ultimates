---
name: anti-drift
description: Audit current work against My Notebook anti-drift rules.
disable-model-invocation: true
---

## Purpose

Audit current work against My Notebook invariants: local-first,
private-by-default, bounded context, traceability, naming hygiene, upstream
discipline, and eval-driven execution.

## When to use

Use after planning, after implementation, before final verification, before
handoff, and after any upstream-informed change.

## Required context

- Goal and touched files.
- Changed behavior.
- Verification evidence.
- Which corresponding upstream module under
  `/home/nhattu/WorkSpace/GitHub-Repo/open-notebook` was consulted, or why none
  exists.
- Whether provider, export, auth, CORS, privacy, prompt, or traceability surfaces
  changed.

## Procedure

Check each invariant against concrete evidence:

- Does the work still follow `CLAUDE.md`?
- Did it avoid reducing the project to Gate 0-only thinking? Gate 0 is a
  foundational local-baseline milestone, not the product scope.
- Did it preserve local-first and private-by-default behavior?
- Did it avoid bulk-copying upstream?
- If mirrored behavior or module-level error recovery was touched, was the
  required upstream checkout inspected before design?
- If the local fix was unclear, was the upstream working approach ported into
  local names and privacy boundaries instead of copied wholesale?
- Did it avoid new active `open-notebook`, `open_notebook`, or `OPEN_NOTEBOOK_*`
  naming?
- Does it keep context packs explicit and bounded?
- Does it preserve privacy scanning, provider-mode checks, and export safety?
- Does generated AI output keep trace/citation expectations?
- Are tests/evals tied to the changed behavior?
- Are any destructive, broad, or local-only commands/settings being introduced?

## Allowed operations

Read-only inspection and reporting. The audit itself does not imply edits.

## Verification

Findings must map to `CLAUDE.md`, source files, settings, command output, or eval
docs. Mark uncertainty when evidence is incomplete.

## Output format

Return findings ordered by severity, then required fixes, then optional
improvements:

```md
Findings:
Required fixes:
Optional improvements:
Evidence gaps:
```

## Stop conditions

- Evidence is missing for a claimed pass/fail.
- Required upstream comparison is missing for mirrored or error-recovery work.
- Privacy/security regression is unresolved.
- The criterion being applied is not grounded in project source of truth.

## Failure modes

- Generic style review instead of invariant review.
- Checklist items without evidence.
- Ignoring local-first, provider-mode, traceability, or naming drift.
- Treating upstream as authoritative when local privacy goals conflict.
