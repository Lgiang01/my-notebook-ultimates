# Gate 0 - Local Runnable Baseline Plan

## 1. Capability

Sau khi Gate 0 hoàn thành, `my-notebook` phải chuyển từ skeleton thành một ứng dụng local-first chạy được trên máy cá nhân: backend FastAPI boot thật, SurrealDB chạy bằng Docker với volume local, frontend Next.js boot được, `/health` xác nhận API sống, cấu hình bảo mật tối thiểu được kiểm tra lúc startup, và mọi naming nội bộ dùng `my-notebook`, `my_notebook`, `MY_NOTEBOOK_*`.

Gate này không nhằm tạo trải nghiệm sản phẩm hoàn chỉnh. Mục tiêu là dựng nền kỹ thuật đủ chắc để các bước sau như Privacy Quality Gate, source ingest, notebook workspace, search/ask, Inbox, Context Pack, Recipe và Export có thể phát triển trên một baseline chạy được.

## 2. Why This Comes First

Tài liệu sản phẩm đã đặt nguyên tắc rõ: không bắt đầu bằng UI đẹp hoặc agent phức tạp. Trình tự đúng là chứng minh local deployment, database, backend, frontend, security boundary và verification trước. Nếu nền local chưa chạy được, mọi thiết kế Inbox, Recipe, Export hoặc RAG đều chỉ là mock.

Repo tham khảo upstream đã có nhiều surface quan trọng: FastAPI routers/services, SurrealDB migrations, auth middleware, model/provider settings, source/note/notebook workflows, search, transformations và frontend Next.js. Gate 0 nên tận dụng cấu trúc đã được kiểm chứng, nhưng đổi identity, env policy và privacy defaults sang chuẩn riêng của `my-notebook`.

## 3. Fixed Constraints

- Product identity dùng `My Notebook` cho display name.
- Slug/repo naming dùng `my-notebook`.
- Python package và database namespace dùng `my_notebook`.
- Environment variables riêng của app dùng prefix `MY_NOTEBOOK_*`.
- Không thêm lại naming cũ vào file, folder, docs, env, Docker service hoặc package metadata.
- Không commit `.env`, local database volume, uploaded files, generated exports hoặc model cache.
- SurrealDB và Ollama chỉ bind localhost trong baseline.
- External model/provider không được là dependency của Gate 0.
- `MY_NOTEBOOK_ENCRYPTION_KEY` phải được kiểm tra lúc startup.
- Password protection phải rõ hành vi khi app vượt khỏi localhost.
- Gate 0 chỉ tạo baseline chạy được, chưa làm full Notebook workflow, RAG, Inbox, Recipe hay Export.

## 4. Non-Goals

- Chưa build UI cockpit hoàn chỉnh.
- Chưa implement source ingestion thật.
- Chưa implement vector search hoặc citation pipeline.
- Chưa implement chat/ask với local model.
- Chưa port toàn bộ feature từ repo tham khảo trong một lần.
- Chưa hỗ trợ multi-user SaaS, billing, public sharing hoặc cloud sync.
- Chưa tối ưu Docker production image.
- Chưa làm E2E đầy đủ cho user journey cuối cùng.

## 5. Implementation Strategy

### 5.1. Strategy A - Port Baseline Selectively

Dùng repo tham khảo upstream như reference implementation, nhưng chỉ port phần nền:

- Python project metadata.
- Config/env loading.
- FastAPI app bootstrap.
- Auth/password middleware.
- Error handling.
- CORS handling.
- SurrealDB connection layer.
- Migration runner.
- Docker Compose local services.
- Minimal frontend boot.

Không port hàng loạt business features trong Gate 0. Cách này giảm rủi ro rename nửa vời, dependency nặng không cần thiết, và migration logic chưa được kiểm soát.

### 5.2. Strategy B - Keep Skeleton, Build Thin Baseline

Giữ skeleton hiện tại và thêm từng lớp tối thiểu:

