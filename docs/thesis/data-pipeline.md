# Luồng Xử lý Dữ liệu (Data Pipeline)

Tài liệu này trình bày module xử lý dữ liệu (Data Pipeline) của hệ thống My Notebook, theo sát quá trình chuyển đổi từ tài liệu thô thành các vector toán học sẵn sàng cho LLM.

## 1. Bài toán cần giải quyết (Problem Solved)

Trong một hệ thống RAG (Retrieval-Augmented Generation) local-first, dữ liệu do người dùng cung cấp (PDF, URL, văn bản thô) thường không có cấu trúc thống nhất. Bài toán đặt ra là:
- Làm sao để thống nhất hóa dữ liệu đầu vào đa định dạng thành một chuẩn văn bản duy nhất để dễ xử lý?
- LLM có giới hạn về cửa sổ ngữ cảnh (Context Window) và máy tính cá nhân bị giới hạn bộ nhớ (RAM/VRAM), làm sao để nạp những tài liệu dài hàng ngàn trang vào mô hình mà không làm crash hệ thống?
- Khi tài liệu bị chỉnh sửa hoặc xóa, làm sao để hệ thống đồng bộ hóa, dọn dẹp bộ nhớ tự động, tránh hiện tượng rác dữ liệu vector?
- Quá trình xử lý nền (background jobs) trên máy tính cá nhân dễ bị lỗi (do tắt máy, lỗi mạng cục bộ), làm sao để đảm bảo tiến trình xử lý bền vững, có khả năng phục hồi (retry) mà không bị trùng lặp (idempotency)?

## 2. Cơ sở lý thuyết và Kỹ thuật cốt lõi (Fundamental Technique)

Để giải quyết bài toán trên, pipeline dữ liệu áp dụng chuỗi kỹ thuật Xử lý Ngôn ngữ Tự nhiên (NLP) tiêu chuẩn. Dành cho người đọc mới tiếp cận AI, có thể hiểu cơ chế của hai kỹ thuật quan trọng nhất như sau:

- **Chunking (Cắt nhỏ văn bản):** Hãy tưởng tượng bạn có một tài liệu PDF dài 50 trang. Bạn không thể bắt một người (hoặc một mô hình AI có bộ nhớ giới hạn) đọc hết 50 trang cùng một lúc và trả lời câu hỏi chi tiết ở trang 10. Để giải quyết, hệ thống tự động cắt tài liệu thành từng phần nhỏ (gọi là chunk), ví dụ mỗi phần dài khoảng 1-2 đoạn văn. Hệ thống giữ lại độ gối đầu (overlap) nhỏ ở hai đầu mỗi chunk để nội dung không bị đứt gãy ý nghĩa.
- **Embedding (Nhúng vector):** Máy tính không hiểu trực tiếp ý nghĩa của từ ngữ như con người. Do đó, chúng ta đưa mỗi chunk văn bản qua một mô hình toán học để biến đổi nó thành một chuỗi số gọi là vector (ví dụ: một mảng gồm 1024 số thực). Chuỗi số này đại diện cho "ý nghĩa ngữ nghĩa" của đoạn văn. Các đoạn văn có ý nghĩa giống nhau (ví dụ: "chạy không cần mạng" và "tính năng offline") sẽ có chuỗi số tương tự nhau, giúp máy tính tìm kiếm ý nghĩa mà không cần khớp từ khóa chính xác.

Ngoài ra, các kỹ thuật NLP khác cũng tham gia:
- **Text Extraction:** Bóc tách chữ từ cấu trúc file phức tạp (PDF, HTML).
- **Text Normalization:** Chuẩn hóa Unicode, loại bỏ khoảng trắng thừa.
- **Token Counting:** Đo lường độ dài thực tế của văn bản theo cách LLM hiểu (token) thay vì đếm từ (word) hoặc đếm ký tự (char).

## 3. Hiện thực trong Codebase (Codebase Implementation Path)

