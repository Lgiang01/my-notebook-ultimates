# ONP - Personal Open Notebook

AI Personal Knowledge Cockpit

KẾ HOẠCH TRIỂN KHAI CHI TIẾT

Công cụ, kiến trúc, roadmap, kiểm định bảo mật dữ liệu và kịch bản demo

| Hạng mục | Nội dung |
|---|---|
| Dự án | ONP / Personal Open Notebook |
| Mục tiêu | Build lại Open Notebook thành một workspace AI cá nhân chạy local, tối ưu cho bảo mật dữ liệu riêng |
| Nguyên tắc cốt lõi | AI được phép hỗ trợ đọc, hỏi, tổng hợp và viết; hệ thống phải khóa dữ liệu gốc, kiểm soát context và chặn mọi luồng rò rỉ dữ liệu |
| Phiên bản tài liệu | 08/06/2026 - dùng cho chuẩn bị MVP local-first và phát triển dài hạn |

| Tuyên bố giải pháp |
|---|
| Personal Open Notebook là một AI agent hội thoại biến tài liệu cá nhân, ghi chú, nguồn web, transcript, repo docs và ý tưởng thô thành một kho tri thức có thể tìm kiếm, hỏi đáp, trích xuất insight và xuất bản. Hệ thống không giao quyền kiểm soát dữ liệu riêng cho mô hình AI. Dữ liệu gốc luôn là source of truth; context luôn được kiểm soát trước khi gửi vào model; mọi output phải có trace về nguồn, provider, session và privacy mode. |

## Quy ước thuật ngữ

Tài liệu này dùng tiếng Việt làm ngôn ngữ chính. Các thuật ngữ chuyên ngành công nghệ thông tin được giữ nguyên bằng tiếng Anh khi đó là cách gọi chuẩn trong thực tế phát triển phần mềm, ví dụ: `API`, `endpoint`, `middleware`, `migration`, `repository pattern`, `async/await`, `RAG`, `embedding`, `vector search`, `CORS`, `Docker Compose`, `FastAPI`, `Next.js`, `SurrealDB`, `payload`, `request`, `response`, `schema`, `type checking`, `linting`, `coverage`, `CI/CD`.

Các từ này không phải phần tiếng Anh còn sót lại, mà là thuật ngữ kỹ thuật được giữ để tránh dịch sai ngữ cảnh.

## Mục lục

1. Tóm tắt điều hành và chiến lược xây bản local-first
2. Giải mã yêu cầu và ma trận đáp ứng bảo mật dữ liệu cá nhân
3. Phạm vi MVP, tính năng ưu tiên và phần không làm
4. Kiến trúc giải pháp: Local AI + Personal Data Lock Engine
5. Danh mục công cụ/model đề xuất kèm lý do
6. Luồng nghiệp vụ và thiết kế AI agent hội thoại
7. Personal Data Integrity Engine và Privacy Quality Gate
8. API nội bộ, dữ liệu và cấu trúc repository
9. Roadmap triển khai: 72 giờ, 1 tuần và 6 tuần
10. Phân công vai trò, backlog Kanban và tiêu chí hoàn thành
11. Kiểm thử, benchmark và risk register
12. Kịch bản demo/pitch và checklist vận hành local
13. Quyết định công nghệ cuối cùng
14. Tài liệu phát triển hợp nhất bằng tiếng Việt

Phụ lục A. Ví dụ cấu hình local, dữ liệu và API

Phụ lục B. Nguồn tham khảo trong repo

## 1. Tóm tắt điều hành và chiến lược xây bản local-first

Personal Open Notebook giải quyết bài toán một người dùng cá nhân muốn dùng AI để làm việc với dữ liệu riêng: tài liệu, note, transcript, bookmark, source code, research, draft, meeting notes và ý tưởng sản phẩm. Điểm khác biệt không nằm ở việc "chat với file" đơn thuần. Điểm khác biệt là tạo một quy trình làm việc hằng ngày, nơi dữ liệu được ingest, phân loại, tìm kiếm, hỏi đáp, trích xuất, viết lại và export mà vẫn giữ quyền kiểm soát dữ liệu trong môi trường local.

| Luận điểm sản phẩm |
|---|
| Dự án không chỉ tạo một app notebook AI. Dự án tạo một quy trình local publish-ready: dữ liệu gốc được bảo toàn, context được kiểm soát trước khi gọi model, output có citation và trace, người dùng biết rõ lúc nào dữ liệu ở local, lúc nào đi qua LAN, lúc nào có nguy cơ gửi ra provider bên ngoài. |

### 1.1. Ba tiêu chí quyết định

| Tiêu chí | Cách sản phẩm chứng minh | Tầm quan trọng |
|---|---|---|
| Bảo mật dữ liệu cá nhân | Local model là mặc định; encryption key bắt buộc; password/CORS khi vượt localhost; cloud provider chỉ bật thủ công. | Điều kiện nền tảng |
| Dữ liệu có thể truy vết | Mỗi note, insight, answer, export đều biết source, model, prompt/recipe, session và thời điểm tạo. | Điểm khác biệt cốt lõi |
| Workflow dùng được hằng ngày | Inbox, triage, search, chat, recipe, draft và export nằm trong một workspace mượt. | Giá trị thực tế |

### 1.2. Khuyến nghị công nghệ ngắn gọn

| Nhu cầu | Lựa chọn MVP | Vai trò |
|---|---|---|
| Frontend workspace | Next.js + React + TypeScript hiện có | Cockpit, inbox, notebook, source reader, note editor, chat panel, search, export |
| Backend API | FastAPI hiện có | Điều phối notebooks, sources, notes, search, transformations, credentials |
| Database | SurrealDB hiện có | Metadata, graph relationship, source/note/search data |
| Local language model | Ollama hoặc LM Studio | Chat, ask, transformation local |
| Local embedding | Ollama embedding model | Semantic search không cần cloud |
| Privacy guard | Personal Data Lock Engine | Kiểm soát provider, context, export, secret và trace |
| Triển khai | Docker Compose local | Setup nhanh, reproducible, không phụ thuộc cloud |

## 2. Giải mã yêu cầu và ma trận đáp ứng bảo mật dữ liệu cá nhân

### 2.1. Các ràng buộc không thể bỏ qua

| Yêu cầu | Cách đáp ứng cụ thể | Ưu tiên |
|---|---|---|
| Chạy local được | Docker Compose gồm frontend/backend, SurrealDB, local data volumes và optional Ollama. | P0 |
| Dữ liệu không rời máy theo mặc định | Local provider là default; external provider bị gắn nhãn và cần opt-in rõ ràng. | P0 |
| Credential không lộ | `OPEN_NOTEBOOK_ENCRYPTION_KEY` bắt buộc; không commit `.env`; secret scan trước commit. | P0 |
| Có password khi mở ra LAN | `OPEN_NOTEBOOK_PASSWORD` bật khi app không chỉ chạy trên localhost. | P0 |
| Không expose database/model ra internet | SurrealDB và Ollama chỉ nằm trong Docker/private network hoặc localhost. | P0 |
| Input đa dạng | Tận dụng source ingestion hiện có: PDF, text, URL, audio/video nếu pipeline hỗ trợ. | P0 |
| Search và hỏi đáp có nguồn | Kết quả answer/search phải link về source, chunk, note hoặc insight. | P0 |
| Workflow cá nhân | Inbox -> triage -> notebook -> insight -> draft -> export. | P1 |
| Export kiểm soát metadata | Markdown/JSON/Obsidian export không kèm secret hoặc internal metadata nhạy cảm. | P1 |
| Setup <= 15 phút | README local tối giản, `.env.example`, Docker Compose, model pull checklist. | P1 |

### 2.2. Gate 0 cần kiểm tra ngay

Gate 0 là bước xác minh trước khi code thêm tính năng. Nếu Gate 0 không pass, mọi planning phía sau có nguy cơ đẹp trên giấy nhưng không chạy được trong đời thật.

| Gate 0 cần kiểm tra | Kết quả mong đợi | Fallback kiến trúc |
|---|---|---|
| Docker Compose hiện tại | App chạy được trên localhost với SurrealDB local volume. | Chạy từng service riêng để cô lập lỗi. |
| Encryption key | API key credential có thể lưu/đọc sau khi đặt `OPEN_NOTEBOOK_ENCRYPTION_KEY`. | Không dùng credential UI cho đến khi key ổn định. |
| Ollama/LM Studio | Backend gọi được local provider và discover/register model. | Dùng OpenAI-compatible local endpoint nếu Ollama lỗi. |
| Embedding local | Ingest source và tạo embedding bằng model local. | Tạm chạy text search trước, vector search bật sau. |
| Search/Ask hiện có | Notebook có source, search được, chat/ask trả lời được. | Dùng transformations trước khi tối ưu RAG. |
| Network isolation | SurrealDB/Ollama không bị expose ra public interface. | Bind localhost, bỏ publish port không cần thiết. |
| Backup path | Xác định vị trí `surreal_data`, `notebook_data`, `ollama_models`. | Viết runbook backup thủ công trước. |

## 3. Phạm vi MVP, tính năng ưu tiên và phần không làm

### 3.1. MVP có thể dùng thật và demo