- Backend có health/readiness.
- Database có connection probe.
- Frontend có shell page và health indicator.
- Docker Compose có service chạy riêng.
- Verification chạy được bằng command rõ.

Đây là hướng nên chọn cho Gate 0 vì scope nhỏ, dễ review, dễ rollback và phù hợp với nguyên tắc local-first.

## 6. Target Architecture At End Of Gate 0

```text
[Browser]
  |
  v
[Next.js Frontend - localhost:3000]
  |
  v
[FastAPI Backend - localhost:5055]
  |
  +--> [Config Loader]
  +--> [Password/Auth Middleware]
  +--> [CORS Policy]
  +--> [Health/Readiness Routes]
  +--> [SurrealDB Client]
  +--> [Migration Runner]
  |
  v
[SurrealDB - 127.0.0.1:8000]

[Optional Ollama - 127.0.0.1:11434]
```

## 7. Work Breakdown

### Phase 0 - Reference Audit And Baseline Decisions

Goal: biết chính xác phần nào từ upstream được port, phần nào bỏ lại.

Reference audit decision:

- Upstream repository: `https://github.com/lfnovo/open-notebook`
- Pinned upstream SHA: `327d766e2ad2c86afe39eca5473b1441c6b2d749`
- Reviewed upstream baseline files:
  - `pyproject.toml`
  - `run_api.py`
  - `api/main.py`
  - `api/auth.py`
  - `docker-compose.yml`
  - `open_notebook/database`
  - `frontend/package.json`
- Gate 0 copies architecture and workflow patterns only, not full business features.
- Gate 0 creates a minimal `schema_migrations` baseline and defers full notebook/source/note/vector migrations until the source/search milestone.

Tasks:

- Pin commit SHA của repo tham khảo trong planning note hoặc implementation PR.
- Liệt kê file nền cần học theo: `pyproject.toml`, `.env.example`, `Makefile`, `docker-compose.yml`, `api/main.py`, auth middleware, database migration manager, frontend package config.
- Xác định danh sách dependency tối thiểu cho Gate 0.
- Xác định phần nào chỉ copy pattern, phần nào copy code.
- Nếu copy code đáng kể từ repo tham khảo, giữ license attribution phù hợp trong repo.

Deliverables:

- Ghi rõ reference SHA trong PR description.
- Có checklist file source-reference đã review.

Acceptance:

- Không có quyết định port mơ hồ kiểu "copy toàn bộ rồi sửa sau".
- Không kéo business features ngoài Gate 0.

### Phase 1 - Python Project And Backend Boot

Goal: backend FastAPI chạy thật bằng dependency manager chuẩn.

Files likely touched:

- `pyproject.toml`
- `uv.lock`
- `run_api.py`
- `api/main.py`
- `api/auth.py`
- `api/config.py` hoặc `my_notebook/config.py`
- `my_notebook/exceptions.py`
- `my_notebook/utils/encryption.py`

Tasks:

- Tạo `pyproject.toml` với package name `my-notebook`.
- Cấu hình package-dir cho `my_notebook`.
- Thêm dependency tối thiểu: FastAPI, Uvicorn, Pydantic, python-dotenv, Loguru, SurrealDB client, HTTPX nếu cần.
- Tạo `run_api.py` để chạy `uvicorn api.main:app` trên port `5055`.
- Nâng `api/main.py` từ placeholder thành app bootstrap có lifespan.
- Thêm `/health` trả trạng thái API.
- Thêm `/ready` hoặc health detail để kiểm tra config/database sau khi DB layer có sẵn.
- Chuẩn hóa response lỗi cơ bản.
- Không để exception leak secret/env value.

Acceptance:

- `uv sync` chạy được.
- `uv run python -m compileall api my_notebook` pass.
- `uv run python run_api.py` boot được nếu DB chưa bật, hoặc fail rõ nếu readiness yêu cầu DB.
- `GET /health` trả `{"status": "ok"}`.

