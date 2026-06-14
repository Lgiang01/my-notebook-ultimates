# Thesis Documentation Changelog

## 2026-06-14

- Viết lại các tài liệu luận văn theo hướng phản biện kỹ thuật và phân biệt rõ hiện trạng triển khai với lộ trình cần bổ sung:
  - `docs/thesis/project-overview.md` và `docs/thesis/architecture.md`: Bổ sung phân tích nút thắt tài nguyên local, tranh chấp RAM/VRAM giữa SurrealDB và Ollama, nhu cầu hàng đợi suy luận và giới hạn concurrency cho tác vụ AI.
  - `docs/thesis/data-pipeline.md` và `docs/thesis/modules/rag-retrieval-citation.md`: Chỉnh lại mô tả ingestion/RAG theo code hiện tại; bổ sung thiết kế token-aware chunking, metadata trang/timestamp cho sách, video, YouTube/audio và yêu cầu hậu kiểm citation.
  - `docs/thesis/model-workflow.md` và `docs/thesis/modules/agentic-workflows.md`: Bổ sung quản lý vòng đời state, state pruning, parser fallback/self-correction cho local LLM; sửa mô tả Ask Graph từ ReAct loop sang plan-search-synthesize.
  - `docs/thesis/modules/evidence-workspace.md`: Bổ sung phân tích Polling HTTP 1 giây so với WebSocket/SSE trong bối cảnh localhost.
  - `docs/thesis/modules/daily-digest.md`: Điều chỉnh ngôn ngữ trạng thái E2E và bảo mật để tránh khẳng định tuyệt đối khi chưa có bộ đánh giá định lượng.
  - `docs/thesis/privacy-security.md`: Làm rõ Fernet dùng IV ngẫu nhiên nên cùng plaintext vẫn sinh ciphertext khác nhau; chỉnh lại diễn giải `compare_digest` và regex scanner cho chính xác hơn.
  - `docs/thesis/experiments.md`: Viết lại thành chương Đánh giá hệ thống với golden dataset 30-50 câu hỏi, kịch bản kháng ảo giác, độ chính xác citation và chỉ số hiệu năng local.

- Bổ sung tài liệu luận văn cho hai mảng còn thiếu:
  - `docs/thesis/modules/rag-retrieval-citation.md`: Đặc tả RAG backend gồm notebook chat/ask API, Ask Graph, vector search, ContextBuilder, citation handling và các hạn chế hybrid retrieval hiện tại.
  - `docs/thesis/modules/agentic-workflows.md`: Đặc tả các workflow LangGraph gồm Source Graph, Transformation Graph, Personal Agent Graph, Ask Graph, Chat/Source Chat Graph, model discovery/provisioning và ranh giới bảo mật local-first.
- Cập nhật `docs/thesis/README.md` và `docs/thesis/modules/README.md` để đưa hai tài liệu mới vào chỉ mục module.

## 2026-06-13

- Cập nhật toàn diện tài liệu luận văn tốt nghiệp bằng Tiếng Việt 100%, bám sát thiết kế cục bộ (100% Local AI) và các sửa đổi an toàn đợt 2:
  - `docs/thesis/project-overview.md`: Khái quát hóa bài toán AI Personal Knowledge Cockpit bảo mật dữ liệu riêng cục bộ và phạm vi các cấu phần phần mềm.
  - `docs/thesis/architecture.md`: Đặc tả hệ thống 3 lớp Next.js/FastAPI/SurrealDB, ranh giới an toàn AI (Ollama), và cơ chế Connection Pooling thread-safe mới có lock concurrency.
  - `docs/thesis/data-pipeline.md`: Tài liệu hóa luồng dữ liệu chi tiết từ Inbox Triage, content_core text extraction, local chunking & vectorization (via Ollama & surreal_commands background queue), Semantic Hybrid Search trong SurrealDB, và AnyIO-based safe file export.
  - `docs/thesis/model-workflow.md`: Tài liệu hóa đồ thị AI agents qua LangGraph (personal_agent, transform_graph, ask_graph), model manager local validation, dynamic prompt templates, citations, và RecipeRun trace metadata.
  - `docs/thesis/privacy-security.md`: Phân tích chi tiết các chốt chặn an toàn gồm allow_external_providers = False, Clipper token auth timing-attack safe, CORS, Privacy Gate regex scanner, và encryption key AES.

- Sửa đổi unit test `tests/api/test_privacy_scan.py` và `tests/api/test_recipe_privacy_gate.py` tương thích cấu hình local-only mới. Chạy pytest đạt 62/62 tests passed.

- Hoàn thiện Daily Digest local-first end-to-end:
  - `api/digest_service.py`: Tích hợp chốt chặn `check_privacy_gate` kiểm duyệt nhạy cảm trước khi gửi LLM; thêm hàm `get_daily_summary` thống kê hoạt động thật.
  - `api/routers/digest.py`: Chuẩn hóa API error responses (HTTP 400/403/422); thêm endpoint `/summary` trả về thống kê hoạt động trong ngày.
  - `frontend/src/lib/api/digest.ts`: Loại bỏ hoàn toàn mock data trong `fetchLatestDigest`, `generateNewDigest` và `fetchDailySummary`.
  - `frontend/src/app/page.tsx`: Cập nhật UI cockpit hiển thị real-time các trạng thái (chưa có digest, đang tạo, tạo thành công, lỗi, bị chặn bảo mật) và lấy thống kê thật.
  - `docs/thesis/modules/daily-digest.md`: Tạo mới tài liệu đặc tả phân hệ Daily Digest.
  - `tests/api/test_p2_features.py`: Bổ sung 3 unit tests cho các trạng thái lỗi digest và endpoint summary. Chạy 8/8 tests pass.

