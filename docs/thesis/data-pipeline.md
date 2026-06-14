# Đường truyền Dữ liệu (Data Pipeline)

Tài liệu này mô tả chi tiết quy trình thu nhận, xử lý, lưu trữ, truy vấn và xuất bản dữ liệu của **My Notebook**. Tài liệu được cấu trúc chuyên nghiệp phục vụ báo cáo luận văn tốt nghiệp.

---

## 1. Tổng quan Luồng Dữ liệu (Data Flow Overview)

Quy trình xử lý dữ liệu đi qua các giai đoạn tuần tự từ khi nạp dữ liệu thô cho tới khi lưu trữ và sẵn sàng truy xuất cho các tác vụ AI:

```mermaid
flowchart TD
    A[Web Clipper / File / Text Input] -->|1. Ingest via API| B(Inbox Service)
    B -->|2. Triage & Check Hash| C{Đã tồn tại?}
    C -->|Yes - Skip/Reuse| D[Source Record]
    C -->|No| E[Create Source: unprocessed]
    E -->|3. Trigger LangGraph| F[source_graph: content_process]
    F -->|4. Text Extraction| G[content-core Library]
    G -->|Extract PDF/TXT/YouTube Transcript| H[Save Source: full_text]
    H -->|5. Queue Embed Job| I[surreal_commands: embed_source]
    I -->|6. Local Embedding| J[Ollama: nomic-embed-text]
    J -->|7. Vector Storage| K[(SurrealDB: source_chunk)]
    
    K -->|8. Hybrid Search Query| L[fn::vector_search & fn::text_search]
    L -->|9. Context Retrieval| M[Ask & Chat Graphs]
    
    M -->|10. Safe Export| N[Export Service]
    N -->|Scan Secrets & Strip Trace| O[Zip / Markdown Export File]
```

---

## 2. Các Giai đoạn trong Đường truyền Dữ liệu

### Giai đoạn 1: Nạp Inbox qua Clipper (Web Clipper Ingestion)
* **Trạng thái:** *Đã triển khai*.
* **Mô tả chi tiết:**
  * Endpoint `/api/clipper/ingest` tiếp nhận dữ liệu trang web được thu nhỏ (clipped) bao gồm URL, tiêu đề, nội dung văn bản thô (text) hoặc HTML từ trình duyệt người dùng qua bookmarklet/extension.
  * **Cơ chế bảo mật Token (Clipper Token Auth):**
    Nhằm tránh việc lộ mật khẩu chính của người dùng khi cài đặt tiện ích mở rộng ở trình duyệt, hệ thống sử dụng một Token riêng biệt gọi là `clipper_token` (được lưu tại thiết lập ứng dụng). Lớp Middleware `PasswordAuthMiddleware` kiểm tra:
    ```python
    if request.url.path == "/api/clipper/ingest":
        if not (compare_digest(credentials, self.settings.password) or compare_digest(credentials, self.settings.clipper_token)):
            return JSONResponse(status_code=401, content={"detail": "Invalid password or clipper token"})
    ```
    Bookmarklet chỉ cần gửi kèm `clipper_token` dưới dạng Bearer Token là có thể ghi dữ liệu vào Inbox một cách an toàn.

### Giai đoạn 2: Trích xuất Văn bản & Phân loại (Text Ingestion & Ingest Triage)
* **Trạng thái:** *Đã triển khai*.
* **Mô tả chi tiết:**
  * Khi nhận dữ liệu (tệp tin, URL hoặc văn bản trực tiếp), `create_inbox_item` tính toán mã băm SHA-256 (`original_hash`) dựa trên nội dung nguồn đầu vào để tránh trùng lặp dữ liệu cục bộ.
  * Bản ghi `source` được tạo trong SurrealDB với trạng thái ban đầu là `unprocessed`.
  * **Trích xuất văn bản thô qua `source_graph`:**
    FastAPI kích hoạt đồ thị LangGraph `source_graph` để xử lý nguồn dữ liệu. Node `content_process` gọi thư viện **`content-core`** thực thi bóc tách:
    * Đối với tệp PDF/TXT: Trích xuất nội dung văn bản gốc.
    * Đối với liên kết URL thường: Quét và chuyển đổi mã nguồn HTML thành Markdown sạch.
    * Đối với YouTube URL: Tự động tải xuống transcript/subtitles. Nếu không có transcript, hệ thống sẽ gọi mô hình Speech-to-Text cục bộ (như Whisper qua Ollama) để chuyển dịch âm thanh thành văn bản nếu được cấu hình.
  * Sau khi trích xuất thành công, nội dung văn bản thô được lưu vào trường `full_text` của `source`, trạng thái cập nhật thành `processed`. Người dùng có thể thực hiện Triage (`triage_inbox_item`) để liên kết nguồn dữ liệu này vào một hoặc nhiều Notebook cụ thể.

