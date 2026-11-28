---
name: checkpoint
description: Emit the standard My Notebook checkpoint record.
---

# Checkpoint Skill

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
