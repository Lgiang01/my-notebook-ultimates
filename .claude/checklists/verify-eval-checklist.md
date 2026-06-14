# Verify Eval Checklist

Use after `/verify` and before `/checkpoint`.

- [ ] Changed files are mapped to a surface in `.claude/evals/regression-matrix.md`.
- [ ] A smoke or targeted check ran before any broad gate.
- [ ] `make verify` ran only when cross-surface/release-level confidence was needed.
- [ ] Privacy/drift eval ran for provider, export, auth/CORS, privacy, prompt, or trace changes.
- [ ] Prompt-drift eval ran for `prompts/`, graphs, context builders, parser, or citation changes.
- [ ] Golden task relevance was considered and recorded.
- [ ] Known gaps were stated: lint/typecheck/e2e/prompt manual coverage as applicable.
- [ ] First failing command stopped further broadening and triggered re-plan.
