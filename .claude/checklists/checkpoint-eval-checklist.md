# Checkpoint Eval Checklist

Use when filling `/checkpoint`.

## Evidence

- [ ] Commands run are named exactly.
- [ ] Pass/fail is stated without softening.
- [ ] Eval docs consulted are named.
- [ ] Unverified surfaces are listed.

## Privacy/Security Review

- [ ] Privacy scan/test status is stated when relevant.
- [ ] `/anti-drift` result is summarized.
- [ ] Prompt drift result is included when prompts/graphs/context changed.
- [ ] No secrets, private paths, raw source dumps, or memory contents are included.

## Unresolved Risks

- [ ] Missing lint/typecheck/e2e coverage is recorded when relevant.
- [ ] Unrun golden tasks are listed.
- [ ] Any upstream comparison gap is listed.
- [ ] Next verification step is concrete.