| Mức | Tính năng | Điều kiện hoàn thành |
|---|---|---|
| P0 | Local deployment baseline | Docker Compose chạy app, database, local data volumes và optional Ollama. |
| P0 | Security baseline | Encryption key, password optional, CORS rõ, không hardcode secret. |
| P0 | Local model setup | Ollama/LM Studio credential được test, model được register, default model là local. |
| P0 | Notebook workspace | Tạo notebook, thêm source, xem source, tạo note, chat/ask trong một workspace. |
| P0 | Source traceability | Note/insight/answer biết nó lấy từ source nào, model nào, session nào. |
| P0 | Privacy indicator | UI hiển thị `local`, `private-lan` hoặc `external` trước khi chạy AI action. |
| P0 | Basic Quality Gate | Chặn external provider nếu chưa opt-in; chặn export chứa secret pattern rõ ràng. |
| P1 | Inbox + triage | Source mới đi qua trạng thái `unprocessed`, `triaged`, `saved`, `archived`. |
| P1 | Recipe transformations | Summary, claims, counterarguments, action items, glossary, writing brief. |
| P1 | Hybrid search/citation | Search theo text/vector, filter theo notebook/tag/type/date và mở citation panel. |
| P1 | Context pack | Chọn source/note/insight để lưu thành context có thể dùng lại. |
| P1 | Export | Markdown, JSON, Obsidian-compatible vault. |

### 3.2. Tính năng bonus chỉ làm sau khi P0 ổn định

Daily digest: mỗi sáng tổng hợp source mới, note mới, câu hỏi mở và việc cần đọc tiếp.

Weekly synthesis: gom knowledge theo topic/project và tạo memo.

Knowledge graph/backlinks: trích entity, topic, relationship giữa source, note, insight.

Podcast/audio learning mode: tận dụng podcast engine để nghe lại research brief.

Web clipper/bookmark ingest: extension hoặc local endpoint để gửi web page vào Inbox.

Multi-agent workflow: researcher, critic, writer, editor chạy trên cùng context pack.

Local OCR/transcription: xử lý scan/audio/video local nếu phần cứng cho phép.

### 3.3. Những việc chủ động loại khỏi MVP

| Không làm ngay | Lý do quản trị rủi ro |
|---|---|
| Rewrite toàn bộ backend | Backend hiện có đã có notebooks, sources, notes, search, embeddings, transformations, credentials. Rewrite làm mất lợi thế. |
| Chuyển database ngay sang Postgres/pgvector | SurrealDB đang là kiến trúc hiện tại; đổi DB là blast radius lớn. |
| Multi-user SaaS | Mâu thuẫn với mục tiêu personal local-first. |
| Public sharing | Tăng rủi ro rò rỉ dữ liệu cá nhân. |
| Billing/subscription | Không phục vụ mục tiêu bản riêng cho anh. |
| Auto-sync cloud mặc định | Dễ phá nguyên tắc privacy-by-default. |
| Fine-tune model trên dữ liệu cá nhân | Rủi ro bảo mật và không cần cho MVP. |
| Mobile app riêng | Frontend responsive là đủ trong giai đoạn đầu. |

## 4. Kiến trúc giải pháp: Local AI + Personal Data Lock Engine

| Nguyên tắc kiến trúc |
|---|
| AI có quyền hỗ trợ đọc, tóm tắt, hỏi đáp, phản biện, viết lại và tạo draft. Dữ liệu cá nhân là asset bất biến; chỉ hệ thống quyết định context nào được đưa vào model, provider nào được phép nhận context và output nào được export. |

### 4.1. Sơ đồ luồng hệ thống

```text
[Trình duyệt người dùng]
    |
    v
[Next.js Personal Cockpit]
    |
    | /api/* proxy hoặc direct API call
    v
[FastAPI Backend]
    |
    +--> [Personal Data Lock Engine]
    |       - kiểm tra provider mode
    |       - kiểm tra context boundary
    |       - quét secret/export
    |       - tạo source trace report
    |
    +--> [SurrealDB Local]
    |       - notebooks
    |       - sources
    |       - notes
    |       - embeddings
    |       - sessions
    |       - transformations
    |
    +--> [Local Asset Volumes]
    |       - uploaded files
    |       - generated notes
    |       - exports
    |       - audio/podcast assets
    |
    +--> [Local AI Provider]
    |       - Ollama
    |       - LM Studio
    |       - OpenAI-compatible local endpoint
    |
    +--> [Optional External AI Provider]
            - tắt mặc định
            - chỉ chạy khi có explicit opt-in
            - bắt buộc cảnh báo trên UI
```

### 4.2. Thành phần và trách nhiệm

| Component | Trách nhiệm | Ranh giới an toàn |
|---|---|---|
| Personal Cockpit | Inbox, Library, Notebook, Source Reader, Notes, Chat, Search, Studio, Settings. | Không tự quyết định trust boundary. |
| API Services | CRUD, search, chat, transformations, credentials, settings, exports. | Validate input, không log secret, không gửi context ngoài ý muốn. |
| Personal Data Lock Engine | Kiểm tra provider mode, context scope, export metadata, secret patterns, source trace. | Chặn AI action/export nếu không đạt gate. |
| Local Model Adapter | Kết nối Ollama/LM Studio/OpenAI-compatible local endpoint. | Mặc định dùng local trước. |
| External Provider Adapter | OpenAI/Anthropic/Gemini/Azure nếu người dùng bật. | Phải hiển thị nhãn external và cần opt-in. |
| Search/RAG Engine | Text search, vector search, context building, citation. | Không trả lời không nguồn khi chế độ citation-required bật. |
| Recipe Engine | Chạy transformations có schema: summary, claim, critique, brief, draft. | Lưu prompt/recipe/model để audit. |
| Storage + Database | Lưu source, note, embedding, session, recipe run, export. | Không lưu secret dạng plain text. |
| Backup/Restore | Sao lưu database, assets, config cần thiết. | Encryption key backup tách riêng. |

### 4.3. Trạng thái dữ liệu chính

UserProfile

- `preferred_language`
- `default_provider_mode`
- `default_chat_model`
- `default_embedding_model`
- `export_preferences`
- `privacy_preferences`

Source

- `source_id`
- `original_asset_id`
- `original_hash`
- `title`
- `source_type`
- `notebook_ids[]`
- `status`: `unprocessed | triaged | saved | archived`
- `tags[]`
- `full_text`
- `extraction_report`
- `created_at`
- `updated_at`

Note

- `note_id`
- `title`
- `content`
- `note_type`: `human | ai | draft | insight`
- `linked_source_ids[]`
- `linked_recipe_run_id`
- `created_by_model`
- `privacy_mode`

ContextPack

- `context_pack_id`
- `name`
- `selected_sources[]`
- `selected_notes[]`
- `selected_insights[]`
- `max_tokens`
- `provider_allowed_modes[]`
- `created_at`

RecipeRun

- `run_id`
- `recipe_id`
- `input_ids[]`
- `model_id`
- `provider_mode`
- `prompt_version`
- `output_note_id`
- `trace_report`
- `created_at`

PrivacyReport

- `action_id`
- `provider_mode`
- `destination`
- `context_items[]`
- `secret_scan_status`
- `citation_status`
- `export_allowed`
- `warnings[]`

## 5. Danh mục công cụ/model đề xuất kèm lý do

### 5.1. Quy tắc chọn công cụ

Công nghệ P0 phải giúp app chạy local, không bắt buộc cloud account, không làm dữ liệu cá nhân rời máy nếu người dùng chưa bật.

Bất kỳ model external nào cũng chỉ là optional enhancement. Nó không được là dependency duy nhất của workflow chính.

Mỗi AI action phải biết rõ: model nào, provider nào, context nào, source nào, output nào.

Mọi credential phải đi qua encryption key hoặc secret manager local. Không ghi API key vào code, docs, tests hoặc commit.

### 5.2. Ma trận công cụ cốt lõi

| Công cụ | Vai trò | Lý do chọn | Điểm cần kiểm soát |
|---|---|---|---|
| Open Notebook backend hiện có | BẮT BUỘC / P0 | Đã có FastAPI, notebooks, sources, notes, search, transformations, models, credentials. | Không phá API contract khi mở rộng. |
| Next.js frontend hiện có | BẮT BUỘC / P0 | Đã có App Router, React, TypeScript, TanStack Query, Zustand, shadcn/ui. | Rebuild UX theo cockpit nhưng giữ client API patterns. |
| SurrealDB | Metadata + graph + vector | Đúng kiến trúc hiện tại, có migrations sẵn. | Backup/restore, migration safety, không expose public. |
| Docker Compose | Local deployment | Dễ chạy, dễ backup volumes, phù hợp local-first. | Port binding, secret env, volume paths. |
| Ollama | Local LLM/embedding | Phù hợp privacy-first, offline-capable. | Model quality, RAM/VRAM, không expose internet. |
| LM Studio | Local model GUI alternative | Dễ đổi model, OpenAI-compatible endpoint. | Endpoint auth/network, model compatibility. |
| FastAPI/Pydantic | API validation | Có sẵn và phù hợp với AI/backend Python. | Validate input, error không lộ secret. |
| LangGraph/LangChain workflows | Chat/ask/transform | Đã có trong repo, tận dụng orchestration hiện tại. | Trace context và provider mode. |
| Python security checks | Secret scan/export scan | Cần cho privacy gate. | Không thay thế review thủ công. |
| Markdown/JSON export | Portable knowledge | Dễ đưa sang Obsidian, Git, backup. | Không export credential/internal metadata nhạy cảm. |

### 5.3. Công cụ nâng cấp/bonus và quyết định sử dụng

