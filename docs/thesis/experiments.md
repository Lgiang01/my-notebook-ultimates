# Experiments And Evaluation

## Objective

Track thesis experiments, evaluation criteria, observed behavior, and gaps.

## Current Status

Status: planned/partial.

The repository has test surfaces under `tests/`, plus workflow eval guidance
under `.claude/evals/`. Do not report benchmark results until they are measured
and reproducible.

## Candidate Evaluation Areas

- API startup/config/auth behavior.
- Privacy scan and export blocking/redaction.
- Prompt citation and uncertainty behavior.
- Retrieval/context-pack quality.
- Local vs external provider gating.
- Frontend workflow contract correctness.

## TODO

- Define deterministic eval cases for each implemented AI workflow.
- Add observed results with command output or test references.
- Separate theoretical metrics from measured project results.
