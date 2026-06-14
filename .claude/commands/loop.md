---
name: loop
description: Run the My Notebook loop protocol for a goal.
disable-model-invocation: true
---

## Purpose

Run the full My Notebook execution loop for one goal:

`Discover -> Plan -> Patch -> Verify -> Document -> Eval -> Checkpoint -> Reflect`

Goal:

`$ARGUMENTS`

## When to use

Use this command for multi-step implementation, bug fixes, refactors, config
changes, prompt/workflow changes, or any task that needs command evidence before
handoff.

## Required context

- User goal and expected output.
- Touched surface: backend, database, frontend, prompts/graphs, privacy/export,
  `.claude`, docs, or multi-surface.
- Source-of-truth docs: `CLAUDE.md`, nearest README/doc, command/test files, and
  required upstream reference evidence from
  `/home/nhattu/WorkSpace/GitHub-Repo/open-notebook` when building or debugging
  a surface with a corresponding upstream module.
- Privacy, security, naming, provider-mode, and verification constraints.
- Rollback condition and next smallest verification target.

## Procedure

1. Discover
   - Read source-of-truth docs and touched execution paths.
   - Identify files, symbols, tests, commands, and corresponding upstream modules.
   - For module-level errors, inspect the upstream module before designing the fix.
   - Mark uncertainty explicitly.
2. Plan
   - State the smallest coherent patch.
   - Name privacy, security, naming, upstream, and verification constraints.
   - Name rollback conditions.
3. Patch
   - Edit only the declared surface.
   - Keep changes reversible and scoped.
4. Verify
   - Run the fastest relevant command first.
   - Widen only when targeted checks pass or risk requires it.
5. Document
   - If AI, data, model, pipeline, privacy, or security behavior changed, update
     the corresponding file under `docs/thesis/`.
   - If documentation cannot be completed, add a TODO or changelog entry with
     missing evidence.
6. Eval
   - Evaluate behavior, privacy posture, traceability, citations, and anti-drift.
   - Prefer deterministic tests over live model calls.
7. Checkpoint
   - Report changed files, command evidence, unresolved risks, and next
     verification step.
   - Include thesis documentation status.
8. Reflect
   - Update durable docs only if repo behavior or workflow contract changed.

## Allowed operations

- Read repo files and source-of-truth docs.
- Inspect `/home/nhattu/WorkSpace/GitHub-Repo/open-notebook` as mandatory
  read-only evidence for corresponding modules.
- Run targeted local verification commands allowed by project settings.
- Edit only the planned files.
- Use `.claude/evals/` and `.claude/checklists/` as passive guidance.

Do not run destructive commands. Ask before changing privacy posture, secrets,
external providers, public exposure, local machine configuration, or `.claude`
permission breadth.

## Verification

Use `/verify` with the narrowest matching scope. If the touched surface spans
backend, frontend, prompts, privacy, or workflow docs, consult the relevant
manual eval docs under `.claude/evals/` before checkpointing.

## Output format

```md
Goal:
Touched files/symbols:
Plan:
Commands run:
Results:
Eval/anti-drift:
Unresolved risks:
Next step:
```

## Stop conditions

- Source of truth or touched execution path cannot be identified.
- Required upstream checkout or corresponding upstream module cannot be inspected
  for mirrored/error-recovery work.
- A narrow verification command fails.
- Privacy/security/provider/export impact is unclear.
- The task requires destructive commands, external publication, credential
  changes, or public service exposure without explicit approval.

## Failure modes

- Treating Gate 0 as the whole product scope.
- Skipping required upstream inspection for mirrored behavior or module-level
  error recovery.
- Bulk-copying upstream files instead of porting the working approach into local
  names and privacy boundaries.
- Broadening verification before targeted checks.
- Skipping `docs/thesis/` updates for thesis-relevant behavior changes.
- Editing outside the declared surface.
- Introducing active `open-notebook`, `open_notebook`, or `OPEN_NOTEBOOK_*`
  naming.