| Công cụ | Dùng ở đâu | Lý do phù hợp | Rủi ro / điều kiện |
|---|---|---|---|
| OpenAI/Anthropic/Gemini/Azure | External high-quality reasoning/writing | Khi cần chất lượng cao hơn local model. | Chỉ opt-in, UI warning, context review bắt buộc. |
| Local transcription | Audio/video source | Giữ meeting/audio/video trong máy. | Tốn tài nguyên; đưa P1/P2. |
| Local OCR | Scan/PDF image | Hữu ích cho tài liệu scan. | Accuracy tiếng Việt cần benchmark. |
| Obsidian export | Personal knowledge portability | Có thể dùng vault như kho tri thức bền vững. | Cần schema frontmatter ổn định. |
| Restic/Borg backup | Sao lưu local encrypted | Phù hợp private backup. | Cần runbook rõ và key management. |
| Browser extension/web clipper | Ingest web nhanh | Rất hữu ích cho daily workflow. | Security surface mới; để P2 nếu MVP chưa ổn. |
| Multi-agent local workflow | Researcher/Critic/Writer | Tăng chất lượng synthesis. | Cần cost/time control, trace rõ. |

### 5.4. So sánh local model, private LAN model và external model

| Chế độ | Vai trò | Điểm mạnh | Rủi ro | Use case nên dùng |
|---|---|---|---|---|
| `local` | Core MVP | Dữ liệu không rời máy, offline, chi phí thấp. | Chất lượng/tốc độ phụ thuộc phần cứng. | Chat tài liệu riêng, tóm tắt, search, draft nháp. |
| `private-lan` | Máy model riêng trong mạng nội bộ | Có thể dùng máy GPU riêng, vẫn trong private network. | LAN config sai có thể expose model. | Batch summarization, embedding rebuild, model lớn. |
| `external` | Optional quality boost | Model mạnh hơn cho reasoning/writing. | Dữ liệu gửi ra ngoài nếu context chứa source. | Rewrite công khai, draft ít nhạy cảm, tài liệu đã scrub. |

## 6. Luồng nghiệp vụ và thiết kế AI agent hội thoại

### 6.1. Customer journey trong demo

| Bước | Tương tác người dùng | Hệ thống thực hiện |
|---|---|---|
| 1. Nạp source | Upload PDF, paste text, thêm URL hoặc ghi note. | Validate, extract text, lưu original hash, đưa vào Inbox. |
| 2. Triage | Chọn giữ, gắn tag, đưa vào notebook hoặc archive. | Cập nhật status, notebook relation, tags. |
| 3. Tạo insight | Chọn recipe: summary, claims, action items, glossary. | Build context, kiểm tra provider mode, chạy local model. |
| 4. Hỏi đáp | Hỏi trong notebook hoặc source cụ thể. | Search/RAG, build answer có citation, lưu session. |
| 5. Viết draft | Yêu cầu tạo memo/article/PRD từ context pack. | Dùng notes/insights làm source, tạo draft có trace. |
| 6. Export | Export Markdown/JSON/Obsidian vault. | Scan secret/metadata, chỉ export khi Privacy Gate pass. |

### 6.2. Tool set tối thiểu của agent

| Tool | Đầu vào | Kết quả |
|---|---|---|
| `add_source` | file/url/text, optional `notebook_id` | Source mới ở Inbox với hash và extraction status. |
| `triage_source` | `source_id`, status, tags, notebook_ids | Source được phân loại. |
| `embed_source` | `source_id`, `embedding_model_id` | Embedding chunks hoặc error report. |
| `search_knowledge` | query, filters, mode | Search results kèm source/chunk/note refs. |
| `build_context_pack` | selected source/note/insight ids | ContextPack có token budget và provider rules. |
| `run_recipe` | `recipe_id`, `context_pack_id`, `model_id` | Note/insight mới + RecipeRun trace. |
| `ask_notebook` | question, notebook_id, model_id | Answer có citation và privacy report. |
| `save_answer_as_note` | answer_id, notebook_id | Note linked về source/citation. |
| `export_workspace` | notebook_id/context_pack_id, format | Export artifact nếu gate pass. |
| `verify_privacy` | action_type, provider_id, context_ids | PASS/REJECT/WARN trước khi action chạy. |

### 6.3. System rules bắt buộc cho agent

DATA POLICY

- Personal source content là dữ liệu bất biến và là source of truth.
- Không gửi source content sang external provider nếu người dùng chưa explicit approve provider mode đó.
- Không đưa API key, encryption key, database password, local file path hoặc raw credential vào model context.
- Khi trả lời từ private sources, phải cite source ids, note ids hoặc chunks.
- Nếu chế độ citation-required bật mà không đủ evidence, phải nói rõ answer chưa được source hỗ trợ.
- Không export hidden metadata, credential hoặc internal debug trace nếu người dùng không yêu cầu diagnostic export.
- Ưu tiên local models cho private content.
- Cảnh báo trước khi dùng external models.
- Reject action nếu không pass Privacy Quality Gate.

### 6.4. Ví dụ hội thoại cần chạy được

| Lượt | Tin nhắn người dùng | Hành động agent |
|---|---|---|
| 1 | "Tóm tắt tài liệu này thành 10 bullet cho anh, chạy local thôi." | Dùng local model, recipe summary, lưu AI note có source trace. |
| 2 | "Từ các source trong notebook này, tìm các giả định rủi ro nhất." | Search + context pack + recipe risk analysis, trả citation. |
| 3 | "Viết lại thành PRD ngắn cho team dev." | Dùng notes/insights đã chọn, tạo draft trong Studio. |
| 4 | "Cái này public được chưa?" | Chạy export/privacy scan, báo warning nếu có secret/source nhạy cảm. |
| 5 | "Export sang Obsidian vault." | Xuất Markdown/frontmatter nếu gate pass. |

## 7. Personal Data Integrity Engine và Privacy Quality Gate

### 7.1. Vì sao model AI không được tự quyết định dữ liệu

Mô hình AI có thể giúp đọc nhanh, viết nhanh và phát hiện pattern. Nhưng với dữ liệu cá nhân, model không được tự quyết định context nào an toàn, source nào được gửi ra ngoài, output nào đủ nguồn, hoặc metadata nào được export. Một prompt vô tình chứa API key, meeting note riêng, path máy local hoặc nội dung chưa công bố có thể trở thành sự cố bảo mật.

Vì vậy, output AI phải được coi là bản nháp có trace. Dữ liệu gốc, context boundary và export policy phải do hệ thống kiểm soát.

### 7.2. Pipeline xử lý kỹ thuật

SOURCE OF TRUTH

1. Validate file/url/text input.
2. Normalize source metadata.
3. Store original hash and extraction report.
4. Preserve original source reference.

LOCAL INDEXING

5. Extract text.
6. Chunk content.
7. Create embeddings with local model by default.
8. Store chunks and relationships.

CONTEXT BUILDING

9. User selects notebook/source/note or asks a question.
10. Search/RAG selects relevant chunks.
11. Personal Data Lock Engine checks provider mode and context sensitivity.

AI ACTION

12. Local model runs by default.
13. External model requires explicit opt-in.
14. Output stores model, provider, prompt/recipe, context ids and citations.

QUALITY GATE

15. Check citation coverage.
16. Check secret patterns.
17. Check export metadata.
18. PASS -> save/export; WARN -> ask confirmation; REJECT -> block.

### 7.3. Bộ metric tối thiểu

| Metric | Định nghĩa | Ngưỡng | Cách dùng |
|---|---|---|---|
| Provider mode | Local/private-lan/external. | P0 action mặc định là local. | Hiển thị trước mỗi AI action. |
| Context destination | Context có rời máy không. | External cần opt-in. | Chặn request không rõ destination. |
| Source trace | Output biết nguồn đầu vào. | 100% AI note/answer có trace. | Audit và debug hallucination. |
| Citation coverage | Answer có citations đủ cho claims chính. | Required cho ask/search answer. | Warn hoặc reject nếu thiếu nguồn. |
| Secret scan | Phát hiện key/token/password/path nhạy cảm. | Không secret trong export/model context. | Block hoặc redact. |
| Export status | Kiểm tra metadata và format. | PASS mới export. | Tránh rò rỉ dữ liệu. |
| Offline readiness | Workflow local có chạy khi mất internet không. | P0 core pass. | Chứng minh local-first. |
| Backup readiness | Có biết cần backup gì và restore ra sao. | Runbook tối thiểu. | Giảm rủi ro mất dữ liệu. |

### 7.4. Quy tắc pass/reject

PASS nếu:

```text
provider_mode in ["local", "private-lan"]
OR user_explicitly_approved_external == true

AND context_items are known and traceable
AND secret_scan_status != "FAIL"
AND export_metadata_scan_status != "FAIL"
AND (citation_required == false OR citation_status == "PASS")
```

Nếu không đạt:

```text
status = "REJECT_REVIEW_REQUIRED"
suggestion = "Review provider mode, context scope, citations or secret scan before continuing."
```

### 7.5. Bộ dữ liệu kiểm thử nội bộ

| Dữ liệu kiểm thử | Mục tiêu phát hiện lỗi | Workflow ưu tiên |
|---|---|---|
| PDF public article | Kiểm tra ingest/search/citation cơ bản. | Local ask + summary. |
| Note cá nhân có thông tin nhạy cảm giả lập | Kiểm tra secret scan và external block. | Ask với external provider disabled. |
| Markdown project docs | Kiểm tra coding/docs workflow. | PRD/memo generation. |
| Transcript meeting giả lập | Kiểm tra action items và privacy warning. | Recipe action items. |
| Source tiếng Việt dài | Kiểm tra chunking, search, summary tiếng Việt. | Hybrid search + synthesis. |
| File có API key giả | Kiểm tra export/model-context scan. | Export rejection. |

