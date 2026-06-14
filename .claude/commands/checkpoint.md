---
name: checkpoint
description: Emit the standard My Notebook checkpoint record.
disable-model-invocation: true
---

## Purpose

Emit a compact, auditable record of the current work state.

## When to use

Use after architecture discovery, after the first passing targeted check, before
broad refactors, before security/config/deployment changes, after subagent
integration, and before final handoff.

## Required context

- Goal and current phase.
- Files read and changed.
- Commands run and results.
- Thesis documentation status for AI/data/model/pipeline/privacy/security changes.
- Eval docs/checklists consulted.
- Privacy/security review status.
- Required upstream/reference status for mirrored work and module-level errors.
- Unresolved risks and next verification step.

## Procedure

Populate the checkpoint from concrete evidence only. Do not hide failed checks,
skip unverified surfaces, or reinterpret unresolved questions as decisions.

## Allowed operations

Summarization only. Do not edit files, change settings, start services, or run
new commands as part of the checkpoint unless the user explicitly asks.

## Verification

Confirm every claimed pass/fail maps to an actual command result or explicit
manual eval note. Use `.claude/checklists/checkpoint-eval-checklist.md` for the
quality bar.

## Output format

Use this exact structure:

```md
## Checkpoint

Goal:

Changed files:

Commands run:

Evidence:

Privacy/security review:

Thesis documentation:

Upstream/reference check:

Unresolved risks:

Next step:
```

## Stop conditions

- Changed surface is unclear.
- Verification evidence is missing or contradictory.
- Privacy/security/provider/export impact is unresolved.
- A failed check has not been reported.

## Failure modes

- Softening or omitting failed checks.
- Reporting broad confidence from narrow evidence.
- Missing the next verification step.
- Omitting upstream/reference status when mirrored behavior or module-level error
  recovery was touched.