Quá trình này được hiện thực qua sự kết hợp giữa thư viện ngoài, FastAPI Background Tasks, và cơ sở dữ liệu SurrealDB.

### 3.1. Trích xuất và Nhận dạng Ký tự (OCR)
Hệ thống sử dụng thư viện `content-core` để trích xuất văn bản từ nhiều định dạng. 
- Vị trí OCR: `File PDF/Ảnh -> Cố gắng đọc text layer -> Nếu rỗng hoặc quá ít text -> Gọi thư viện OCR cục bộ -> Trích xuất văn bản (extracted_text) -> Chunking`.
- Chất lượng OCR phụ thuộc trực tiếp vào thư viện bên dưới và hiện tại không tập trung tối ưu nhận diện nhiễu hình ảnh phức tạp.

### 3.2. Token-Aware Chunking (Phân mảnh theo token)
Nếu chỉ cắt văn bản theo ký tự, hệ thống dễ cắt sai từ hoặc bị lố giới hạn token. Hệ thống áp dụng thuật toán `token-aware chunking` (đo kích thước chunk bằng tokenizer tương thích với model embedding) và chừa lại đoạn gối đầu (overlap).

*Mô phỏng (Pseudo-code) thuật toán chia chunk đang sử dụng:*
```python
def token_aware_chunking(text: str, max_chunk_tokens: int, overlap_tokens: int) -> list[dict]:
    paragraphs = split_into_paragraphs(text)
    chunks = []
    current_chunk_text = ""
    current_chunk_tokens = 0
    chunk_order = 0

    for paragraph in paragraphs:
        paragraph_tokens = count_tokens(paragraph)
        if paragraph_tokens > max_chunk_tokens:
            # Nếu một đoạn quá dài, chia theo câu
            sentences = split_into_sentences(paragraph)
            for sentence in sentences:
                sentence_tokens = count_tokens(sentence)
                if current_chunk_tokens + sentence_tokens > max_chunk_tokens:
                    chunks.append({
                        "order": chunk_order,
                        "content": current_chunk_text.strip(),
                        "token_count": current_chunk_tokens
                    })
                    chunk_order += 1
                    current_chunk_text = get_overlap_context(current_chunk_text, overlap_tokens)
                    current_chunk_tokens = count_tokens(current_chunk_text)
                current_chunk_text += " " + sentence
                current_chunk_tokens += sentence_tokens
        else:
            if current_chunk_tokens + paragraph_tokens > max_chunk_tokens:
                chunks.append({"order": chunk_order, "content": current_chunk_text.strip(), "token_count": current_chunk_tokens})
                chunk_order += 1
                current_chunk_text = get_overlap_context(current_chunk_text, overlap_tokens)
                current_chunk_tokens = count_tokens(current_chunk_text)
            current_chunk_text += "\n\n" + paragraph
            current_chunk_tokens += paragraph_tokens

    # Lưu chunk cuối cùng
    if current_chunk_text.strip():
        chunks.append({"order": chunk_order, "content": current_chunk_text.strip(), "token_count": current_chunk_tokens})
    return chunks
```

### 3.3. Xử lý Vector Embedding trên SurrealDB
Mỗi chunk được chuyển cho Ollama (chạy `nomic-embed-text`) sinh vector. Kết quả được lưu vào bảng `source_embedding` trên SurrealDB với schema cơ bản:
- `source`: liên kết tới bản ghi gốc (`Source`).
- `order`: thứ tự chunk.
- `content`: văn bản của chunk.
- `embedding`: mảng vector số thực.