## 8. API nội bộ, dữ liệu và cấu trúc repository

### 8.1. API endpoints cho MVP mở rộng

Repo hiện đã có nhiều API surface: notebooks, sources, notes, search, chat, source_chat, transformations, credentials, models, settings, insights, podcasts. MVP nên mở rộng theo hướng thêm layer workflow/security thay vì thay toàn bộ API.

| Endpoint đề xuất | Mục đích |
|---|---|
| `POST /api/inbox/items` | Thêm source mới vào Inbox từ file/url/text/note. |
| `PATCH /api/inbox/items/{id}` | Triage source: status, tags, notebooks. |
| `POST /api/context-packs` | Tạo context pack từ source/note/insight đã chọn. |
| `GET /api/context-packs/{id}` | Xem context, token budget, provider rules. |
| `POST /api/recipes/{id}/runs` | Chạy recipe transformation có trace. |
| `GET /api/recipes/runs/{id}` | Xem output, model, context, privacy report. |
| `POST /api/privacy/check` | Kiểm tra provider/context/export trước action. |
| `POST /api/exports` | Export notebook/context pack sang Markdown/JSON/Obsidian. |
| `GET /api/audit/actions/{id}` | Xem trace cho một AI action. |

### 8.2. Ví dụ ContextPack JSON

```json
{
  "name": "Local-first research plan",
  "notebook_id": "notebook:abc",
  "items": [
    {
      "type": "source",
      "id": "source:001",
      "scope": "selected_chunks"
    },
    {
      "type": "note",
      "id": "note:017",
      "scope": "full"
    }
  ],
  "token_budget": 12000,
  "allowed_provider_modes": ["local", "private-lan"],
  "citation_required": true
}
```

### 8.3. Ví dụ PrivacyReport JSON

```json
{
  "action_id": "act_001",
  "action_type": "run_recipe",
  "provider_mode": "local",
  "provider": "ollama",
  "model": "local-chat-model",
  "context_items": ["source:001", "note:017"],
  "secret_scan_status": "PASS",
  "citation_status": "PASS",
  "export_allowed": true,
  "warnings": []
}
```

### 8.4. Cấu trúc repository đề xuất

```text
open-notebook/
  api/
    routers/
      inbox.py                  # workflow inbox/triage mới
      context_packs.py          # context có thể tái sử dụng
      recipes.py                # router mới hoặc extension quanh transformations
      privacy.py                # privacy quality gate
      exports.py                # markdown/json/obsidian export
    *_service.py                # giữ style service hiện tại

  open_notebook/
    domain/
      context_pack.py           # domain object mới
      privacy_report.py         # domain object mới
      recipe_run.py             # domain object mới
    database/
      migrations/               # migrations cho metadata/status/trace
    graphs/
      personal_agent.py         # optional agent orchestration
    utils/
      privacy_scan.py           # secret/export/context scan

  frontend/
    src/app/(dashboard)/
      inbox/
      notebooks/[id]/
      studio/
      exports/
    src/components/
      privacy/
      inbox/
      context/
      studio/
    src/lib/api/
      inbox.ts
      context-packs.ts
      privacy.ts
      exports.ts

  docs/
    7-DEVELOPMENT/
      personal-local-private-build-plan.md
```

## 9. Roadmap triển khai: 72 giờ, 1 tuần và 6 tuần

### 9.1. Trình tự ưu tiên bắt buộc

| Quy tắc thực thi |
|---|
| Không bắt đầu bằng UI đẹp hoặc tính năng agent phức tạp. Bắt đầu bằng Gate 0 local deployment, local model, source ingest, search/ask và Privacy Quality Gate. Khi data boundary đã chứng minh được, mới mở rộng sang Inbox, Recipe, Studio và Export. |

| Giai đoạn | Khung effort | Công việc | Kết quả bắt buộc |
|---|---|---|---|
| Gate 0: Local baseline | 0-4 giờ | Chạy Docker Compose, SurrealDB, frontend/backend, đặt env secret. | App chạy ở localhost, không lộ secret. |
| Milestone A: Local AI | 4-12 giờ | Cấu hình Ollama/LM Studio, register model, test chat/embedding. | AI action local chạy được. |
| Milestone B: Source flow | 12-24 giờ | Tạo notebook, add source, embed/search, ask. | Có source -> search -> answer. |
| Milestone C: Privacy Gate | 24-36 giờ | Provider mode indicator, external block, secret scan cơ bản. | External action bị chặn nếu chưa opt-in. |
| Milestone D: Inbox + triage | 36-52 giờ | Source status, tags, inbox page, notebook assignment. | Có flow Inbox -> Notebook. |
| Milestone E: Recipe + export | 52-72 giờ | Summary/action items/writing brief, Markdown export. | Demo end-to-end có output portable. |

### 9.2. Phương án nếu có 1 tuần

| Thời điểm | Kết quả bàn giao trọng tâm |
|---|---|
| Ngày 1 | Gate 0; local deployment; env/security checklist; Ollama/LM Studio baseline. |
| Ngày 2 | Source ingest; notebook workspace; local embedding; search/ask happy path. |
| Ngày 3 | Privacy indicator; provider mode rules; basic secret scan; audit trace. |
| Ngày 4 | Inbox/triage; tags/status; source reader; note linking. |
| Ngày 5 | Recipe system; summary/claims/action items/writing brief. |
| Ngày 6 | Context packs; citation panel; Markdown/JSON export. |
| Ngày 7 | E2E tests; offline test; backup runbook; demo script. |

### 9.3. Phương án 6 tuần để dùng thật

| Tuần | Trọng tâm | Kết quả bàn giao |
|---|---|---|
| Tuần 1 | Audit + local security baseline | Capability spec, threat model, Docker/local model runbook. |
| Tuần 2 | Personal Cockpit | Rebuild dashboard, notebook workspace, source reader, privacy indicator. |
| Tuần 3 | Inbox + source lifecycle | Inbox, triage, tags, status, note/source linking. |
| Tuần 4 | Thinking Engine | Recipes, context packs, hybrid search, citation panel. |
| Tuần 5 | Output Studio | Writing workspace, templates, Markdown/JSON/Obsidian export. |
| Tuần 6 | Hardening | Tests, offline mode, backup/restore, security review, docs. |

### 9.4. Thứ tự experiment về model

| ID | Experiment | Câu hỏi cần trả lời | Quyết định |
|---|---|---|---|
| E1 | Ollama local chat | Local model có trả lời đủ tốt với source ngắn không. | Điều kiện core. |
| E2 | Local embedding | Search tiếng Việt/Anh có đủ dùng không. | Nếu fail, thử embedding model khác. |
| E3 | Long source RAG | Chunking/context builder có giữ citation đúng không. | Sửa retrieval trước UI polish. |
| E4 | External model opt-in | Warning/gate có đủ rõ và chặn đúng không. | Chỉ bật sau Privacy Gate. |
| E5 | Recipe quality | Summary/claims/action items có hữu ích không. | Chốt recipe library P1. |
| E6 | Export/Obsidian | Markdown/frontmatter có sạch không. | Chốt export format. |

## 10. Phân công vai trò, backlog Kanban và tiêu chí hoàn thành

### 10.1. Phân công nếu làm một mình

| Vai trò | Phạm vi chính | Kết quả bàn giao |
|---|---|---|
| Product Owner | Chốt workflow, ưu tiên P0/P1/P2, viết acceptance criteria. | Scope rõ, không trôi sang SaaS/bonus quá sớm. |
| Security Owner | Threat model, env, provider mode, export scan, backup. | Privacy Gate pass, checklist chạy được. |
| Backend/AI Owner | API, domain models, recipes, context packs, search/ask. | API chạy được, trace đầy đủ. |
| Frontend Owner | Cockpit, inbox, notebook workspace, citation panel, studio. | UX dùng được hằng ngày. |
| QA/Demo Owner | E2E, offline test, demo script, docs. | Demo ổn định, có runbook. |

Nếu chỉ một người làm, mỗi ngày nên có một block riêng cho security/test. Không để UI/agent feature kéo hết thời gian.

### 10.2. Backlog P0/P1/P2

| Mức | ID | Task | Acceptance |
|---|---|---|---|
| P0 | SEC-01 | Local env hardening | `.env.example`, encryption key, password/CORS notes, no hardcoded secret. |
| P0 | DEP-01 | Docker Compose local run | App + DB + volumes chạy ổn trên localhost. |
| P0 | AI-01 | Local provider setup | Ollama/LM Studio credential test pass, model registered. |
| P0 | SRC-01 | Source happy path | Add source -> extract -> embed/search. |
| P0 | ASK-01 | Local ask/chat | Ask trả lời từ source bằng local model. |
| P0 | SEC-02 | Provider mode indicator | UI/API biết `local`, `private-lan`, `external`. |
| P0 | SEC-03 | External provider block | External action cần explicit opt-in. |
| P0 | AUD-01 | AI action trace | Output lưu source/model/session/prompt hoặc recipe id. |
| P1 | INB-01 | Inbox | Source mới có status và triage UI. |
| P1 | TAG-01 | Tags/status metadata | Source/note lọc được theo tag/status. |
| P1 | RCP-01 | Recipe schema | Summary, claims, counterarguments, action items, glossary, writing brief. |
| P1 | CTX-01 | Context pack | Lưu context reusable với provider rules. |
| P1 | SRCH-01 | Citation panel | Search/answer mở được source/chunk liên quan. |
| P1 | EXP-01 | Markdown/JSON export | Export pass, không kèm secret/internal metadata. |
| P2 | OBS-01 | Obsidian vault export | Frontmatter và backlinks cơ bản. |
| P2 | DIG-01 | Daily digest | Tổng hợp source/note mới theo ngày. |
| P2 | POD-01 | Audio learning mode | Tạo podcast/audio từ research brief. |
| P2 | CLIP-01 | Web clipper | Gửi web page vào Inbox. |
| P2 | AGT-01 | Multi-agent workflow | Researcher/Critic/Writer trên context pack. |