### Giai đoạn 3: Phân đoạn & Nhúng Vector cục bộ (Chunking & Vector Ingest)
* **Trạng thái:** *Đã triển khai*.
* **Mô tả chi tiết:**
  * Sau khi `full_text` được lưu, hệ thống kích hoạt phương thức `source.vectorize()`.
  * Thay vì thực thi đồng bộ gây nghẽn API, hệ thống đưa tác vụ nhúng vector vào hàng đợi công việc bất đồng bộ của thư viện **`surreal_commands`**:
    ```python
    command_id = submit_command("my_notebook", "embed_source", {"source_id": str(self.id)})
    ```
  * Một worker chạy nền sẽ tiêu thụ hàng đợi này và thực hiện:
    1. **Chunking (Phân đoạn văn bản):** Cắt nhỏ văn bản thành các đoạn (chunks) có độ dài cố định kèm theo khoảng đè (overlap) phù hợp để giữ tính ngữ cảnh của thông tin.
    2. **Local Embedding (Nhúng vector cục bộ):** Gọi mô hình Embedding cục bộ qua Ollama (ví dụ: `nomic-embed-text` hoặc `mxbai-embed-large`) để sinh vector có kích thước 768 hoặc 1024 chiều.
    3. **Vector Ingest (Lưu trữ):** Lưu các vector embedding cùng văn bản tương ứng vào bảng `source_chunk` trong SurrealDB, liên kết ngược lại `source_id` qua mối quan hệ đồ thị.

### Giai đoạn 4: Tìm kiếm Lai ngữ nghĩa (Semantic Hybrid Search)
* **Trạng thái:** *Đã triển khai*.
* **Mô tả chi tiết:**
  * Khi người dùng đặt câu hỏi (Ask) hoặc chat với tài liệu, hệ thống sử dụng cơ chế tìm kiếm lai (Hybrid Search) kết hợp giữa tìm kiếm ngữ nghĩa (Semantic Vector Search) và tìm kiếm toàn văn bản (Full-text Keyword Search) được định nghĩa trực tiếp trong cơ sở dữ liệu SurrealDB qua các hàm tùy chỉnh SurrealQL:
  * **Hàm `fn::vector_search` (Semantic Search):**
    Tạo vector cho từ khóa tìm kiếm của người dùng qua `generate_embedding(keyword)`. Sau đó thực thi truy vấn vector sử dụng khoảng cách cosine (Cosine Distance) của SurrealDB nhằm tìm ra các đoạn văn bản có độ tương đồng ngữ nghĩa cao nhất dựa trên chỉ số vector:
    ```sql
    DEFINE FUNCTION fn::vector_search($query: array<float>, $match_count: int, $sources: bool, $show_notes: bool, $min_similarity: float) {
        # Truy vấn các chunks có khoảng cách cosine nhỏ hơn ngưỡng min_similarity
    };
    ```
  * **Hàm `fn::text_search` (Full-text Search):**
    Thực hiện truy vấn từ khóa trực tiếp trên các trường văn bản đã được đánh chỉ mục tìm kiếm văn bản của SurrealDB (`DEFINE INDEX` với bộ phân tích từ vựng):
    ```sql
    DEFINE FUNCTION fn::text_search($query_text: string, $match_count: int, $sources: bool, $show_notes: bool) {
        # Truy vấn sử dụng toán tử MATCHES của SurrealDB
    };
    ```
  * Kết quả từ hai hàm tìm kiếm này được tổng hợp để cung cấp ngữ cảnh đầy đủ, đa chiều nhất cho các mô hình LLM sinh câu trả lời.