### 3.4. Idempotency và Retry (Đảm bảo duy nhất và Phục hồi)
Các công việc nền (Background jobs) phải bền vững:
- **Idempotency:** Mỗi tác vụ nạp (Ingestion) được gán `job_id` hoặc mã băm nội dung (hash). Nạp tài liệu giống nhau nhiều lần sẽ không sinh ra dữ liệu thừa.
- **Trạng thái lưu trữ:** Tiến trình được lưu trong database với các trường: `status` (pending/processing/completed/failed), `retry_count` (giới hạn số lần thử lại), `error_type` (phân loại lỗi), `updated_at`.
- Nếu máy chủ tắt khi đang xử lý (processing), khi bật lại, hàm khởi động sẽ quét các job còn kẹt và khôi phục (recovery) lại chu trình.

## 4. Luồng dữ liệu (Data Flow)

Đường đi của một tài liệu từ lúc được nạp tới lúc sẵn sàng để tra cứu được mô tả qua sơ đồ sau:

```mermaid
flowchart TD
    A[File / Text / URL / Web Clipper] --> B[API hoặc Inbox Service]
    B --> C[Khởi tạo bản ghi Source]
    C --> D[source_graph / Job Queue]
    D --> E[content-core Extraction (Có OCR nếu cần)]
    E --> F[Lưu source.full_text]
    F --> G[Token-Aware Chunking]
    G --> H[Ollama Embedding Model]
    H --> I[(SurrealDB: source_embedding)]
    F --> K[(SurrealDB: Text Indexes / BM25)]
    I --> J[Sẵn sàng cho Vector Search]
    K --> J[Sẵn sàng cho Keyword Search]
```

**Vòng đời dữ liệu khi Xóa/Sửa nguồn (Edit/Delete Data Lifecycle):**
- **Khi xóa tài liệu:** Giao dịch (Transaction) trong cơ sở dữ liệu sẽ xóa `Source` gốc, xóa mọi bản ghi `source_embedding` liên kết, và gỡ tài liệu khỏi `ContextPack`. Việc này ngăn chặn rác vector mồ côi chiếm VRAM.
- **Khi cập nhật tài liệu:** Hệ thống xóa toàn bộ `source_embedding` cũ của tài liệu, tái khởi động quá trình (re-embedding) trên văn bản mới để thay thế hoàn toàn.

### 4.1. Knowledge Export qua phiên (DOCX, Markdown, JSON, ZIP)

`api/export_service.py` xuất các Note như memory bền vững của notebook. Query quan hệ `Notebook.get_notes()`/`get_sources()` khử trùng lặp các bản ghi do quan hệ lặp và nạp trực tiếp `content` cho ghi chú. Dịch vụ Export hỗ trợ các định dạng **Markdown (`.md`)**, **Word (`.docx`)** (thông qua `python-docx` với tiêu đề, danh sách, và bảng trình bày chuẩn), **JSON (`.json`)**, và **Obsidian Archive (`.zip`)**.

Trước khi ghi file, exporter tự động cách ly các ghi chú hệ thống (`note_type="system_log"`) khỏi tài liệu xuất bản tri thức, loại bỏ bản ghi trùng theo record ID và fingerprint `(title, content)`. Artifact giữ trace tùy chọn gồm model, privacy mode, Recipe Run và source IDs để các kết quả AI từ phiên trước có thể kiểm chứng. Nội dung nhạy cảm đi qua privacy scan/redaction trước khi lưu xuống đĩa cục bộ.

### 4.2. Tải và xem Export trên giao diện

Endpoint `GET /api/exports/file` chỉ phục vụ file nằm thực sự dưới thư mục export sau khi chuẩn hóa đường dẫn. File văn bản (`.md`, `.json`, `.txt`) được bọc trong JSON để giao diện preview; các artifact nhị phân như `.docx` được trả bằng `FileResponse`. Frontend nhận loại nhị phân bằng Blob và kích hoạt tải xuống, không cố parse DOCX như JSON. Modal chỉ preview file văn bản và hướng dẫn tải về đối với định dạng nhị phân.

### 4.3. Context Pack cho AI Recipe

