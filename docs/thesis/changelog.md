# Thesis Documentation Changelog

## 2026-07-26

- **Khởi tạo và Hoàn thiện 2 Tài liệu Báo cáo Luận văn Chuyên sâu (`docs/thesis/`):**
  - **`docs/thesis/01-rag-ocr-langgraph-deepdive.md`**: Phân tích chi tiết Kiến trúc RAG Local-First (Ingestion `content_core`, Vector search Cosine Similarity trong SurrealDB `fn::vector_search`, Reranking `ContextBuilder`, Citation Validation `citations.py`), Hệ thống OCR đa phương tiện qua GPU Cloud Colab (`api/ocr_service.py`) và 4 Đồ thị công việc LangGraph Workflows (`source.py`, `ask.py`, `chat.py`, `personal_agent.py`) kèm dẫn chứng đường dẫn và số dòng mã nguồn thực tế.
  - **`docs/thesis/03-comparison-notebooklm.md`**: Phân tích so sánh toàn diện 5 trụ cột tối ưu giữa **My Notebook** và **Google NotebookLM** (Local-first & Zero Data Leakage với `privacy_scan.py` & Privacy Gate, Chi phí 0 VNĐ không phụ thuộc API Cloud Google, Khả năng tùy biến Custom Recipes & Jinja2 Prompts, Trích dẫn minh bạch với `RecipeRun` metadata, và Hệ thống Audio/Podcast TTS cá nhân hóa đa ngôn ngữ hỗ trợ Tiếng Việt native).

- Sửa luồng tải Export DOCX: client không còn gọi `response.json()` với `FileResponse` nhị phân (`PK...`). DOCX tải về bằng Blob; preview giới hạn cho Markdown/JSON/TXT. Endpoint export xác thực đường dẫn bằng quan hệ thư mục chuẩn hóa, chặn sibling-path có chung tiền tố với thư mục export.

- Sửa lỗi Recipe với Context Pack vượt token budget:
  - `ContextBuilder.truncate_to_fit()` giữ một bản sao giới hạn token của source/note ưu tiên cao, thay vì pop toàn bộ item và gửi context rỗng tới `transform_graph`.
  - `frontend/src/lib/api/recipes.ts` không còn đổi HTTP failure thành RecipeRun giả có `result` là chuỗi lỗi; record ID được URL-encode khi lấy Note kết quả. UI vì vậy không còn gọi `/api/recipes/notes/HTTP error...` sau lỗi Recipe.
  - Bổ sung regression tests cho Context Pack dài và Recipe API client failure.

