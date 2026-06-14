# My Notebook Claude Operating Model

This directory contains project-scoped Claude Code workflow assets for My Notebook.
It exists to make Jun and subagents execute the same terminal-first, agentic,
prompt-driven, eval-driven loop described in `../CLAUDE.md`.

## Supported Surfaces In Use

Evidence from the local Claude Code CLI and official docs confirms these project
surfaces:

- `.claude/settings.json` for shared project permissions.
- `.claude/settings.local.json` for local-only permissions and experiments.
- `.claude/commands/*.md` for project slash commands. Claude Code still supports
  this legacy path and treats it like skills.
- `.claude/agents/*.md` for project subagents with YAML frontmatter.

## Manual Reference Docs

These folders are tracked project guidance, but they are not assumed to be
auto-loaded by Claude Code:

- `.claude/evals/`: lightweight eval profiles and regression matrices.
- `.claude/checklists/`: operator checklists for verify and checkpoint quality.
- `.claude/templates/`: reusable prompt/report snippets, including
  `upgraded-task-prompt.md` for multi-agent task prompts and guardrail-heavy
  implementation requests.

## Required Upstream Reference

All implementation and debugging work must compare against the read-only
reference checkout when a corresponding upstream module exists:

`/home/nhattu/WorkSpace/GitHub-Repo/open-notebook`

Use it to understand the working execution path, data contracts, invariants, and
prior bug-handling strategy. If a local module fails and the local fix is not
clear, port the upstream approach into local `my_notebook` names and privacy
boundaries. Do not bulk-copy whole files or import upstream naming into active
local code.

## Surfaces Not Created

- `.claude/hooks/`: hooks are configured in settings JSON or plugins, not by
  placing arbitrary files in a project hooks folder.
- `.claude/memory/`: memory is handled by Claude Code auto memory and optional
  subagent memory scopes, not by a repo folder in this setup.
- `.mcp.json`: no project-scoped MCP server config exists here. Current MCP
  servers are user/plugin-scoped and should not be duplicated without a design
  decision.
- Project plugin: no plugin manifest or project plugin workflow exists here.

## Agent Routing

| Task type | Required agents | Optional agents | Handoff artifact | Validation gate |
| --- | --- | --- | --- | --- |
| Repo discovery, upstream comparison, execution-path mapping | `repo-cartographer` | `loop-architect` | Execution-path map with files, symbols, invariants, required upstream note | Evidence-only readout before patching |
| Backend API/router/config/auth/CORS/startup | `repo-cartographer`, `privacy-gatekeeper`, `eval-regression-specialist` | `loop-architect`, `mcp-plugin-integrator` | Route/config contract, risk list, command plan | Targeted `pytest`; add `compileall` for startup/config |
| Prompt, graph, context, provider mode, citation, traceability | `repo-cartographer`, `prompt-trace-specialist`, `privacy-gatekeeper`, `eval-regression-specialist` | `loop-architect` | Prompt/graph contract with trust boundary and trace fields | Deterministic render/shape or service tests |
| Export/privacy/reporting | `repo-cartographer`, `privacy-gatekeeper`, `eval-regression-specialist` | `prompt-trace-specialist` | Privacy/export decision table | Targeted privacy/export tests |
| Frontend cockpit/API-client/UI workflow | `repo-cartographer`, `cockpit-frontend-specialist`, `eval-regression-specialist` | `privacy-gatekeeper`, `prompt-trace-specialist` | UI contract mapped to backend state | `cd frontend && npm run test`; add build for route/component changes |
| Loop/command/checkpoint/eval workflow | `loop-architect` | `repo-cartographer`, `eval-regression-specialist`, `mcp-plugin-integrator` | Revised loop contract with stop conditions | Evidence that the loop maps to current commands/docs |
| MCP/plugin/tooling integration | `mcp-plugin-integrator`, `repo-cartographer` | `privacy-gatekeeper`, `loop-architect` | Scope memo separating user/plugin/project config | Existing-config evidence only |

