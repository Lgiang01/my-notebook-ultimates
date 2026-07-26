# Thesis Documentation

This folder is the continuous graduation-thesis documentation surface for My
Notebook. It must stay code-grounded: every implementation claim should point to
current code, configuration, tests, verified runtime behavior, or a clearly
marked uncertainty.

## Documents

- `00-ai-foundation-for-my-notebook.md`: AI basics, Stack definitions, and End-to-End Case Study.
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
- `usecases-dataflows.md`: system use cases, actors, detailed flows, and data flow diagrams (DFD).
- `changelog.md`: documentation updates and TODOs.
- `modules/`: per-module implementation notes, including Daily Digest, Evidence
  Workspace, RAG retrieval/citation, Agentic Workflows, and Multi-Agent System.

## Documentation Rules

- Do not describe planned functionality as implemented.
- Mark every module status as implemented, experimental, planned, deprecated, or
  uncertain.
- When implementation changes affect AI/data/model/pipeline/privacy/security,
  update the relevant document before checkpointing.
- If evidence is missing, add a TODO to `changelog.md` with the exact file or
  runtime behavior that still needs verification.

## Recommended Reading Order

For thesis committee members and non-AI-specialist reviewers:

1. **`00-ai-foundation-for-my-notebook.md`** — Start here. AI concepts, technology stack, and end-to-end case study.
2. **`project-overview.md`** — System scope, layered architecture, implementation status table.
3. **`usecases-dataflows.md`** — All use cases, actors, DFD diagrams, and failure handling.
4. **`data-pipeline.md`** — Ingestion, chunking, embedding, and data lifecycle.
5. **`modules/rag-retrieval-citation.md`** — RAG retrieval pipeline and citation validation.
6. **`model-workflow.md`** — LangChain/LangGraph roles, model call flow, prompt management.
7. **`modules/agentic-workflows.md`** — LangGraph workflows, state management, SurrealDB checkpointer.
8. **`modules/multi-agent-system.md`** — Multi-agent Researcher/Critic/Writer architecture.
9. **`privacy-security.md`** — Local-first privacy design, auth, credential encryption, export safeguards.
10. **`experiments.md`** — Evaluation plans and known gaps.