Khi chạy Recipe từ Studio, frontend tạo Context Pack chỉ chứa các `source_id`/`note_id` người dùng đã chọn rồi gọi `POST /api/recipes/{recipe_id}/runs`. `personal_agent_graph.build_context_and_verify()` dùng `build_mixed_context()` để nạp nội dung đầy đủ của các mục đó, giới hạn mặc định là 12.000 token từ `ContextPack.max_tokens`, rồi mới gọi đồ thị transformation và lưu kết quả thành `Note` cùng `RecipeRun` trace.

`ContextBuilder.truncate_to_fit()` giữ mục có độ ưu tiên cao trước. Nếu chính một tài liệu vượt giới hạn, hệ thống giữ metadata (ID, tiêu đề) và một bản sao phần văn bản đầu đã giới hạn token; không được loại bỏ toàn bộ Context Pack. Vì vậy Recipe nhận ngữ cảnh không rỗng và vẫn có tên nguồn để prompt sinh trích dẫn. Các mục ưu tiên thấp hơn phần token còn lại bị loại khỏi lần chạy đó; đây là hành vi cắt giảm, không phải tóm tắt toàn bộ tài liệu.

Frontend coi lỗi HTTP của thao tác tạo/lấy Recipe là lỗi thao tác, không chuyển thông báo lỗi thành `note_id`. ID bản ghi SurrealDB được URL-encode khi lấy Note kết quả. Nhờ đó, khi backend từ chối hoặc lỗi, UI dừng ở thông báo lỗi thay vì phát sinh request Note `404` phụ.

## 5. Kết quả đạt được (Achieved Result)

- Hệ thống sở hữu pipeline nạp dữ liệu hoạt động tự động từ khâu tiếp nhận, trích xuất văn bản (`source.full_text`), phân mảnh và nhúng vector vào nền mà không chặn đứng thao tác của giao diện người dùng.
- Kỹ thuật chunking có độ gối đầu được áp dụng, bảo toàn ngữ nghĩa tài liệu khi bị phân rã.
- Pipeline xử lý đồng bộ trạng thái công việc (job status) an toàn qua SurrealDB, cho phép khôi phục luồng xử lý bị gián đoạn.
- Cấu trúc dữ liệu đã cho phép chạy các hàm `fn::vector_search` (tìm ý nghĩa) và `fn::text_search` (tìm từ khóa) trực tiếp từ database.

## 6. Giới hạn và Hướng phát triển (Limitations/Future Work)

- **Siêu dữ liệu cho đa phương tiện chưa đầy đủ:** Pipeline văn bản đã hoạt động tốt, nhưng metadata cho vị trí trang (`page_number`, `char_offset`) trong sách dài và mốc thời gian (`timestamp`) cho audio/video chưa được định nghĩa hoàn chỉnh trong Schema. Hậu quả là trích dẫn RAG chỉ chỉ ra được tài liệu gốc chứ chưa nhúng thẳng tới giây thứ bao nhiêu hay trang số mấy.
- **OCR là điểm mù:** Kỹ thuật nhận diện ký tự dựa vào thư viện cục bộ (Tesseract) dễ làm biến dạng dữ liệu nếu PDF có bảng biểu phức tạp. Hướng tối ưu là thêm cờ `extraction_confidence` (độ tự tin) để cảnh báo cho người dùng.
- **Hàng đợi tài nguyên:** Hệ thống local chịu chung sức nặng của LLM và Embedding. Khi gửi hàng loạt PDF vào pipeline, embedding model tranh chấp GPU/CPU khiến máy chạy rất chậm. Cần tối ưu hàng đợi suy luận toàn cục (Global Inference Semaphore) để giới hạn số job chạy song song.
- **Cắt giảm theo cửa sổ, chưa phải tóm tắt phân tầng:** Khi một nguồn vượt `max_tokens`, hiện tại chỉ giữ đoạn đầu có metadata nguồn. Muốn bao phủ toàn bộ tài liệu dài cần một workflow tóm tắt phân tầng hoặc retrieval theo truy vấn; hai khả năng này chưa được Context Pack Recipe tự động thực hiện.
