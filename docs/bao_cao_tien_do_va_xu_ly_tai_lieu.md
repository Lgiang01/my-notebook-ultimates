# Báo cáo Tiến độ Hệ thống & Quy trình Xử lý Tài liệu Đầu vào

Tài liệu này tổng hợp tiến độ thực tế so với kế hoạch tổng thể của dự án **My Notebook**, danh sách các chức năng đã hoàn thiện và cơ chế xử lý tài liệu đầu vào (Ingestion & Processing Pipeline) chạy hoàn toàn cục bộ (Local-Only).

---

## 1. Tiến độ so với Kế hoạch Tổng thể

So với kế hoạch phát triển được đề ra trong [personal-local-private-build-plan.md](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/docs/personal-local-private-build-plan.md), hệ thống hiện tại đã hoàn thành **100% các chức năng cốt lõi của Giai đoạn MVP (bao gồm P0 & P1)** và vượt qua đợt **Hardening & Security Refactor** (vá sạch toàn bộ các lỗ hổng bảo mật).

Hệ thống đã được cấu hình hoạt động ở chế độ **Local-Only 100%** nhằm bảo vệ dữ liệu tuyệt đối:
* **Vô hiệu hóa Cloud AI:** Loại bỏ toàn bộ các kết nối API, logic model discovery, key provider của các bên thứ ba trực tuyến (OpenAI, Anthropic, Google GenAI, Groq, Mistral, DeepSeek...).
* **Khóa cứng cục bộ:** Chỉ chấp nhận kết nối local AI model từ **Ollama** và các **cổng OpenAI-Compatible local** (như LM Studio/vLLM chạy offline).

---

## 2. Các chức năng đã hoàn thiện

* **Hộp thư & Phân loại (Inbox & Triage):** Nạp tài liệu tự động qua Bookmarklet Web Clipper (được bảo mật bằng API Clipper Token động). Người dùng có thể triage (phân loại), gắn tags và đưa sources vào các Notebook mục tiêu.
* **Không gian làm việc (Notebook Workspace):** Quản lý cấu trúc Notebook $\rightarrow$ Sources (Tài liệu gốc) $\rightarrow$ Notes (Ghi chú tự biên soạn hoặc do AI sinh ra).
* **Gói ngữ cảnh (Context Packs):** Chọn lọc thủ công các tài liệu/ghi chú làm ranh giới ngữ cảnh (context window) đầu vào để gửi cho AI, tránh rò rỉ dữ liệu hoặc tràn context.
* **AI Recipes (Transformations):** Các tác vụ tóm tắt (Summary), trích xuất luận điểm (Claims), hành động (Action Items), bảng thuật ngữ (Glossary), dàn bài (Writing Brief) chạy qua LangGraph workflow cục bộ.
* **Chốt chặn Bảo mật (Privacy Quality Gate):** Quét phát hiện và tự động che mờ (`redact`) 12 loại secrets nhạy cảm trước khi nạp vào model, chặn đứng 100% kết nối ra cloud AI bên ngoài.
* **Xuất bản An toàn (Safe Export):** Xuất dữ liệu ra file Markdown, JSON, ZIP (tương thích Obsidian Vault) chạy bất đồng bộ trong thread pool (`anyio`), bắt buộc scrub metadata bảo mật (`cleanMetadata` luôn bật).
* **Database & Frontend Cockpit:** Tích hợp connection pooling và atomic migrations cho SurrealDB; cấu hình ESLint đầy đủ, chống XSS bằng URL allowlist, loại bỏ hoàn toàn memory leaks, và tối ưu hóa Accessibility (a11y tags) trên Cockpit UI.

---

## 3. Quy trình xử lý tài liệu đầu vào (Ingestion & Processing Pipeline)

Quy trình nạp và xử lý tài liệu đầu vào được thiết kế an toàn và tối ưu cho local-first:

### Bước 1: Trích xuất nội dung (Text Extraction)
* Khi tài liệu được tải lên hoặc nạp qua Clipper (PDF, Text, URL trang web, Audio, YouTube...), hàm `extract_content` của thư viện `content_core` sẽ tự động nhận diện định dạng và phân tích để trích xuất ra văn bản thô (`full_text`).
* Đối với tài liệu âm thanh (Audio/Video), nếu hệ thống được cấu hình mô hình Speech-to-Text (STT) cục bộ trong Settings, nó sẽ tự động chạy transcription offline để chuyển giọng nói thành văn bản.

### Bước 2: Tạo Vector Embeddings cục bộ (Chunking & Vectorization)
* Sau khi trích xuất văn bản thô thành công, hệ thống đẩy một background job có tên `"embed_source"` (thông qua database queue pattern của `surreal_commands`).
* Job này sẽ tự động chia nhỏ tài liệu thành các đoạn văn bản (chunks) hợp lý và gửi tới **local embedding model** của Ollama (ví dụ: `mxbai-embed-large` hoặc `nomic-embed`) để tạo ra các vector embeddings.
* Các vector và text chunks này được lưu trữ trực tiếp vào bảng `source_embedding` trong SurrealDB.

### Bước 3: Tìm kiếm ngữ cảnh & RAG (Semantic Hybrid Search)
* Khi người dùng đặt câu hỏi (Ask) hoặc chat với tài liệu, hệ thống sẽ thực hiện truy vấn vector search cục bộ thông qua hàm custom SurrealQL (`fn::vector_search` kết hợp với full-text search `fn::text_search`).
* Truy vấn này tìm ra các text chunks có độ tương đồng cao nhất làm ngữ cảnh đưa vào local model, đảm bảo kết quả trả lời chính xác, có citation (nguồn trích dẫn rõ ràng) mà không cần internet.