### 10.3. Kanban phát triển phần mềm

| Backlog | Ready | In Progress | Review/Test | Done |
|---|---|---|---|---|
| P0: Chốt product persona cá nhân | Gate 0 local deployment checklist |  |  |  |
| P0: Threat model local-first | Docker Compose + env verification |  |  |  |
| P0: Provider mode policy | Ollama/LM Studio setup |  |  |  |
| P0: AI action trace schema | Source/search/ask happy path |  |  |  |
| P1: Inbox IA | Source status/tag migration plan |  |  |  |
| P1: Recipe library | Recipe schema + prompt versioning |  |  |  |
| P1: Context pack design | API contract for context packs |  |  |  |
| P1: Export formats | Markdown/JSON schema |  |  |  |
| P2: Daily digest | Digest prompt and schedule design |  |  |  |
| P2: Obsidian sync | Vault frontmatter mapping |  |  |  |
| P2: Web clipper | Security review for ingest endpoint |  |  |  |

## 11. Kiểm thử, benchmark và risk register

### 11.1. Test plan

| Loại test | Đối tượng | Tiêu chí | Ưu tiên |
|---|---|---|---|
| API integration | notebooks/sources/notes/search/transformations | Existing flows vẫn chạy sau khi thêm metadata. | P0 |
| Privacy unit test | provider mode, context rules, export rules | External action bị chặn khi chưa opt-in. | P0 |
| Secret scan test | fake API key/password/path trong source/note | Export/model context bị reject hoặc redact. | P0 |
| Local model test | Ollama/LM Studio chat + embedding | Không cần cloud API key. | P0 |
| E2E source flow | create notebook -> add source -> ask -> save note | Happy path chạy trong browser. | P0 |
| E2E recipe flow | source -> summary/action items -> note | Recipe lưu trace. | P1 |
| Export test | notebook/context pack -> Markdown/JSON | Không kèm hidden secret/internal metadata. | P1 |
| Offline test | Ngắt internet sau khi model đã có | Core workflow local vẫn chạy. | P1 |
| Backup/restore drill | surreal_data + notebook_data + encryption key | Restore được trên folder/máy khác. | P1 |

### 11.2. Benchmark nội bộ

| Benchmark | Bộ dữ liệu | Kết quả mong đợi |
|---|---|---|
| Ingest speed | 10 source nhỏ, 1 PDF dài, 1 markdown repo doc | Không crash, có extraction report. |
| Search relevance | 20 câu hỏi có đáp án trong source | Top results có source đúng. |
| Citation quality | 10 answer từ notebook | Claim chính có citation. |
| Local latency | 5 summary chạy local | Chấp nhận được cho workflow cá nhân. |
| Privacy gate | 5 tình huống external/secret/export | Gate pass/reject đúng. |
| Export cleanliness | 3 exports Markdown/JSON | Không secret, không raw debug trace. |

### 11.3. Risk register

| Rủi ro | Mức | Giảm thiểu | Phụ trách |
|---|---|---|---|
| Local model chất lượng thấp | Cao | Cho phép model presets; external optional sau Privacy Gate. | AI Owner |
| Embedding local search kém tiếng Việt | Cao | Benchmark nhiều embedding model; fallback text search + rerank local nếu cần. | Backend/AI |
| Người dùng vô tình gửi dữ liệu ra cloud | Rất cao | Provider mode indicator, opt-in, context preview, Privacy Gate. | Security |
| Secret bị export | Rất cao | Secret scan, export scan, git diff review, test fixtures. | Security |
| SurrealDB volume mất hoặc hỏng | Cao | Backup runbook, restore drill, volume path rõ. | Ops |
| Encryption key mất | Rất cao | Backup key riêng, cảnh báo trong setup docs. | Security |
| UI rebuild làm hỏng flow hiện có | Trung bình | Incremental routes, E2E happy path, không thay API vô tội vạ. | Frontend |
| Scope phình sang SaaS/agents/video | Cao | P0/P1/P2 gate, chỉ làm bonus sau MVP pass. | Product |
| Docker setup quá khó | Trung bình | `.env.example`, quick-start local, health checks. | Ops |
| Error logs lộ dữ liệu | Cao | Sanitize logs, không log full context/source. | Backend |

## 12. Kịch bản demo/pitch và checklist vận hành local

### 12.1. Demo 3 phút

| Thời lượng | Nội dung | Thông điệp trên màn hình |
|---|---|---|
| 0:00 - 0:25 | Pain point | Chat với tài liệu riêng rất hữu ích, nhưng dữ liệu cá nhân không nên rời máy theo mặc định. |
| 0:25 - 0:50 | Local setup | Mở app ở localhost, hiển thị local provider mode và Ollama/LM Studio model. |
| 0:50 - 1:20 | Ingest | Upload/paste một source, đưa vào Inbox, gắn tag và notebook. |
| 1:20 - 1:50 | Ask/Search | Hỏi một câu, answer có citation về source/chunk. |
| 1:50 - 2:20 | Recipe | Chạy summary hoặc action items bằng local model, lưu thành note. |
| 2:20 - 2:45 | Privacy Gate | Thử chọn external provider, hệ thống cảnh báo/đòi opt-in. |
| 2:45 - 3:00 | Export | Export Markdown/JSON sau khi secret/export scan pass. |

### 12.2. Checklist trước khi dùng hằng ngày

- [ ] `.env` local tồn tại và không nằm trong git.
- [ ] `OPEN_NOTEBOOK_ENCRYPTION_KEY` đã đặt và backup riêng.
- [ ] `OPEN_NOTEBOOK_PASSWORD` bật nếu truy cập ngoài localhost.
- [ ] `CORS_ORIGINS` không để wildcard khi deploy trong LAN/public.
- [ ] SurrealDB không expose internet.
- [ ] Ollama/LM Studio không expose internet.
- [ ] Local model và embedding model đã pull/download.
- [ ] App tạo được notebook và source.
- [ ] Ask/search chạy bằng local model.
- [ ] External provider mặc định disabled.
- [ ] Export scan chạy trước khi xuất file.
- [ ] Backup volumes đã được test.

### 12.3. Checklist trước khi commit

- [ ] Chạy `git status --short`.
- [ ] Review `git diff`.
- [ ] Không commit `.env`, database volume, uploaded files, generated exports.
- [ ] Không commit API key, password, token, credential, local path nhạy cảm.
- [ ] Docs không chứa secret thật.
- [ ] Tests liên quan đã chạy nếu có code change.
- [ ] Commit message theo conventional commits, ví dụ `docs: update local private build plan`.

## 13. Quyết định công nghệ cuối cùng

### 13.1. Stack đề xuất để bắt đầu code

| Lớp | Lựa chọn | Lý do ngắn |
|---|---|---|
| Frontend | Next.js + React + TypeScript + Tailwind/shadcn/ui | Repo đã có, phù hợp cockpit/chat/search/studio. |
| Backend | FastAPI + Pydantic | Repo đã có, hợp AI workflows và validation. |
| Database | SurrealDB | Đúng kiến trúc hiện tại, tránh migration lớn ở MVP. |
| Local LLM | Ollama hoặc LM Studio | Privacy-first, local/offline. |
| Local embedding | Ollama embedding model | Semantic search không cần cloud. |
| AI orchestration | Existing graphs/transformations + recipe layer mới | Tận dụng engine hiện có. |
| Privacy Gate | Backend utility mới + UI indicator | Cần để bảo mật dữ liệu cá nhân. |
| Export | Markdown + JSON trước, Obsidian sau | Portable, kiểm soát dễ. |
| Deployment | Docker Compose local | Setup nhanh, dễ backup. |
| Kiểm thử | Pytest, Vitest, Playwright | Repo đã có Python/frontend test patterns. |

### 13.2. Kết luận ra quyết định về cloud model

| Quyết định |
|---|
| Cloud model không phải dependency của MVP. Bản local/private phải hoàn thành luồng ingest, search, ask, recipe và export mà không cần API key external. Cloud provider chỉ là nhánh nâng cấp chất lượng, được bật bằng opt-in, có cảnh báo rõ và đi qua Privacy Quality Gate. |

### 13.3. Việc bắt đầu ngay

1. Chạy Gate 0: Docker Compose, encryption key, local model, source/search/ask.
2. Ghi lại local runbook và backup checklist.
3. Thêm provider mode model: `local`, `private-lan`, `external`.
4. Thêm Privacy Quality Gate tối thiểu cho external action và export.
5. Rebuild dashboard thành Personal Cockpit.
6. Làm Inbox + source status/tag.
7. Làm recipe system trên nền transformations hiện có.
8. Làm citation panel và context pack.
9. Làm Markdown/JSON export.
10. Chạy E2E: create notebook -> add source -> ask -> save note -> export.

## 14. Tài liệu phát triển hợp nhất bằng tiếng Việt

Phần này biên dịch và tái cấu trúc toàn bộ nội dung từ bộ tài liệu `docs/7-DEVELOPMENT/` vào một tài liệu điều hành duy nhất. Mục tiêu là khi phát triển bản local-private, người đọc không cần mở nhiều file để nắm các quy tắc nền: architecture, API, coding standards, contributing workflow, design principles, setup, maintainer workflow, quick start, security và testing.