### Phase 2 - Config And Environment Policy

Goal: mọi config quan trọng có source rõ, tên mới, default an toàn.

Files likely touched:

- `.env.example`
- `my_notebook/config.py`
- `api/main.py`
- `README.md`
- `docs/7-DEVELOPMENT/README.md`

Tasks:

- Định nghĩa settings bằng Pydantic hoặc dataclass rõ ràng.
- Env bắt buộc: `MY_NOTEBOOK_ENCRYPTION_KEY`.
- Env database: `SURREAL_URL`, `SURREAL_USER`, `SURREAL_PASSWORD`, `SURREAL_NAMESPACE`, `SURREAL_DATABASE`.
- Default namespace/database là `my_notebook`.
- Env provider mode mặc định là `local`.
- External provider disabled nếu không có explicit opt-in.
- CORS default phục vụ local development, ghi rõ warning nếu wildcard được bật.
- Password env `MY_NOTEBOOK_PASSWORD` có behavior rõ: optional khi localhost, required khi bind ngoài localhost.

Acceptance:

- `.env.example` không chứa secret thật.
- Startup log cảnh báo rõ nếu encryption key còn giá trị placeholder.
- Không có env prefix cũ trong repo.
- `rg` scan không tìm thấy naming cũ.

### Phase 3 - SurrealDB Local Baseline

Goal: database local chạy được, có connection probe, có đường migration tối thiểu.

Files likely touched:

- `docker-compose.yml`
- `my_notebook/database/repository.py`
- `my_notebook/database/async_migrate.py`
- `my_notebook/database/migrations/*.surrealql`
- `README.md`

Tasks:

- Cấu hình `surrealdb` bind `127.0.0.1:8000:8000`.
- Volume local dùng `/surreal_data/` và đã nằm trong `.gitignore`.
- Tạo database client dùng env config.
- Tạo migration manager tối thiểu:
  - đọc migration files theo thứ tự;
  - lưu current schema version;
  - chạy idempotent hoặc fail rõ nếu migration lỗi.
- Port migration nền cần thiết từ upstream nếu thực sự cần cho baseline.
- Nếu chưa port schema full, tạo migration số 1 tối thiểu cho metadata version.

Acceptance:

- `docker compose config` pass.
- `docker compose up -d surrealdb` chạy được.
- API readiness có thể connect DB khi SurrealDB đang chạy.
- SurrealDB không bind public interface.

### Phase 4 - Auth, Password And CORS Baseline

Goal: app có security baseline trước khi thêm dữ liệu cá nhân.

Files likely touched:

- `api/auth.py`
- `api/main.py`
- `my_notebook/config.py`
- `tests/api/`

Tasks:

- Thêm middleware password đơn giản.
- Exclude route công khai: `/`, `/health`, `/docs`, `/openapi.json`, `/api/config` nếu cần.
- Dùng header hoặc bearer token thống nhất cho API protected routes.
- CORS cho localhost frontend mặc định.
- Nếu `CORS_ORIGINS=*`, log warning rõ.
- Không log password, key, token.

Acceptance:

- Route public truy cập được không auth.
- Route protected trả `401` khi thiếu password nếu password bật.
- CORS error response vẫn có header phù hợp cho frontend.
- Unit tests cho auth middleware tối thiểu pass.

### Phase 5 - Frontend Boot Baseline

Goal: `frontend/` là Next.js app thật, có shell đơn giản và gọi được backend health.

Files likely touched:

- `frontend/package.json`
- `frontend/next.config.ts`
- `frontend/tsconfig.json`
- `frontend/src/app/layout.tsx`
- `frontend/src/app/page.tsx`
- `frontend/src/app/(dashboard)/layout.tsx`
- `frontend/src/app/(dashboard)/page.tsx`
- `frontend/src/lib/api/health.ts`
- `frontend/src/proxy.ts` hoặc config proxy tương đương

Tasks:

- Khởi tạo Next.js + TypeScript + React.
- Thêm script: `dev`, `build`, `lint`, `test` nếu test setup có sẵn.
- Tạo dashboard shell tối thiểu.
- Tạo API client gọi `/health`.
- Hiển thị trạng thái backend: online/offline/loading.
- Không làm layout phức tạp, không card-heavy marketing page.
- Không thêm full shadcn/lucide nếu chưa dùng thật.

Acceptance:

- `cd frontend && npm install` chạy được.
- `npm run build` pass hoặc có lý do kỹ thuật rõ nếu build chưa được trong Gate 0.
- Frontend chạy `localhost:3000`.
- Trang đầu không blank.
- Health indicator gọi được backend local.

### Phase 6 - Makefile And Local Runbook

Goal: developer có lệnh chạy rõ, setup không phụ thuộc trí nhớ.

Files likely touched:

- `Makefile`
- `README.md`
- `docs/plan/gate-0-local-runnable-baseline.md`
- `.env.example`

Tasks:

- Thêm lệnh:
  - `make database`
  - `make api`
  - `make frontend`
  - `make start-all`
  - `make stop-all`
  - `make status`
  - `make verify`
- README có quick start:
  - copy env;
  - set encryption key;
  - start DB;
  - start API;
  - start frontend;
  - hit health URL.
- Ghi vị trí backup local:
  - `/surreal_data/`
  - `/notebook_data/`
  - `/ollama_models/`

Acceptance:

- Một developer mới có thể chạy local baseline theo README.
- Không cần biết lịch sử repo tham khảo để chạy app.

### Phase 7 - Verification And Review

Goal: Gate 0 có tiêu chí pass/fail rõ ràng.

Commands:

```bash
uv sync
uv run python -m compileall api my_notebook
uv run python run_api.py
curl http://localhost:5055/health
docker compose config
docker compose up -d surrealdb
cd frontend && npm install
cd frontend && npm run build
```

Optional commands:

```bash
uv run pytest
cd frontend && npm run lint
cd frontend && npm run test
```

Acceptance:

- Tất cả command bắt buộc pass hoặc có issue rõ được tạo.
- `git diff` không chứa secret.
- `rg -n -i "old project naming patterns"` không có kết quả.
- `docker ps` không cho thấy DB/model bind public ngoài ý muốn.

## 8. Data And State Contracts

### Environment

```text
MY_NOTEBOOK_ENCRYPTION_KEY=required
MY_NOTEBOOK_PASSWORD=optional-local-required-lan
MY_NOTEBOOK_PROVIDER_MODE=local
SURREAL_URL=ws://localhost:8000/rpc
SURREAL_USER=root
SURREAL_PASSWORD=root
SURREAL_NAMESPACE=my_notebook
SURREAL_DATABASE=my_notebook
OLLAMA_BASE_URL=http://localhost:11434
```

### API

Minimum public endpoints:

```text
GET /health
GET /ready
GET /api/config
```

Minimum protected endpoint for auth test:

```text
GET /api/privacy/status
```

### Database

Minimum persisted records:

```text
schema_migrations
  version
  applied_at
  checksum
```

Gate 0 does not require full notebook/source/note schema unless porting the upstream migrations is low-risk and verified.

## 9. Testing Strategy

### Unit Tests

- Config parsing.
- Placeholder secret detection.
- CORS origin parsing.
- Password middleware.
- Health response shape.

### Integration Tests

- API app boots with test settings.
- Readiness handles DB unavailable with safe error.
- Readiness reports DB available when SurrealDB is running.
- Migration manager orders files correctly.

### Frontend Tests

- Dashboard shell renders.
- Health client handles success.
- Health client handles backend offline.

### Manual Smoke Test

1. Copy `.env.example` to `.env`.
2. Change `MY_NOTEBOOK_ENCRYPTION_KEY`.
3. Start SurrealDB.
4. Start API.
5. Start frontend.
6. Open frontend.
7. Confirm API health online.
8. Stop DB.
9. Confirm readiness reports DB unavailable without leaking secrets.