### Giai đoạn 5: Xuất bản An toàn (Safe Export)
* **Trạng thái:** *Đã triển khai*.
* **Mô tả chi tiết:**
  * Dịch vụ `export_service.py` cho phép xuất bản dữ liệu của một Notebook hoặc Context Pack dưới dạng Markdown, JSON, hoặc ZIP.
  * **Ghi tệp bất đồng bộ (Async Thread Pool):**
    Việc nén tệp zip và ghi dữ liệu ra đĩa cứng được xử lý bất đồng bộ thông qua thread pool của **AnyIO** để tránh chặn (blocking) event loop của FastAPI:
    ```python
    file_path = await anyio.to_thread.run_sync(_write_export_files, ...)
    ```
  * **Chốt chặn ngăn rò rỉ thông tin nhạy cảm (Secret Scan):**
    Trước khi ghi tệp, dữ liệu được gửi qua hàm `scan_text_for_privacy`. Nếu phát hiện API Keys hay mật khẩu, hệ thống sẽ tự động che mờ chúng bằng placeholder `[REDACTED_...]` để đảm bảo tệp xuất bản hoàn toàn an toàn.
  * **Chặn rò rỉ siêu dữ liệu (Metadata Leak Prevention):**
    Nếu cờ `include_ai_trace` được cấu hình là `False`, dịch vụ xuất bản sẽ chủ động loại bỏ toàn bộ các siêu dữ liệu AI nhạy cảm như loại mô hình sử dụng (`created_by_model`), liên kết lịch sử công thức (`linked_recipe_run_id`), và chế độ bảo mật (`privacy_mode`) ra khỏi tài liệu trước khi xuất bản.

### Giai đoạn 6: Daily Digest & Tóm tắt Hoạt động Cục bộ (Daily Digest & Activity Summary)
* **Trạng thái:** *Đã triển khai hoàn thiện*.
* **Mô tả chi tiết:**
  * **Thu thập dữ liệu 24 giờ:** Hệ thống tự động truy vấn các tài liệu nguồn (`source`) và ghi chú (`note`) được tạo mới hoặc cập nhật trong vòng 24 giờ qua. Nếu hệ thống trống hoặc không có cập nhật mới, hệ thống sẽ tự động lấy 5 phần tử gần nhất để làm ấm (cold start).
  * **Kiểm duyệt bảo mật (Privacy Gate):** Toàn bộ dữ liệu tổng hợp trước khi chuyển qua prompt của mô hình ngôn ngữ lớn (LLM) bắt buộc phải đi qua chốt chặn `check_privacy_gate`. Nếu phát hiện API Keys hoặc thông tin credentials nhạy cảm, request sẽ bị chặn ngay lập tức và ném lỗi `SecurityError` lên API router để trả về HTTP 403 Forbidden.
  * **Tạo tóm tắt qua Local LLM:** Văn bản sau khi làm sạch được định dạng qua prompt template hệ thống (`prompts/digest/system.txt` và `human.txt`) và gửi tới mô hình Local Chat LLM được cấu hình mặc định (qua Ollama). Kết quả đầu ra được lưu thành một ghi chú (`note`) mới với loại `insight` và chế độ bảo mật `local`.
  * **Trích xuất Trace/Citation:** Bản tin tóm tắt lưu vết nguồn gốc thông qua liên kết danh sách các source ID gốc (`linked_source_ids`) và ghi log lượng token sử dụng vào bảng `digest_log`.
  * **Tóm tắt Hoạt động (Activity Summary):** Cung cấp API `/api/digest/summary` trả về thống kê số lượng tài liệu, ghi chú thật cùng danh sách các hoạt động vừa diễn ra trong ngày giúp frontend cập nhật dashboard trực quan mà không phụ thuộc vào mock data.

