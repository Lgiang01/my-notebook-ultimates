---
name: context-refresh
description: Refresh working context without losing decisions, evidence, or risks.
disable-model-invocation: true
---

## Purpose

Compress session state without losing decisions, command evidence, risks, or the
next smallest action.

## When to use

Use under context-window pressure, before handoff, after a long-running loop,
after multiple subagent results, or before switching surfaces.

## Required context

- Current user goal and phase.
- Decisions made and why.
- Files read and changed.
- Commands run and results.
- Subagent findings.
- Open questions, uncertainties, and risks.
- Next smallest action.

## Procedure

Summarize only evidence already present in the session:

1. User goal and current phase.
2. Decisions made and why.
3. Files read.
4. Files changed.
5. Commands run and results.
6. Subagent findings, if any.
7. Open questions and uncertainties.
8. Remaining risks.
9. Next smallest action.

Do not reinterpret unresolved questions as decisions.

## Allowed operations

Summarization from session evidence only. Do not make new design decisions, run
commands, edit files, or add private data.

## Verification

Check that decisions, command results, changed files, and risks match the session
record. If evidence is missing, say so.

## Output format

Use the numbered 1-9 structure from `Procedure`. Keep it concise.

## Stop conditions

- Current goal or phase cannot be identified.
- A claimed result lacks evidence.
- Sensitive content would be exposed.

## Failure modes

- Dropping risks or failed checks.
- Inventing rationale.
- Leaking secrets, private paths, source contents, or raw local data.
- Producing a long source dump instead of a compact operational summary.