## 10. Risk Register

| Risk | Impact | Mitigation |
|---|---|---|
| Copying too much from upstream at once | Large blast radius, naming drift, hard-to-review diff | Port baseline files only, keep feature ports separate |
| Env prefix mismatch | Runtime bugs and privacy policy confusion | Add `rg` scan and config tests |
| SurrealDB exposed beyond localhost | Local data leakage risk | Bind `127.0.0.1`, document LAN mode separately |
| CORS wildcard leaks error bodies | Browser-visible private errors | Restrict default origins, mirror safe error headers |
| Encryption key missing or placeholder | Credentials cannot be safely stored | Startup warning or fail-fast depending route |
| Frontend dependency mismatch | Build failures before product work starts | Start with minimal Next.js dependencies |
| Migration copied without schema context | DB corruption or startup failure | Start with schema version migration, port full schema later |
| Docker volume committed accidentally | Private data committed | `.gitignore`, pre-push review checklist |

## 11. Definition Of Done

Gate 0 is done when:

- Backend runs locally through `uv`.
- Frontend runs locally through npm.
- SurrealDB runs locally through Docker Compose.
- `/health` works without database.
- `/ready` or equivalent verifies database status.
- `MY_NOTEBOOK_ENCRYPTION_KEY` is checked at startup.
- External provider mode is not enabled by default.
- CORS/password behavior is documented.
- README quick start works from a fresh clone.
- Verification command list is updated with actual pass/fail output in the PR.
- No old project naming remains in repo text or paths.

## 12. Suggested PR Shape

Branch:

```text
feat/gate-0-local-baseline
```

Commit style:

```text
feat: add local runnable baseline
```

PR title:

```text
feat: add Gate 0 local runnable baseline
```

PR summary should include:

- What was ported from upstream patterns.
- What was intentionally not ported.
- How to run locally.
- Verification results.
- Known limitations.
- Follow-up tasks.

## 13. Follow-Up Sequence After Gate 0

1. Minimal Privacy Quality Gate.
2. Notebook, source and note domain schema.
3. Source ingest for text/markdown first.
4. Search baseline with text search before vector search.
5. Local model adapter for Ollama/LM Studio.
6. Ask/search answers with citation references.
7. Inbox and triage status.
8. Context Pack.
9. Recipe system.
10. Markdown/JSON export.

## 14. Open Questions

- Should API startup fail hard when `MY_NOTEBOOK_ENCRYPTION_KEY` is missing, or warn until credential storage is used? Decision for Gate 0: boot locally with a clear warning, and keep credential storage disabled until the key is replaced.
- Should Gate 0 include a worker process, or defer background jobs until source ingest? Decision for Gate 0: defer workers until source ingest.
- Should the full upstream migration set be ported now, or should Gate 0 start with only schema versioning? Decision for Gate 0: start with only schema versioning.
- Should frontend use the full UI stack immediately, or wait until cockpit implementation starts? Decision for Gate 0: use a minimal Next.js health shell and defer the full cockpit UI stack.
- Should Docker Compose include Ollama profile in Gate 0, or document it as optional for the next milestone? Decision for Gate 0: keep the optional Ollama profile documented but do not make it a dependency.
- What is the minimum supported Node version for this repo? Decision for Gate 0: Node.js `>=20.9.0`, matching the current Next.js baseline.
- Should `develop` remain the active integration branch, or should Gate 0 work merge directly into `main`?

## 15. Handoff

This plan is ready for implementation after one architecture decision: choose whether Gate 0 ports full upstream migrations now or only creates a minimal schema migration baseline.

Recommended implementation lane:

1. Start with backend/config/database because they define trust boundaries.
2. Add frontend only after `/health` and `/ready` are stable.
3. Run verification after every phase.
4. Keep each PR small enough that naming and security review are practical.