### Giai đoạn 7: Đóng gói Context Pack & Thực thi Recipe AI (Context Pack & Recipe Ingestion)
* **Trạng thái:** *Đã triển khai hoàn thiện*.
* **Mô tả chi tiết:**
  * **Lựa chọn Chứng cứ (Evidence Selection):** Trên giao diện Notebook (`Workspace3Cols`), người dùng tick chọn nhiều tài liệu nguồn (`source`) và ghi chú (`note`) để làm bằng chứng đầu vào cho AI.
  * **Đóng gói Context Pack:** Hệ thống tạo một bản ghi `context_pack` trong SurrealDB lưu trữ danh sách các ID nguồn/ghi chú được chọn (`selected_sources`, `selected_notes`) và cấu hình bảo mật được phép (`provider_allowed_modes`). Đồng thời, backend tự động tính toán tổng số lượng tokens ước tính (`calculate_context_pack_tokens`) từ dữ liệu văn bản thô để tối ưu hiệu năng.
  * **Chốt chặn Bảo mật (Privacy Gate Scan):** Trước khi chạy Recipe AI, hệ thống gộp toàn bộ văn bản của các sources/notes được chọn và gửi qua chốt chặn `check_privacy_gate` để quét thông tin nhạy cảm (API Keys, Credentials). Nếu phát hiện thông tin nhạy cảm, request sẽ bị từ chối (`REJECT_REVIEW_REQUIRED`) và ném lỗi `SecurityError` để bảo vệ an toàn dữ liệu.
  * **Thực thi Graph & Polling:** Kích hoạt đồ thị AI `personal_agent_graph` để xử lý ngữ cảnh của Context Pack dựa trên Recipe được chọn (Tóm tắt, Trích xuất Q&A, Action Items). Trạng thái thực thi (`RecipeRun`) được lưu trữ trong SurrealDB và frontend thực hiện polling cập nhật tiến độ real-time.
  * **Chèn Note Insight & Liên kết Trace:** Khi Recipe hoàn thành, Note kết quả sinh ra (loại `insight`) được tự động liên kết với Notebook hiện tại qua quan hệ `artifact`, đồng thời lưu trữ siêu dữ liệu vết (`linked_source_ids`, `linked_recipe_run_id`) phục vụ kiểm soát bảo mật và minh bạch nguồn tin (citation).

### Giai đoạn 8: Trò chuyện & Hỏi đáp Sổ tay Chứng cứ với AI Copilot (Interactive RAG & Citations)
* **Trạng thái:** *Đã triển khai hoàn thiện*.
* **Mô tả chi tiết:**
  * **Trò chuyện ngữ cảnh (Interactive RAG):** Cung cấp API `POST /api/notebooks/{notebook_id}/chat` và `POST /api/notebooks/{notebook_id}/ask` cho phép người dùng trò chuyện tương tác với AI dựa trên các tài liệu nguồn và ghi chú được tick chọn làm ngữ cảnh.
  * **Phân tích cú pháp Trích dẫn (Citations Parsing):** Phía backend tự động trích xuất các nguồn được LLM sử dụng từ câu trả lời thô bằng biểu thức chính quy (regex), trả về danh sách ID nguồn/ghi chú (ví dụ: `[source:xxx]`, `[note:yyy]`). Phía frontend tự động ánh xạ các ID này thành tiêu đề thân thiện của tài liệu hiển thị dưới dạng các thẻ Badge trên giao diện, và hỗ trợ sự kiện click để lazy load và mở nhanh tài liệu tương ứng.
  * **Đồng bộ hóa CRUD Ghi chú thật:** Tất cả các thao tác CRUD ghi chú (Tạo ghi chú mới, cập nhật tiêu đề/nội dung, xóa ghi chú) được đồng bộ hóa tức thời xuống SurrealDB cục bộ qua API REST thật. Điều này loại bỏ hoàn toàn việc lưu trữ tạm thời bằng React state, đảm bảo tính bền vững của dữ liệu tri thức.