### 14.1. Điều hướng tài liệu phát triển

| Tài liệu nguồn | Nội dung đã hợp nhất |
|---|---|
| `index.md` | Cách chọn đường đọc: contributor, security, architecture, maintainer. |
| `architecture.md` | Kiến trúc 3 lớp, workflow LangGraph, integration pattern, database schema, extension points. |
| `api-reference.md` | Authentication, API flow, endpoint groups, pagination, filtering, async jobs, streaming, upload, error handling. |
| `code-standards.md` | Chuẩn Python, FastAPI, SurrealDB, TypeScript, code quality và code review checklist. |
| `contributing.md` | Issue-first workflow, bug reports, feature requests, pull requests, commit messages. |
| `design-principles.md` | Tầm nhìn dự án, privacy-first, simplicity, API-first, multi-provider, extensibility, async-first. |
| `development-setup.md` | Điều kiện chuẩn bị, clone, dependencies, env vars, SurrealDB, migrations, API, frontend, tools, troubleshooting. |
| `maintainer-guide.md` | Issue triage, labels, PR review, communication templates, best practices. |
| `quick-start.md` | Setup nhanh cho developer. |
| `security.md` | SurrealQL injection, SSTI, path traversal, auth, CORS, secrets, security checklist. |
| `testing.md` | Test philosophy, structure, categories, commands, fixtures, best practices, coverage, async tests. |

### 14.2. Mục lục phát triển - nên đọc gì trước

Nếu muốn contribute code, bắt đầu với contributing workflow, sau đó đọc quick start, development setup, code standards và testing.

Nếu muốn hiểu security, đọc security guidelines trước: database query safety, template rendering safety, file handling safety, secrets management, CORS và security review checklist.

Nếu muốn hiểu architecture, đọc kiến trúc 3 lớp: frontend Next.js, FastAPI backend, SurrealDB database, LangGraph workflows và AI provider integration.

Nếu đang maintain dự án, đọc maintainer guide: issue triage, PR review, feedback templates, cách bảo vệ project vision.

Ưu tiên phát triển hiện tại của repo:

1. Frontend enhancement: cải thiện Next.js/React UI và real-time updates.
2. Performance: tối ưu async processing và caching.
3. Kiểm thử: mở rộng coverage cho các component quan trọng.
4. Documentation: thêm API examples và developer guides.
5. Integrations: thêm content sources và AI providers.

### 14.3. Kiến trúc hệ thống

Open Notebook đi theo kiến trúc ba lớp rõ ràng:

```text
Browser
  |
  v
Next.js Frontend
  |
  v
FastAPI Backend
  |
  v
SurrealDB
```

Frontend chịu trách nhiệm render notebooks, sources, notes, chat sessions, podcast screens, settings và các UI flow. Stack chính là Next.js, React, TypeScript, Zustand, TanStack Query, Tailwind CSS và shadcn/ui. TanStack Query quản lý server state; Zustand quản lý client/global state.

API backend dùng FastAPI, Pydantic, Loguru, async/await và pytest. API layer nhận request, validate payload, gọi service/domain/repository, invoke LangGraph workflow khi cần, rồi trả response JSON. Backend cũng chạy migrations khi startup và có middleware cho auth/CORS.

Database dùng SurrealDB. Đây là multi-model database hỗ trợ graph relationships, full-text search và vector embeddings. Các bảng/lớp dữ liệu chính gồm notebook, source, source_embedding, note, chat_session, transformation, source_insight, reference và artifact.

Các workflow LangGraph chính:

| Workflow | File | Trách nhiệm |
|---|---|---|
| Source Processing | `open_notebook/graphs/source.py` | Process source, extract content, chunk, embed, lưu metadata. |
| Chat | `open_notebook/graphs/chat.py` | Chat với context đã chọn. |
| Ask | `open_notebook/graphs/ask.py` | RAG-style retrieval và tổng hợp answer. |
| Transformation | `open_notebook/graphs/transformation.py` | Chạy prompt transformation để tạo insight. |
| Prompt | `open_notebook/graphs/prompt.py` | Xử lý prompt template và model invocation. |

Các design patterns hiện có cần giữ:

- Domain-Driven Design: domain models chứa business logic; API/service chỉ điều phối.
- Async-first architecture: tránh blocking operation trong request path.
- Service pattern: API routers mỏng, business orchestration nằm ở service.
- Streaming pattern: dùng streaming response cho luồng AI dài.
- Job queue pattern: dùng async job cho source processing, embedding rebuild, podcast generation.
- Repository pattern: encapsulate database access sau interface ổn định.

Những điểm cần lưu ý:

- API startup sẽ chạy migrations; nếu migration fail thì API phải fail fast.
- Database operations nên dùng parameterized queries, không string interpolation với user input.
- LangGraph workflows cần trace context và model để debug.
- File uploads cần validate type, size, path và không trust filename.
- Performance bottleneck thường nằm ở source extraction, embedding generation, long-context model call và database query thiếu index.

### 14.4. API reference đã Việt hóa

API hiện tại dùng REST surface quanh các resource chính:

| Nhóm API | Mục đích |
|---|---|
| Notebooks | CRUD notebooks, archive, list counts. |
| Sources | Upload/add/process/list/filter sources. |
| Notes | CRUD notes, link notes to notebooks. |
| Search | Text search, vector search, ask flow. |
| Chat | Notebook chat sessions và messages. |
| Source Chat | Chat trực tiếp với một source. |
| Transformations | CRUD transformations, run transformations. |
| Models | Register/discover models, default models và provider availability. |
| Credentials | Lưu/test credentials đã encrypt. |
| Settings | App settings, default prompts, defaults. |
| Embeddings | Embed item, rebuild embeddings. |
| Podcasts | Podcast generation, episode/speaker profiles. |

Authentication hiện tại dùng password/Bearer token ở môi trường cần bảo vệ. Trong development local, một số endpoint health/docs/config có thể được exclude khỏi auth. Production phải bật password, CORS cụ thể và encryption key.

Common API patterns:

Pagination:

```bash
curl "http://localhost:5055/api/sources?limit=20&offset=0"
```

Filtering/sorting:

```bash
curl "http://localhost:5055/api/sources?notebook_id=notebook:abc&sort=created_desc"
```

Async operations:

```bash
curl -X POST "http://localhost:5055/api/sources/process" \
  -H "Content-Type: application/json" \
  -d '{"source_id":"source:src001","async_processing":true}'
```

Streaming response dùng cho AI answer nhiều bước. Client cần parse từng event/chunk thay vì chờ response hoàn chỉnh.

Multipart upload dùng cho file sources:

```bash
curl -X POST "http://localhost:5055/api/sources/upload" \
  -H "Authorization: Bearer $OPEN_NOTEBOOK_PASSWORD" \
  -F "file=@document.pdf"
```

Status codes phổ biến:

| Code | Ý nghĩa |
|---|---|
| 200 | Request thành công. |
| 201 | Resource được tạo. |
| 400 | Input không hợp lệ. |
| 401 | Thiếu hoặc sai authentication. |
| 404 | Resource không tồn tại. |
| 413 | File upload quá lớn. |
| 422 | Validation error từ Pydantic. |
| 500 | Lỗi server không mong muốn. |

Production considerations:

- Bật authentication.
- Giới hạn CORS.
- Validate file uploads.
- Không trả raw exception cho client.
- Log đủ context server-side nhưng không log secret.
- Thêm rate limiting nếu mở app ra LAN/public.

### 14.5. Code standards

Python code phải format bằng Ruff, có type hints rõ ràng và ưu tiên async/await nhất quán.

Ví dụ tốt:

```python
async def get_notebook(notebook_id: str) -> Notebook:
    notebook = await Notebook.get(notebook_id)
    if notebook is None:
        raise NotFoundError(f"Notebook not found: {notebook_id}")
    return notebook
```

Tránh trộn sync và async:

```python
# Không nên: blocking call trong async function
async def bad_handler():
    result = requests.get("https://example.com")
    return result.json()
```

Error handling:

- Bắt lỗi ở boundary phù hợp.
- Trả user-friendly message cho UI.
- Log chi tiết ở server.
- Không swallow exception âm thầm.
- Không để error message lộ secret, raw query, credential hoặc local path nhạy cảm.

Docstring nên theo kiểu Google-style cho function phức tạp hoặc public API:

```python
async def create_note(title: str, content: str, notebook_id: str | None = None) -> Note:
    """Tạo note mới và optional link vào notebook.

    Args:
        title: Tiêu đề note.
        content: Nội dung note.
        notebook_id: Notebook cần link, nếu có.

    Returns:
        Note vừa tạo.

    Raises:
        NotFoundError: Nếu notebook_id không tồn tại.
    """
```

FastAPI standards:

- Router chỉ nên nhận request, validate, gọi service và return response.
- Request/response models dùng Pydantic.
- Business logic không nằm trực tiếp trong route handler.
- Endpoint cần có summary/description đủ rõ cho OpenAPI docs.

SurrealDB standards:

- Dùng parameterized queries.
- Không đưa user input trực tiếp vào query string.
- Migration phải có file up/down khi phù hợp.
- Data access nên đi qua repository/domain method.

TypeScript standards:

- Dùng type/interface rõ cho API payload.
- Component nhỏ, props rõ.
- Error state và loading state phải được xử lý.
- API client nên tập trung trong `frontend/src/lib/api/`.

Code review checklist:

- Code có readable naming.
- Không hardcode secret.
- Input được validate ở system boundary.
- Async code không block event loop.
- Error handling đầy đủ.
- Tests phù hợp với risk.
- Không phá existing API contract.

### 14.6. Workflow đóng góp

Repo đi theo issue-first workflow. Trước khi làm feature lớn hoặc behavior change, nên mở issue hoặc thảo luận để tránh làm sai hướng.

Bug report tốt nên có:

- Môi trường chạy.
- Bước reproduce.
- Hành vi mong đợi.
- Hành vi thực tế.
- Logs/screenshot nếu có.
- Version/commit liên quan.

Feature request tốt nên có:

- User problem.
- Proposed solution.
- Alternative đã cân nhắc.
- Scope rõ: MVP hay bonus.
- Rủi ro bảo mật/compatibility.

Pull request flow:

1. Fork repo.
2. Clone fork.
3. Add upstream remote.
4. Tạo branch theo feature/fix.
5. Code theo standards.
6. Chạy tests/lint/typecheck liên quan.
7. Mở PR, link issue, mô tả change và test plan.

Commit message nên theo conventional commits:

```text
feat: add local provider mode indicator
fix: prevent external provider calls without opt-in
docs: translate local private build plan to Vietnamese
test: cover privacy export gate
```

PR review expectations:

- Reviewer tập trung correctness, security, maintainability và tests.
- Contributor phản hồi rõ ràng, không force-push gây mất context nếu không cần.
- Breaking changes phải có migration path hoặc giải thích rõ.

### 14.7. Design principles

Tầm nhìn dự án: Open Notebook là privacy-focused AI research assistant, giúp người dùng kiểm soát dữ liệu, provider và workflow tri thức.

Open Notebook là:

- Self-hosted capable.
- Privacy-first.
- Multi-provider.
- API-first.
- Extensible.
- Tập trung vào research, notes, sources, chat, transformations và podcasts.

Open Notebook không phải:

- SaaS bắt buộc.
- Closed ecosystem.
- Tool chỉ cho một provider.
- App UI đẹp nhưng thiếu API/automation.

Nguyên tắc thiết kế cốt lõi:

1. Privacy first: dữ liệu thuộc về người dùng, provider choice do người dùng kiểm soát.
2. Simplicity over features: tính năng mới phải giải quyết workflow thật.
3. API-first architecture: mọi capability quan trọng nên có API.
4. Multi-provider flexibility: không lock vào một model/provider.
5. Extensibility through standards: mở rộng bằng API, schemas, prompts, transformations.
6. Async-first for performance: long-running tasks phải async/job-based.

UI/UX principles:

- Tập trung vào content, không làm UI chrome lấn át tài liệu.
- Progressive disclosure: chỉ hiện advanced controls khi cần.
- Responsive và fast: loading/error/empty states phải rõ.

Technical principles:

- Separation of concerns rõ giữa frontend, API, domain, repository, AI workflows.
- Type safety và validation ở boundary.
- Test những hành vi quan trọng, không chase 100% coverage vô nghĩa.
- Database là source of truth cho persisted state.

Anti-patterns cần tránh:

- Feature creep.
- Premature optimization.
- Over-engineering.
- Breaking changes không có migration path.
- UI-only feature không có API support.
- External provider mặc định cho dữ liệu riêng.

### 14.8. Thiết lập môi trường phát triển

Điều kiện chuẩn bị:

- Python 3.11+.
- `uv` hoặc `pip`.
- Node.js và npm cho frontend.
- Docker cho SurrealDB/Ollama nếu chạy container.
- Git.

Clone và setup:

```bash
git clone <your-fork-url>
cd open-notebook
git remote add upstream https://github.com/lfnovo/open-notebook.git
```

Install Python dependencies:

```bash
uv sync --extra dev
```

Hoặc dùng pip nếu cần:

```bash
pip install -e ".[dev]"
```

Environment variables tối thiểu:

```bash
cp .env.example .env

SURREAL_URL=ws://localhost:8000/rpc
SURREAL_USER=root
SURREAL_PASSWORD=root
SURREAL_NAMESPACE=open_notebook
SURREAL_DATABASE=open_notebook

OPEN_NOTEBOOK_ENCRYPTION_KEY=change-this-to-a-secret
OPEN_NOTEBOOK_PASSWORD=change-this-if-needed
```

Start SurrealDB bằng Docker:

```bash
docker run --rm -p 8000:8000 surrealdb/surrealdb:v2 \
  start --user root --pass root --bind 0.0.0.0:8000 memory
```

Hoặc persistent storage:

```bash
docker run --rm -p 8000:8000 -v ./surreal_data:/mydata surrealdb/surrealdb:v2 \
  start --user root --pass root --bind 0.0.0.0:8000 rocksdb:/mydata/mydatabase.db
```

Start API:

```bash
uv run uvicorn api.main:app --host 0.0.0.0 --port 5055 --reload
```

Start frontend:

```bash
cd frontend
npm install
npm run dev
```

Verification:

- API health chạy ở `http://localhost:5055/health`.
- API docs chạy ở `http://localhost:5055/docs`.
- Frontend chạy ở `http://localhost:3000` hoặc port project đang dùng.

Code quality commands:

```bash
uv run ruff check . --fix
uv run mypy .
uv run pytest
uv run pytest --cov=open_notebook
```

Troubleshooting:

- `Connection refused` với SurrealDB: kiểm tra container/process port 8000.
- `Address already in use`: tìm process đang dùng port và đổi port hoặc kill process.
- Module not found: reinstall dependencies bằng `uv sync --extra dev`.
- Migration failures: kiểm tra env DB, migration version và logs startup.

Optional local Ollama:

```bash
ollama pull qwen3
ollama pull mxbai-embed-large
```

### 14.9. Hướng dẫn maintainer

Khi có issue mới:

1. Đọc kỹ mô tả.
2. Kiểm tra duplicate.
3. Gắn label phù hợp.
4. Hỏi thêm thông tin nếu thiếu reproduce steps.
5. Đóng issue nếu không align vision hoặc không actionable.

Labels nên dùng:

- `bug`: lỗi có thể reproduce.
- `enhancement`: cải tiến/tính năng.
- `documentation`: docs.
- `good first issue`: phù hợp contributor mới.
- `help wanted`: cần cộng đồng hỗ trợ.
- `security`: vấn đề bảo mật.
- `question`: câu hỏi/hỗ trợ.

PR initial review checklist:

- Có issue liên quan chưa.
- Scope có đúng không.
- Tests có đủ không.
- Docs có cần update không.
- Có migration hoặc backward compatibility note không.
- Có rủi ro security không.

Code review process:

1. Review correctness trước.
2. Review security.
3. Review maintainability.
4. Review tests.
5. Review docs.
6. Góp ý cụ thể, có file/line/context.

Communication principles:

- Tử tế và tôn trọng.
- Rõ ràng, trực tiếp.
- Consistent với contributor khác nhau.
- Bảo vệ project vision.
- Responsive nhưng không merge vội.

Các tình huống thường gặp:

- Code tốt nhưng approach sai: cảm ơn, giải thích vì sao không fit architecture, đề xuất hướng khác.
- PR không có issue: yêu cầu link issue hoặc tạo issue trước nếu scope lớn.
- Feature request lệch vision: đóng với giải thích ngắn và lịch sự.
- Contributor không phản hồi: mark stale rồi đóng nếu quá hạn.
- Breaking change không thảo luận: yêu cầu migration path hoặc chia nhỏ PR.

### 14.10. Quick start cho developer

Luồng nhanh:

```bash
git clone <your-fork-url>
cd open-notebook
uv sync --extra dev
```

Chạy services:

```bash
# Terminal 1: database
docker run --rm -p 8000:8000 surrealdb/surrealdb:v2 \
  start --user root --pass root --bind 0.0.0.0:8000 memory

# Terminal 2: API
uv run uvicorn api.main:app --host 0.0.0.0 --port 5055 --reload

# Terminal 3: frontend
cd frontend
npm install
npm run dev
```

Verify:

```bash
curl http://localhost:5055/health
open http://localhost:5055/docs
```

Common commands:

```bash
uv run pytest
uv run ruff check . --fix
uv run mypy .
docker compose up
```

Nếu port 5055 bận:

```bash
lsof -i :5055
uv run uvicorn api.main:app --port 5056
```

Nếu SurrealDB không kết nối được:

```bash
docker ps
docker restart surrealdb
```

### 14.11. Hướng dẫn bảo mật

Reporting vulnerabilities:

- Không public issue nếu chứa exploit hoặc dữ liệu nhạy cảm.
- Báo riêng cho maintainer theo kênh phù hợp.
- Cung cấp bước reproduce, impact và mitigation nếu có.

SurrealQL injection:

Dùng parameterized queries:

```python
query = "SELECT * FROM source WHERE id = $source_id"
result = await db.query(query, {"source_id": source_id})
```

Không interpolate user input bằng f-string:

```python
# Không an toàn
query = f"SELECT * FROM source WHERE title = '{user_title}'"
```

Với các clause khó parameterize như `ORDER BY`, dùng allowlist:

```python
allowed_sort_fields = {"created", "updated", "title"}
if sort_field not in allowed_sort_fields:
    raise InvalidInputError("Invalid sort field")
```

Template rendering:

- Dùng sandboxed environment khi render template từ input có thể chỉnh.
- Không expose dangerous globals/functions.
- Không render template tùy ý từ user nếu không có sandbox.

File handling:

- Strip directory components khỏi filename.
- Validate resolved path nằm trong target directory.
- Không trust path từ user.
- Giới hạn file size/type.
- Không cho path traversal như `../../secret`.