- Sửa các phát hiện review Daily Digest:
  - `api/digest_service.py`: Ghi `digest_log` cho cả failure path (Privacy Gate, lỗi LLM/cấu hình), che mờ nội dung lỗi nhạy cảm trước khi lưu, đánh dấu ghi chú bằng `origin = 'daily_digest'`, và tách nhỏ luồng sinh digest thành các helper dễ kiểm thử hơn.
  - `my_notebook/database/migrations/018_add_digest_trace_metadata.surrealql`: Bổ sung metadata trace cho note và các trường `status/error_type/error_message/provider_mode` cho `digest_log`.
  - `frontend/src/app/page.tsx`: Thêm trạng thái lỗi riêng cho Daily Summary để dashboard không còn spinner vô hạn khi API summary lỗi.
  - `frontend/src/lib/api/digest.ts`: Dọn mock digest dư thừa.
  - `tests/api/test_review_findings.py`: Bổ sung regression tests cho failure logging và truy vấn latest digest theo `origin`.
  
## 2026-06-13 (Tiếp tục)

- Hoàn thiện phân hệ Sổ tay Chứng cứ (Evidence Workspace v1) local-first end-to-end:
  - `api/routers/notebooks.py`: Triển khai 6 endpoints API phục vụ danh sách, chi tiết sổ tay và lazy load nội dung chi tiết của nguồn/ghi chú.
  - `frontend/src/lib/api/context-packs.ts`: Loại bỏ hoàn toàn mock data trong `listNotebooks` và `getNotebookData`; tích hợp helper endpoints `getSourceDetail` và `getNoteDetail` cho tải trễ dữ liệu.
  - `frontend/src/components/Workspace3Cols.tsx`: Tích hợp checkbox chọn nhiều bằng chứng, lazy loading chi tiết nguồn/ghi chú khi xem, tab Studio & Export điều phối tạo Context Pack thật, chạy Recipe AI thật với cơ chế Polling, hiển thị Trace Metadata và liên kết luồng Export an toàn.
  - `tests/api/test_notebooks.py`: Viết 7 unit tests kiểm thử toàn diện các endpoints trong router notebooks. Chạy passed 100%.
  - `docs/thesis/modules/evidence-workspace.md`: Tạo mới tài liệu đặc tả chi tiết phân hệ Evidence Workspace v1.
  - Cập nhật tài liệu luận văn: Cập nhật `data-pipeline.md`, `model-workflow.md`, `privacy-security.md` tương thích các thay đổi về luồng dữ liệu, trace metadata và chốt chặn bảo mật của phân hệ Sổ tay Chứng cứ.
  - Khắc phục các phát hiện review phân hệ Sổ tay Chứng cứ (Evidence Workspace):
    * `api/routers/notebooks.py`: Chặn rò rỉ dữ liệu lỗi thô ở các endpoint ghi note, chat và ask khi ném lỗi 500 (trả về các thông báo lỗi chung, ghi log chi tiết lỗi hệ thống).
    * `frontend/src/components/Workspace3Cols.tsx`: Giải quyết dứt điểm lỗi Race Condition bằng cơ chế lưu vết `activeSourceIdRef` và `activeNoteIdRef` đảm bảo hiển thị đúng tài liệu được chọn sau cùng; chặn thao tác nhập và gửi câu hỏi trùng lặp khi AI đang xử lý bằng cách disable các control đầu vào dựa trên trạng thái `isTyping`.
    * `frontend/src/components/StudioWorkspace.tsx`: Khắc phục triệt để nguy cơ duplicate submission (lưu bản ghi trùng lặp) bằng cách triển khai cờ đồng bộ `isRunningRef` (cho chạy Recipe AI) và `isSavingDraftRef` (cho lưu ghi chú bản nháp).
    * `frontend/src/lib/api/notes.ts`: Tái cấu trúc logic nạp chồng chữ ký `createNote` nhằm phân biệt chính xác chữ ký cũ và mới, loại bỏ nguy cơ phân tích sai tiêu đề ghi chú thành notebook ID.
    * `tests/api/test_notebooks.py`: Bổ sung các test case bao phủ exception mapping `NotFoundError` sang HTTP 404 cho tất cả các endpoint chi tiết. Chạy thành công toàn bộ 80 unit tests ở backend.
    * Khắc phục lỗi di cư cơ sở dữ liệu trên SurrealDB: Sửa đổi `my_notebook/database/async_migrate.py` để chạy trực tiếp SQL DDL (DEFINE TABLE/INDEX) độc lập với transaction ghi nhận version, ngăn chặn triệt để lỗi `failed transaction` do SurrealDB không hỗ trợ DDL trong khối transaction block.
    * Khắc phục lỗi HTTP 422 và 404 trên UI: Cập nhật `frontend/src/lib/api/privacy.ts` truyền đầy đủ payload `provider_mode`/`text` và chỉnh sửa `frontend/src/components/PrivacyIndicator.tsx` gọi đúng cổng backend API config (`${getApiBaseUrl()}/api/config`), loại bỏ hoàn toàn các lỗi console trên trình duyệt khi tải trang.
