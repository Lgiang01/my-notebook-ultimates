# Upgraded Task Prompt Template

Use this template for new My Notebook implementation, bug-fix, workflow, or
documentation tasks that should activate multi-agent decomposition, guardrails,
anti-drift review, thesis documentation, and verification gates.

```markdown
### 📋 YÊU CẦU CÔNG VIỆC: [Tên tính năng hoặc lỗi cần xử lý]

#### 1. Mục tiêu (Goal)
- [Mô tả ngắn gọn mục tiêu cuối cùng]

#### 2. Kế hoạch Phân vai Subagents (Agent Orchestration)
- Yêu cầu Lead Agent tự động phân chia công việc cho các Subagents chuyên trách từ `.claude/README.md`.
- Ví dụ:
  - `repo-cartographer`: map code, execution path, affected files, invariants, upstream reference if needed.
  - `privacy-gatekeeper`: kiểm tra provider mode, secret handling, privacy scan, auth/CORS/export boundary.
  - `prompt-trace-specialist`: kiểm tra prompt, context builder, citation, trace metadata, AI workflow.
  - `cockpit-frontend-specialist`: xử lý Next.js cockpit, API client, UI states, privacy/provider indicators.
  - `eval-regression-specialist`: đề xuất và kiểm tra regression/eval coverage sau khi execution path rõ.
- Giao nhiệm vụ chi tiết và context tối giản cho từng Subagent để tránh tràn ngữ cảnh.
- Lead Agent tích hợp kết quả, đọc lại diff, và chịu trách nhiệm final verification.
- Khi harness hỗ trợ subagent tools, Lead Agent phải gọi subagent theo đúng protocol:
  - Single responsibility: mỗi subagent chỉ làm một việc chuyên biệt.
  - Context minimization: prompt subagent chỉ gồm file path, input contract, expected output, stop condition.
  - Tool sandboxing: subagent khảo sát/review chỉ đọc; subagent implement chỉ ghi các file đã được phân quyền.
  - Async/idle: sau khi invoke subagent chạy nền, Lead Agent không sửa file subagent đang xử lý cho tới khi nhận report.

#### 3. Ranh giới Cấu phần (Scope)
- **Backend/Database:** [Các file, thư mục, bảng cơ sở dữ liệu bị ảnh hưởng]
- **Frontend:** [Các component, API client, page ở frontend]
- **Prompts/Graphs/AI Workflow:** [Prompt templates, graph orchestration, context builders, model/provider paths nếu có]
- **Docs/Workflow:** [Tài liệu, `.claude`, eval/checklist/template nếu có]

#### 4. Quy tắc Chống trôi lệch & Bảo mật (Anti-Drift & Guardrails)
- [ ] KHÔNG sử dụng cloud providers/API keys ngoại vi nếu chưa có explicit opt-in.
- [ ] KHÔNG sử dụng mock data để che giấu lỗi thật trên giao diện sản phẩm.
- [ ] Bảo toàn toàn bộ siêu dữ liệu AI Trace phù hợp với contract hiện có: model, provider mode, source IDs, prompt/recipe/session/artifact ID.
- [ ] Không gửi private context ra external provider khi `ALLOW_EXTERNAL_PROVIDERS` chưa bật.
- [ ] Không đọc/log/commit `.env`, secrets, tokens, private paths, hoặc raw private source contents.
- [ ] Không đổi default privacy posture, public exposure, CORS, auth, credential storage, hoặc provider defaults nếu chưa được yêu cầu rõ.
- [ ] Không reintroduce active naming `open-notebook`, `open_notebook`, hoặc `OPEN_NOTEBOOK_*`.
- [ ] Không bulk-copy upstream files; chỉ port pattern có kiểm tra local naming và privacy boundary.

#### 5. Cập nhật Tài liệu Luận văn (Thesis Docs)
- Cần inspect code trước khi viết docs.
- Cần cập nhật các file: `docs/thesis/[tên-file].md` và `docs/thesis/changelog.md`.
- Nếu task ảnh hưởng AI, data processing, OCR, RAG, LLM, LangChain, LangGraph, audio/video, TTS, STT, agent workflow, retrieval, embedding, evaluation, privacy, hoặc security:
  - cập nhật tài liệu thesis tương ứng trước checkpoint;
  - nếu chưa đủ evidence, thêm TODO rõ trong `docs/thesis/changelog.md`;
  - không mô tả planned/experimental behavior như implemented.

#### 6. Cửa Kiểm định (Validation Gate)
- Lệnh chạy test backend: `uv run pytest ... -q`
- Lệnh kiểm tra startup/import khi cần: `uv run python -m compileall api my_notebook`
- Lệnh test database/migration khi cần: `uv run pytest tests/database -q`
- Lệnh test frontend: `cd frontend && npm run test`
- Lệnh build frontend: `cd frontend && npm run build`
- Lệnh release-like gate khi thay đổi cross-surface lớn: `make verify`

#### 7. Quy trình Bắt buộc
- Thực hiện theo loop:

  `Discover -> Plan -> Patch -> Verify -> Document -> Eval -> Checkpoint -> Reflect`

- Checkpoint cuối cần báo cáo:
  - files/symbols đã đổi;
  - commands đã chạy và kết quả;
  - docs thesis đã cập nhật;
  - privacy/provider/citation/trace status;
  - rủi ro còn lại hoặc phần chưa verify được.
```