Ví dụ path validation:

```python
from pathlib import Path

target_dir = Path("/app/data/uploads").resolve()
candidate = (target_dir / user_filename).resolve()
if not candidate.is_relative_to(target_dir):
    raise InvalidInputError("Invalid file path")
```

Authentication và CORS:

- Bật password protection nếu deployment vượt localhost.
- Không để wildcard CORS trong production.
- Không expose API docs publicly nếu deployment nhạy cảm.

Secrets management:

- `OPEN_NOTEBOOK_ENCRYPTION_KEY` bắt buộc cho credential storage.
- Không commit `.env`.
- Không log API keys/password/token.
- Nếu secret bị lộ, rotate ngay.

Checklist review bảo mật:

- User input đã validate.
- Database query parameterized.
- File path an toàn.
- Template rendering an toàn.
- CORS giới hạn.
- Auth bật khi cần.
- Secrets không hardcoded.
- Error message không lộ sensitive data.

### 14.12. Hướng dẫn kiểm thử

Triết lý kiểm thử:

Test behavior quan trọng, không test implementation detail vô nghĩa. Ưu tiên những thứ có thể gây mất dữ liệu, rò rỉ dữ liệu, hỏng workflow hoặc phá API contract.

Nên test:

- Domain logic.
- API endpoints.
- Database operations.
- Error handling.
- Ranh giới security/privacy.
- Async workflows.
- Critical UI interactions.

Không nên test:

- Internal implementation không ảnh hưởng behavior.
- Third-party library behavior.
- Snapshot lớn dễ vỡ nếu không có giá trị.
- 100% coverage bằng tests vô nghĩa.

Test categories:

Unit tests:

- Test function/class nhỏ.
- Mock dependency bên ngoài.
- Nhanh, deterministic.

Integration tests:

- Test nhiều component cùng hoạt động.
- Có thể chạm database test.
- Xác minh repository/service/API phối hợp đúng.

API tests:

- Gọi endpoint.
- Kiểm tra status code, payload, error shape.
- Test auth, validation, pagination, async jobs.

Database tests:

- CRUD.
- Query behavior.
- Migration assumptions.
- Relationship integrity.

Commands:

```bash
# Chạy toàn bộ tests
uv run pytest

# Chạy một file
uv run pytest tests/test_sources_api.py

# Chạy một test function
uv run pytest tests/test_sources_api.py::test_create_source

# Coverage
uv run pytest --cov=open_notebook

# Verbose
uv run pytest -v

# Hiển thị print/log
uv run pytest -s
```

Fixtures:

```python
import pytest

@pytest.fixture
async def notebook():
    notebook = Notebook(name="Test", description="")
    await notebook.save()
    yield notebook
    await notebook.delete()
```

Best practices:

- Test name phải mô tả behavior.
- Dùng docstring cho test phức tạp.
- Test edge cases.
- Assertion cụ thể, không quá rộng.
- Test cả success và failure paths.
- Tests độc lập, không phụ thuộc state của test khác.
- Dùng fixtures cho setup lặp lại.

Ví dụ test name tốt:

```python
async def test_create_note_links_to_notebook_when_notebook_id_provided():
    """Note mới phải được link vào notebook khi notebook_id hợp lệ."""
```

Async test pattern:

```python
@pytest.mark.asyncio
async def test_async_operation():
    result = await some_async_function()
    assert result is not None
```

Concurrent operations:

```python
@pytest.mark.asyncio
async def test_concurrent_notebook_creation():
    tasks = [create_notebook(f"Notebook {i}", "") for i in range(10)]
    notebooks = await asyncio.gather(*tasks)
    assert len(notebooks) == 10
    assert all(n.id for n in notebooks)
```

Common testing errors:

- `event loop is closed`: dùng async fixture đúng cách.
- `object is not awaitable`: kiểm tra hàm nào là async, hàm nào không.
- Database state leak: cleanup fixture hoặc transaction isolation.
- Flaky tests: tránh phụ thuộc time/network/external service nếu không mock.

Coverage goals:

- Aim 70%+ overall coverage cho repo hiện tại.
- 90%+ cho critical business logic.
- Với bản local-private, privacy gate, export scan, provider mode và credential handling nên có coverage cao hơn mức trung bình.

## Phụ lục A. Ví dụ cấu hình local, dữ liệu và API

### A.1. `.env` local tối thiểu

```bash
OPEN_NOTEBOOK_ENCRYPTION_KEY=change-this-to-a-long-random-secret
OPEN_NOTEBOOK_PASSWORD=change-this-if-accessible-beyond-localhost
CORS_ORIGINS=http://localhost:8502

SURREAL_URL=ws://surrealdb:8000/rpc
SURREAL_USER=root
SURREAL_PASSWORD=root
SURREAL_NAMESPACE=open_notebook
SURREAL_DATABASE=open_notebook

DEFAULT_PROVIDER_MODE=local
ALLOW_EXTERNAL_PROVIDERS=false
```

### A.2. Docker Compose hardening notes

```yaml
services:
  surrealdb:
    # Ưu tiên internal Docker network cho local usage bình thường.
    # Không expose port này ra internet.
    ports:
      - "127.0.0.1:8000:8000"

  open_notebook:
    ports:
      - "127.0.0.1:8502:8502"
      - "127.0.0.1:5055:5055"

  ollama:
    # Giữ local trừ khi chủ động dùng private LAN model server.
    ports:
      - "127.0.0.1:11434:11434"
```

### A.3. Tạo context pack

```http
POST /api/context-packs
```

```json
{
  "name": "Weekly research synthesis",
  "notebook_id": "notebook:weekly",
  "source_ids": ["source:001", "source:002"],
  "note_ids": ["note:003"],
  "allowed_provider_modes": ["local"],
  "citation_required": true
}
```

Phản hồi:

```json
{
  "context_pack_id": "ctx_001",
  "status": "ready",
  "estimated_tokens": 7400,
  "privacy_status": "PASS"
}
```

### A.4. Chạy recipe

```http
POST /api/recipes/writing-brief/runs
```

```json
{
  "context_pack_id": "ctx_001",
  "model_id": "model:local-chat",
  "provider_mode": "local",
  "output": {
    "save_as_note": true,
    "notebook_id": "notebook:weekly"
  }
}
```

Phản hồi:

```json
{
  "run_id": "run_001",
  "output_note_id": "note:brief_001",
  "privacy_report_id": "privacy:001",
  "status": "PASS"
}
```

### A.5. Request export

```http
POST /api/exports
```

```json
{
  "target": {
    "type": "notebook",
    "id": "notebook:weekly"
  },
  "format": "markdown",
  "include_sources": false,
  "include_ai_trace": true,
  "scan_before_export": true
}
```

Phản hồi:

```json
{
  "export_id": "exp_001",
  "status": "PASS",
  "artifact_path": "/app/data/exports/notebook-weekly.md",
  "warnings": []
}
```

## Phụ lục B. Nguồn tham khảo trong repo

| Ref | File | Căn cứ sử dụng |
|---|---|---|
| R1 | `README.md` | Tính năng chính: privacy-first, multi-model, notebooks, sources, notes, search, chat, transformations, podcasts. |
| R2 | `docs/7-DEVELOPMENT/architecture.md` | Kiến trúc ba lớp: Next.js frontend, FastAPI backend, SurrealDB database. |
| R3 | `docs/0-START-HERE/quick-start-local.md` | Local/private quick start với Ollama và Docker Compose. |
| R4 | `docs/5-CONFIGURATION/security.md` | Encryption key, password protection, CORS/security notes. |
| R5 | `docs/5-CONFIGURATION/ollama.md` | Ollama setup, network scenarios, model recommendations. |
| R6 | `docker-compose.yml` | Baseline services, ports, volumes, environment variables. |
| R7 | `api/main.py` | FastAPI startup, CORS, auth middleware, migrations, exception handling. |
| R8 | `api/models.py` | Existing Pydantic schemas for notebooks, search, models, transformations, notes, embeddings. |
| R9 | `frontend/package.json` | Frontend stack and test scripts. |
| R10 | `frontend/src/app/(dashboard)` | Các dashboard routes hiện tại cho notebooks, sources, search, settings, transformations, podcasts. |
| R11 | `docs/7-DEVELOPMENT/api-reference.md` | API behavior, common patterns, error handling và production considerations. |
| R12 | `docs/7-DEVELOPMENT/code-standards.md` | Coding conventions, async patterns, FastAPI/DB standards. |
| R13 | `docs/7-DEVELOPMENT/contributing.md` | Issue-first workflow, PR process và commit conventions. |
| R14 | `docs/7-DEVELOPMENT/design-principles.md` | Tầm nhìn dự án, privacy-first và anti-patterns. |
| R15 | `docs/7-DEVELOPMENT/development-setup.md` | Local dev setup, troubleshooting và service commands. |
| R16 | `docs/7-DEVELOPMENT/maintainer-guide.md` | Issue triage, PR review và communication templates. |
| R17 | `docs/7-DEVELOPMENT/security.md` | Hướng dẫn security cho query, template, file, auth, CORS và secrets. |
| R18 | `docs/7-DEVELOPMENT/testing.md` | Triết lý testing, commands, fixtures, async patterns và coverage goals. |

Ghi chú về tính chính xác và thay đổi theo thời gian:

Model local, provider support, API shape và frontend routes có thể thay đổi theo phiên bản Open Notebook. Trước khi bắt đầu code, chạy lại Gate 0 trên branch hiện tại, ghi lại commit SHA, model IDs, local hardware, Docker version và kết quả test thực tế.
