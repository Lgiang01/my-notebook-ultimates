# Thesis Documentation

This folder is the continuous graduation-thesis documentation surface for My
Notebook. It must stay code-grounded: every implementation claim should point to
current code, configuration, tests, verified runtime behavior, or a clearly
marked uncertainty.

## Documents

- `project-overview.md`: topic, problem, scope, and product intent.
- `architecture.md`: system architecture and component boundaries.
- `data-pipeline.md`: ingestion, normalization, chunking, indexing, retrieval,
  context construction, and export pipeline.
- `model-workflow.md`: AI/ML, LangChain/LangGraph, provider mode, prompts, and
  traceability workflow.
- `experiments.md`: evaluation plans, observed results, and missing evidence.
- `privacy-security.md`: local-first privacy, auth, CORS, credential, provider,
  and export safeguards.
- `report-outline.md`: thesis-report structure.
- `changelog.md`: documentation updates and TODOs.
- `modules/`: per-module implementation notes, including Daily Digest, Evidence
  Workspace, RAG retrieval/citation, and Agentic Workflows.

## Documentation Rules

- Do not describe planned functionality as implemented.
- Mark every module status as implemented, experimental, planned, deprecated, or
  uncertain.
- When implementation changes affect AI/data/model/pipeline/privacy/security,
  update the relevant document before checkpointing.
- If evidence is missing, add a TODO to `changelog.md` with the exact file or
  runtime behavior that still needs verification.
