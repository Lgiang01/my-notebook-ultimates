# My Notebook Eval Pack

This folder contains manual eval guidance for agentic workflow quality. It is a
tracked reference surface, not an auto-loaded Claude Code command, agent, hook,
or plugin.

Use this sequence after `/verify` and before `/checkpoint` when the task touches
execution behavior:

`smoke -> targeted gate -> privacy/drift -> regression -> golden tasks -> checkpoint`

## Eval Profiles

| Eval | Use when | Output |
| --- | --- | --- |
| `smoke-check.md` | Startup, config, API health, or first-pass confidence | Fast pass/fail evidence and remaining unknowns |
| `quality-gate.md` | Any code/config/frontend/database change | Narrow or broad command evidence |
| `privacy-and-drift.md` | Privacy, export, provider, auth/CORS, AI boundary, traceability | Risk findings and required fixes |
| `prompt-drift.md` | `prompts/`, graph context, citation, or parser changes | Prompt contract review and sample-render note |
| `regression-matrix.md` | Selecting targeted tests | Surface-to-command mapping |
| `golden-tasks.md` | User-visible workflow confidence | Manual workflow outcome notes |

## Rules

- Prefer deterministic checks over live model calls.
- Report real gaps instead of claiming coverage.
- Do not add secrets, raw private source content, local machine paths, or memory
  dumps to eval notes.
- Paste summarized eval evidence into `/checkpoint`; do not create long logs in
  this folder unless the user asks.