## Lead Agent Operating Notes

- Prefer real subagent tools when the active harness exposes them. If no
  subagent execution tool is available, preserve the same decomposition in the
  main agent: run focused discovery/review passes using the role names from
  `.claude/README.md`, keep findings separated, and integrate them before
  patching.
- Keep subagent briefs narrow: touched files, expected artifact, stop
  conditions, and validation gate. Avoid handing a subagent broad repo context
  unless the task truly requires it.
- Do not merge or trust generated patches blindly. The Lead Agent must inspect
  the final diff against guardrails and anti-drift rules before verification and
  handoff.

## Subagent Coordination Protocol

Use these rules whenever a task prompt requests multi-agent decomposition.

### 1. Single Responsibility

Define every subagent for exactly one specialized job.

- Good: `frontend-coder` only edits UI files, `test-writer` only writes tests,
  `document-writer` only updates thesis docs.
- Bad: one subagent edits API, UI, tests, and docs in the same run.

### 2. Context Minimization

Subagent prompts must be compact and operational:

- Input: exact file paths and the smallest contract needed for the task.
- Output: expected artifact, data shape, findings format, or file changes.
- Stop condition: what should make the subagent halt and report back.

Do not copy the full main chat history into a subagent prompt.

### 3. Tool Sandboxing And Write Locks

- Discovery/review subagents such as `repo-cartographer` and `code-reviewer`
  are read-only: file reads, search, and static inspection only.
- Implementation subagents such as backend/frontend developers may write only
  the files assigned in the implementation plan.
- Lead Agent must avoid editing files currently assigned to a running write
  subagent.

### 4. Async And Idle Discipline

When subagents run as background tasks:

- Invoke independent subagents together only when their file scopes do not
  overlap.
- After invocation, Lead Agent waits for completion/error reports before
  touching the assigned files.
- Lead Agent integrates reports, reviews the final diff, runs verification, and
  owns the final handoff.

### Example Subagent Brief

```json
{
  "name": "ThesisBackendDocAgent",
  "role": "Backend Doc Writer",
  "tools": "write-enabled for docs/thesis/data-pipeline.md only",
  "prompt": "Read api/routers/notebooks.py and update docs/thesis/data-pipeline.md with the implemented notebook endpoints. Do not edit code. Mark uncertain behavior as TODO in docs/thesis/changelog.md."
}
```