Use `repo-cartographer` before non-trivial patches and module-level error fixes,
`privacy-gatekeeper` for
AI/privacy/export/provider/auth/CORS boundaries, `prompt-trace-specialist` for
prompts and graph context, `cockpit-frontend-specialist` for Next.js workflow,
and `eval-regression-specialist` for behavioral code changes.

## Loop Engineering Protocol

All project work should follow:

`Discover -> Plan -> Patch -> Verify -> Document -> Eval -> Checkpoint -> Reflect`

Use the commands in `.claude/commands/` to standardize the loop:

- `/loop`: run the full loop around a goal.
- `/verify`: choose the right verification depth.
- `/checkpoint`: report changed files, command evidence, documentation status,
  risks, and next step.
- `/context-refresh`: compress session state without losing operational truth.
- `/anti-drift`: audit work against local-first, privacy, upstream, and naming
  invariants.

## Validation Gates By Surface

- Backend/API/config: targeted `uv run pytest ... -q`; add `uv run python -m
  compileall api my_notebook` when startup/import/config paths change.
- Database/migrations: `uv run pytest tests/database -q`.
- Frontend/API client/UI: `cd frontend && npm run test`; add `cd frontend &&
  npm run build` for routes/components/contracts.
- Workflow/docs/config: JSON validation for settings, markdown/frontmatter sanity
  checks, static secret/privacy scans, and `/anti-drift`.
- Cross-surface or release-like changes: `make verify`.

There is no dedicated Python lint/typecheck target or frontend lint script in
the current repo. Report that gap when it matters instead of claiming coverage.

## Thesis Documentation Gate

For AI, data processing, OCR, RAG, LLM, LangChain, LangGraph, audio/video, TTS,
STT, agent workflow, retrieval, embedding, evaluation, privacy, or security
changes, update the relevant `docs/thesis/` file before checkpointing. If the
documentation cannot be completed, add a TODO or changelog entry with the missing
evidence. Never document planned functionality as implemented.

## MCP And Plugin Fallback

User/plugin-scoped MCPs currently observed include ECC, GitHub, Context7, Exa,
Memory, Playwright, Sequential Thinking, codegraph, semble, and agentmemory.
Project policy:

- `codegraph`, `semble`, and Context7 may accelerate local evidence gathering;
  if absent, fall back to `rg`, targeted file reads, package manifests, and local
  docs.
- GitHub, Exa, Playwright, Sequential Thinking, and ECC are optional user/plugin
  capabilities, not project requirements.
- Agent memory is user-scoped/private. Shared project settings should not write
  persistent memory, and recalled memory is never project source of truth.
- Duplicate user-level tools such as Context7 or Playwright instances are not
  project requirements. If context overhead becomes noticeable, disable duplicates
  in user/plugin config rather than adding project-level MCP config.
- Non-core user plugins such as design or AI/ML skill packs are optional. Use
  them only when the task domain needs them.
- Do not create `.mcp.json`, plugin manifests, or hook wiring without concrete
  repo need and verified Claude Code support.

## Permission Policy

Safe by default:

- read-only repo inspection;
- targeted backend tests;
- targeted frontend tests/build;
- Docker Compose config/status and local service start/stop;
- codegraph/context/search MCP tools.

Risky and should be justified:

- broad package-manager commands;
- Docker service lifecycle commands;
- persistent memory writes or user-scoped memory reads;
- plugin or MCP changes;
- long-running dev servers.

Destructive and denied in shared settings:

- `git rm`;
- `git reset --hard`;
- `git checkout -- <path>`;
- `rm -rf`;
- `sudo`;
- `docker compose down -v`;
- Docker volume deletion;
- `npm publish`.

## Git Policy

Share:

- `.claude/README.md`
- `.claude/settings.json`
- `.claude/commands/**`
- `.claude/agents/**`
- `.claude/evals/**`
- `.claude/checklists/**`
- `.claude/templates/**`

Keep local-only:

- `.claude/settings.local.json`
- `.claude/memory/**`
- `.claude/.cache/**`
- any file containing secrets, tokens, credentials, personal machine paths, or
  private source data.

Do not copy broad local permissions from `.claude/settings.local.json` into
shared docs or project settings.