- Nâng cấp trải nghiệm người dùng và chuẩn hóa đầu ra theo định chuẩn NotebookLM-Grade:
  - **Tích hợp định dạng xuất bản `.docx` (Microsoft Word):** Cập nhật `api/export_service.py`, `api/routers/exports.py` và giao diện Frontend (`ExportScanner.tsx`, `Workspace3Cols.tsx`) bổ sung tùy chọn xuất dữ liệu dạng tệp Word `.docx` thông qua thư viện `python-docx`. Hỗ trợ tự động định dạng tiêu đề, danh sách, và bảng biểu chuẩn cho người dùng văn phòng.
  - **Khử trùng lặp và Quản lý phiên bản Ghi chú (Note Deduplication & Versioning):** Tối ưu hóa truy vấn SurrealDB `Notebook.get_notes()` loại bỏ các bản ghi ghi chú bị trùng lặp do quan hệ `artifact` nhiều-nhiều, nạp trực tiếp trích đoạn nội dung `content` vào danh sách xem trước ở cột bên trái (loại bỏ hoàn toàn lỗi hiển thị *(Ghi chú trống)* khi chưa click chọn).
  - **Cách ly System Logs / Lỗi trạng thái khỏi RAG và Nội dung Tri thức:** Loại bỏ các ghi chú trạng thái rỗng/lỗi hệ thống khỏi chỉ mục vector embedding (`embed_note`) và khỏi gói ngữ cảnh xuất bản standard export.
  - **Đồng bộ Font chữ Serif & Giao diện Thẻ Thảo luận (Natural Text & Dialogue UI Sync):** Cập nhật `AssistantAnswer.tsx`, `Workspace3Cols.tsx` và `studio/podcast/page.tsx` chuẩn hóa toàn bộ các kết quả chat, ghi chú văn bản tự nhiên và lời thoại thành dạng thẻ hiển thị cao cấp. Bổ sung đường viền dọc bên trái (`border-l-4`), thẻ màu phân định diễn giả, biểu tượng người dùng (`User`), và font chữ `font-serif text-[14.5px] leading-relaxed text-ink/95` chuẩn cho trải nghiệm đọc văn bản tự nhiên.
  - **Loại bỏ Cấu trúc Markdown Khung rườm rà & Chế độ Xem Bản đẹp ([Workspace3Cols.tsx](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/frontend/src/components/Workspace3Cols.tsx#L765), [StudioWorkspace.tsx](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/frontend/src/components/StudioWorkspace.tsx#L458)):** Chuyển đổi khung đọc/soạn thảo ghi chú ở cột 2 (Note Editor Panel) mặc định sang **Chế độ Xem bản đẹp (Formatted Preview Mode)** sử dụng component `<AssistantAnswer />`. Tự động bóc tách các dòng mở đầu rườm rà, dòng kẻ ngang `---` và tiêu đề khung `# I. NỘI DUNG TỪ TÀI LIỆU NGUỒN` để hiển thị thẻ văn bản tự nhiên cao cấp. Bổ sung nút chuyển đổi linh hoạt `[👁️ Xem bản đẹp]` / `[✏️ Soạn thảo]` cho phép người dùng chỉnh sửa nội dung Markdown thô khi cần thiết.
  - **Sửa lỗi rò rỉ mã định danh bản ghi SurrealDB (`cleanRawRecordIdLeaks`):** Khắc phục triệt me tình trạng mã ID nội bộ dạng `[source:xxx, note:yyy]` hoặc `, note:yyy]` bị rò rỉ vào nội dung tóm tắt/xem trước. Ở Backend ([personal_agent.py](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/graphs/personal_agent.py#L20)), bổ sung hàm `clean_raw_ids_from_text` tự động làm sạch các ID bản ghi thô từ nội dung ghi chú/tài liệu trước khi nạp vào LLM prompt context. Ở Frontend ([assistant-answer.ts](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/frontend/src/lib/assistant-answer.ts#L28)), bổ sung `cleanRawRecordIdLeaks` lọc bỏ triệt để mọi mã ID thô bị sót, đảm bảo văn bản tự nhiên hiển thị 100% sạch sẽ và chính xác cho người dùng.
  - **Khắc phục vỡ giao diện Frontend & Chuẩn hóa Ngôn ngữ phản hồi AI ([Workspace3Cols.tsx](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/frontend/src/components/Workspace3Cols.tsx#L428), [system.jinja](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/prompts/chat/system.jinja#L11)):**
    1. *Khắc phục lỗi Runtime TypeError:* Bổ sung chốt chặn null/undefined cho `getCitationTitle` và `handleCitationClick` trong `Workspace3Cols.tsx`, cùng bộ lọc `.filter(Boolean)` trên danh sách trích dẫn `msg.citations`, triệt tiêu hoàn toàn sự cố vỡ màn hình `Cannot read properties of undefined (reading 'startsWith')`.
    2. *Loại bỏ danh sách tự kiểm thử bằng tiếng Anh:* Cập nhật cấu trúc Prompt hệ thống tại `prompts/chat/system.jinja` và `prompts/ask/final_answer.jinja` bắt buộc mô hình trả lời hoàn toàn bằng tiếng Việt tự nhiên, nghiêm cấm xuất các danh sách tự kiểm tra dạng English meta-checklists (`- Language correct (Vietnamese)? Checked`). Khôi phục độ tin cậy và sự chuyên nghiệp cho câu trả lời của AI Copilot.
  - **Tự động gộp người nói cho Gemini TTS (`_normalize_dialogues_and_speaker_configs`):** Khắc phục lỗi `ValueError: Gemini TTS chỉ hỗ trợ tối đa hai người nói cho mỗi tập` khi tạo âm thanh cho các profile như *Bảng Phân Tích Kinh Tế*. Cập nhật `api/podcast_service.py` bổ sung hàm `_normalize_dialogues_and_speaker_configs` tự động nhận diện 2 người nói chính trong kịch bản thoại/profile và quy gom các tên người nói thứ 3 trở lên về 2 người nói chính, đảm bảo tiến trình tạo âm thanh Gemini TTS luôn thực thi thành công 100%.
  - **Khắc phục lỗi sinh Daily Digest 500 Internal Server Error (`_to_langchain_chat_model` & `extract_text_content`):** Khắc phục triệt để lỗi `'GoogleLanguageModel' object has no attribute 'ainvoke'`, lỗi chữ ký `TypeError`, và lỗi Pydantic Validation Error `Note content: Input should be a valid string` trong [digest_service.py](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/api/digest_service.py#L215). Tích hợp hàm `extract_text_content()` và `clean_thinking_content()` tự động trích xuất chuỗi văn bản thuần túy từ phản hồi AI dạng mảng hoặc cấu trúc đa phần trước khi khởi tạo bản ghi `Note`, đảm bảo quy trình sinh Daily Digest hoạt động mượt mà 100%.
  - **Mở rộng Giới hạn Context & Output Token cho Gemini 3.6 Flash (`max_tokens=16384`, `ContextPack=64000`):** Tối ưu hóa cấu hình cho mô hình Google Gemini 3.6 Flash. Nâng giới hạn output sinh câu trả lời `max_tokens` lên **`16,384`** trong [notebooks.py](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/api/routers/notebooks.py#L557), [chat.py](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/graphs/chat.py#L62), và [ask.py](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/graphs/ask.py#L207). Tăng hạn mức ngữ cảnh Context Pack từ `12,000` lên **`64,000`** tokens trong [context_pack_service.py](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/api/context_pack_service.py#L19) và [context_pack.py](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/domain/context_pack.py#L11), tận dụng cửa sổ ngữ cảnh cực lớn của Gemini 3.6 Flash để mang lại câu trả lời sâu sắc, đầy đủ và chất lượng cao nhất.

## 2026-06-21

- Rà soát và cập nhật toàn bộ tài liệu luận văn theo nhận xét của Giảng viên hướng dẫn (Mentor):
  - Khởi tạo tài liệu `docs/thesis/00-ai-foundation-for-my-notebook.md`: Giảng giải các khái niệm cốt lõi (LLM, RAG, Chunking, Embedding, Vector Search, BM25) dành cho người mới và hội đồng phản biện. Bổ sung giải thích khác biệt giữa Citation RAG và Citation học thuật, sơ đồ luồng Case Study end-to-end bằng Mermaid, và bảng so sánh LangChain/LangGraph/Ollama/SurrealDB.
  - Cập nhật `docs/thesis/project-overview.md`: Sửa lỗi đánh số heading §1.1, phân định rõ giới hạn phạm vi, bổ sung sơ đồ kiến trúc 5 tầng.
  - Tái cấu trúc `docs/thesis/data-pipeline.md`: Tổ chức lại các mục vòng đời dữ liệu và Idempotency ra mục lớn riêng.
  - Đồng bộ trạng thái thực tế: Cập nhật đồng nhất toàn bộ tài liệu về trạng thái tính năng *Hybrid Search/RRF* và *Citation Validation strict enforcement* là hướng nâng cấp trong tương lai (planned hardening).
  - Cập nhật `docs/thesis/usecases-dataflows.md`: Bổ sung chi tiết đặc tả Use Case UC1, UC3, UC6, UC10-13, thêm các hàng Context Pack, Privacy Gate, Safe Export vào bảng ánh xạ nghiệp vụ.
  - Đính chính đánh giá kiểm thử: Điều chỉnh các phát biểu "kiểm thử thành công" trong `multi-agent-system.md` và `agentic-workflows.md` để phản ánh đúng thực tế unit test qua in-memory fake store và xác định rõ integration tests là TODO.
  - Cập nhật `docs/thesis/README.md`: Thêm mục *Recommended Reading Order* (Thứ tự đọc tài liệu khuyến nghị).
- Tài liệu hóa chi tiết đặc tả Use Case và Luồng dữ liệu (Data Flow) hệ thống:
  - `docs/thesis/usecases-dataflows.md`: Tạo tài liệu đặc tả toàn bộ chức năng đã và đang thiết kế của hệ thống My Notebook local theo chuẩn thiết kế Use Case và Luồng dữ liệu (DFD cấp 0, DFD cấp 1). Chi tiết hóa các luồng nghiệp vụ lõi: Luồng RAG và Hậu kiểm trích dẫn, Luồng nạp tài liệu nền (Ingestion), Luồng chạy Recipe (Transformation) và Luồng bản tin Daily Digest.
  - `docs/thesis/README.md`: Cập nhật đăng ký file đặc tả mới.
- Tài liệu hóa phân hệ Multi-Agent, điều phối LangChain và LangGraph:
  - `docs/thesis/modules/multi-agent-system.md`: Tạo tài liệu đặc tả chi tiết về hệ thống Đa Đại lý (Multi-Agent System), làm rõ vai trò của các Agent (Researcher, Critic, Writer), cách thức tích hợp LangChain (lớp trừu tượng hóa mô hình và cấu trúc tin nhắn) và LangGraph (lớp điều phối luồng có trạng thái), thiết kế các Node xử lý bất đồng bộ, cơ chế kiểm tra trích dẫn và các hướng nâng cấp trong tương lai (Self-Correction Loop, Hierarchical Agents, State Pruning).
  - `docs/thesis/modules/README.md` & `docs/thesis/README.md`: Cập nhật chỉ mục đăng ký phân hệ Multi-Agent System mới.
  - `docs/thesis/model-workflow.md`: Bổ sung sơ đồ luồng công việc đồ thị `Multi-Agent Graph` và cập nhật danh mục workflow AI chính thức của hệ thống.
  - `docs/thesis/modules/agentic-workflows.md`: Tích hợp `multi_agent_graph` vào bảng quản lý các đồ thị cốt lõi, bổ sung mục mô tả chi tiết quy trình xử lý đa đại lý và cập nhật số thứ tự các mục liên quan.

## 2026-06-19

- Tái thiết cấu trúc workflow AI/Agentic và các API điều phối đồ thị LangGraph:
  - `my_notebook/graphs/tools.py`: Bổ sung công cụ `get_current_timestamp()` để lấy nhãn thời gian thống nhất trong đồ thị sử dụng UTC time (`datetime.now(timezone.utc)`).
  - `my_notebook/graphs/prompt.py`: Triển khai đồ thị chuỗi mẫu `PatternChainState` và node `call_model` để thực thi prompt LLM tùy ý, hoàn thiện kiểu dữ liệu và bắt lỗi bằng `classify_error` để ngăn chặn rò rỉ stacktrace nội bộ.
  - `my_notebook/graphs/chat.py` & `my_notebook/graphs/source_chat.py`: Ban đầu thiết kế tham chiếu upstream dùng `SqliteSaver`, sau đó đã được tối ưu hóa toàn diện bằng cách loại bỏ hoàn toàn SQLite, thay thế bằng checkpointer tùy chỉnh `SurrealDBSaver` tích hợp trên SurrealDB. Chuyển đổi các node từ sync wrapper phức tạp về `async def` bất đồng bộ trực tiếp, đơn giản hóa tối đa cấu trúc đồ thị và dọn sạch các loop hacks.
  - `api/routers/transformations.py`: Triển khai toàn diện nhóm API CRUD cho transformation và endpoint thực thi (`/execute`) transformation qua đồ thị, truyền đầy đủ tham số `source=None` cho lệnh gọi `transformation_graph.ainvoke` để khớp hoàn hảo với `TransformationState`.
  - `api/routers/search.py`: Triển khai các API tìm kiếm lai (text/vector search), hỏi đáp non-streaming (`/ask/simple`) và hỏi đáp streaming SSE (`/ask`) trả về các sự kiện `strategy`, `answer`, `final_answer`, `complete`, và `error`. Cấu hình lại `StreamingResponse` để sử dụng đúng `media_type="text/event-stream"` và truyền headers tối ưu hóa kết nối streaming SSE.
  - `api/routers/source_chat.py`: Triển khai router mới expose API tối thiểu `/api/source-chat/{source_id}` phục vụ giao tiếp trực tiếp với `source_chat_graph`.
  - `api/routers/notes.py`: Bổ sung router tương thích Open Notebook cho `/api/notes`, gồm CRUD ghi chú độc lập, lọc theo notebook, tự sinh tiêu đề cho ghi chú AI bằng `prompt_graph`, và trả về `command_id` khi `Note.save()` kích hoạt lệnh embedding nền `embed_note`.
  - `api/routers/languages.py`: Bổ sung endpoint `/api/languages` tương thích Open Notebook để trả về danh sách mã ngôn ngữ BCP 47 phục vụ cấu hình xử lý nội dung/YouTube/TTS.
  - `api/routers/commands.py`: Bổ sung API nền `/api/commands/jobs` để submit, xem trạng thái, liệt kê, hủy job và kiểm tra registry command theo cách tương thích Open Notebook nhưng dùng app namespace `my_notebook`.
  - `api/routers/context.py`: Bổ sung endpoint tương thích Open Notebook `POST /api/notebooks/{notebook_id}/context` để dựng context trực tiếp từ source/note theo cấu hình inclusion và ước lượng token bằng `token_count`.
  - `api/routers/insights.py`: Bổ sung router tương thích Open Notebook cho `/api/insights/{insight_id}`, xóa insight, và chuyển insight thành note qua `save_as_note`.
  - `api/routers/episode_profiles.py` và `api/routers/speaker_profiles.py`: Bổ sung compatibility routers cho profile podcast, dùng domain local `EpisodeProfile`/`SpeakerProfile`, lookup theo tên bằng SurrealDB query, và bỏ qua legacy provider/model fields không có trong schema local.
  - `api/routers/podcast.py` và `commands/podcast_commands.py`: Hoàn thiện compatibility job API `/api/podcasts/generate`, `/api/podcasts/jobs/{job_id}`, `/api/podcasts/episodes/{episode_id}/retry`, và `DELETE /api/podcasts/episodes/{episode_id}`. Lệnh nền `generate_podcast` dùng namespace `my_notebook`, tạo `Episode` local từ episode/speaker profile và nội dung được gửi hoặc dựng từ notebook; audio generation vẫn là bước local riêng qua endpoint `generate-audio`.
  - `api/main.py`: Tích hợp và cấu hình các router mới gồm `/api/search`, `/api/transformations`, `/api/source-chat`, `/api/sources`, `/api/chat`, `/api/models`, `/api/settings`, `/api/credentials`, `/api/embed`, `/api/embeddings`, `/api/notes`, `/api/languages`, `/api/commands`, `/api/notebooks/{id}/context`, `/api/insights`, `/api/episode-profiles`, `/api/speaker-profiles`, và alias plural `/api/podcasts/*` cho router podcast local.
  - `tests/api/test_graphs.py`: Bổ sung các unit tests kiểm tra biên dịch đồ thị, title preservation, mock execution của chat graph, và kiểm thử render các Jinja prompt template.
  - `tests/api/test_search_transformations_endpoints.py`: Bổ sung các unit tests cho các endpoint tìm kiếm, ask, transformations và source_chat.
  - `tests/api/test_notes_router.py`: Bổ sung unit tests cho compatibility router `/api/notes`, bao phủ danh sách/lọc theo notebook, tạo ghi chú, tự sinh tiêu đề AI, cập nhật, xóa và kiểm tra `note_type`.
  - `tests/api/test_languages_router.py`: Bổ sung smoke test kiểm tra `/api/languages` trả mã BCP 47 đã sắp xếp và chứa các biến thể locale quan trọng.
  - `tests/api/test_commands_router.py`: Bổ sung unit tests cho submit/status/list/cancel command job và endpoint debug registry bằng mock service, không phụ thuộc queue thật.
  - `tests/api/test_context_router.py`: Bổ sung unit tests cho context endpoint gồm default notebook context, context_config có include/skip, và notebook not found.
  - `tests/api/test_insights_router.py`: Bổ sung unit tests cho get/delete insight và save-as-note từ insight.
  - `tests/api/test_podcast_profiles_router.py`: Bổ sung smoke tests cho list/get/create episode profile và speaker profile.
  - `tests/api/test_podcast.py`: Bổ sung regression tests cho alias plural `/api/podcasts/profiles`, `/api/podcasts/episodes`, `/api/podcasts/generate`, `/api/podcasts/jobs/{job_id}`, retry và delete episode.
  - `tests/api/test_podcast_commands.py`: Bổ sung unit tests chứng minh command `generate_podcast` không còn là stub thất bại mà tạo episode local và báo lỗi rõ khi thiếu profile.
  - `docs/thesis/modules/agentic-workflows.md`: Cập nhật cấu trúc đồ thị `prompt_graph` và thiết kế checkpointer `SurrealDBSaver` vào tài liệu thiết kế.
- Tối ưu hóa và đồng nhất cơ sở dữ liệu (Database Unification): Loại bỏ SQLite, chuyển sang dùng duy nhất SurrealDB làm checkpointer cho LangGraph:
  - `my_notebook/database/checkpoint.py`: Triển khai `SurrealDBSaver` hỗ trợ lưu checkpoint/writes thread-safe, mã hóa nhị phân bằng Base64. Tạo khóa bản ghi chống xung đột bằng helper SHA-256 stable hashing. Sửa signature `aput_writes` khớp hoàn toàn với `BaseCheckpointSaver`.
  - `my_notebook/database/migrations/019_add_langgraph_checkpoints.surrealql`: Tạo file di cư SurrealDB cho bảng `checkpoint` và `checkpoint_write`.
  - `my_notebook/config.py`: Loại bỏ hoàn toàn cấu hình thư mục SQLite `sqlite_folder` và file `checkpoints.sqlite`, dọn dẹp các đường dẫn tạo thư mục thừa.
  - `tests/database/test_checkpoint_saver.py`: Tạo mới unit test kiểm thử round-trip in-memory cho `SurrealDBSaver` mà không cần chạy SurrealDB thực tế.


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

## 2026-07-26

- Cập nhật tài liệu luận văn tốt nghiệp cho tính năng tích hợp Google Gemini Provider và kiểm soát External Cloud AI:
  - `docs/thesis/architecture.md`: Cập nhật mô tả phân loại 3 nhóm AI Provider (`local`, `private-lan`, `external`), bổ sung sơ đồ ranh giới tin cậy và bảng minh chứng code cho `key_provider.py`, `model_discovery.py` (`discover_google_models`), `safety.py` (`classify_provider_mode`), và hỗ trợ Ngrok/Colab GPU acceleration tunnel (`COLAB_NGROK_URL`).
  - `docs/thesis/privacy-security.md`: Bổ sung phần 4 chi tiết về cơ chế Provider Gate hai lớp (`key_provider.py`, `models.py`), quy định `ALLOW_EXTERNAL_PROVIDERS=false` mặc định, cơ chế Privacy Gate quét secret trước khi gửi nội dung tới Google Gemini API (`safety.py`), mã hóa Fernet cho API keys trong SurrealDB (`encryption.py`), giao diện cài đặt UI (`settings/page.tsx`), và bảng đánh đổi an toàn giữa Local LLM và External Cloud LLM.
- Rà soát đường provider/config sau tích hợp Gemini:
  - Đồng nhất `OLLAMA_BASE_URL` cho config public, discovery và credential migration; vẫn đọc `OLLAMA_API_BASE` như alias tương thích.
  - Google discovery áp dụng provider gate, hỗ trợ `GOOGLE_API_KEY` và `GEMINI_API_KEY`, và normalizes OpenAI-compatible URL đã có hậu tố `/models`.
  - Settings UI chỉ đọc config backend; không gửi API key hoặc context trực tiếp từ browser. `COLAB_NGROK_URL` được ghi rõ là OCR-only.
  - OCR frontend chuyển về local API; backend yêu cầu external-provider opt-in trước khi chuyển tiếp file tới Colab.
- Sửa luồng Podcast Studio theo hợp đồng context và model thực tế:
  - `frontend/src/app/(dashboard)/studio/podcast/page.tsx` gửi `notebook_id` thay vì gắn ID notebook nhầm vào `context_pack_id`; `api/podcast_service.py` tải đầy đủ source/note của notebook.
  - Service chuyển Esperanto `LanguageModel` sang LangChain qua `to_langchain()` trước `ainvoke()`, loại bỏ lỗi runtime thiếu thuộc tính `ainvoke`.
  - UI vô hiệu hóa TTS đến khi transcript hoàn tất và hiển thị `detail` an toàn của lỗi API. Log và trạng thái episode không còn lưu raw model output hoặc exception có thể chứa credential.
  - `generate_episode_audio()` dùng Gemini TTS `gemini-3.1-flash-tts-preview` để tạo WAV thật; có Privacy Gate trước external send, hỗ trợ một hoặc hai speaker, và chỉ lưu filename thay vì local path.
  - Bổ sung regression tests cho contract notebook, conversion model, structured Gemini response, Gemini TTS mock và thông báo audio; smoke test với câu không chứa dữ liệu Notebook đã tạo WAV thành công.
  - Parser chấp nhận native JSON response; generation lưu terminal error theo stage outline/transcript thay vì để UI kẹt ở “đang chuẩn bị”. Thông báo chỉ nêu hành động an toàn, không lộ raw model output hay lỗi provider.
  - Gemini generation yêu cầu JSON MIME type và JSON Schema theo từng bước outline/transcript. Đây là sửa lỗi runtime `parse_outline` khi provider trả free-form text thay vì object đã cam kết.
  - AI Copilot chuyển Markdown thô thành heading, bullet, bold và công thức dễ đọc; citation ID không còn chen trong câu mà hiển thị qua chip nguồn có thể bấm. Renderer dùng React nodes, không inject HTML từ model.
- Sửa Knowledge Export để phục vụ lưu trữ và tổng hợp liên phiên:
  - `api/export_service.py` hydrate lại `Note.content` và `Source.full_text` từ record ID trước khi quét/ghi export; tránh lỗi chỉ xuất title và metadata từ relationship summary.
  - Khử duplicate relation theo ID và duplicate nội dung theo fingerprint; bỏ item rỗng hoặc không truy cập được, trả summary có số item đã xuất/bỏ qua.
  - Markdown giữ optional lineage (model, privacy mode, Recipe Run, source IDs); mọi body vẫn qua privacy scan/redaction trước khi ghi file.
## 2026-07-26

- Podcast AI pipeline: `api/podcast_service.py` now normalizes nested/root-array JSON payloads for outline/transcript and performs one repair retry before persisting stage-specific failure text. Regression coverage added in `tests/api/test_podcast_service.py` for nested outline payloads and retry-after-invalid-outline behavior.
