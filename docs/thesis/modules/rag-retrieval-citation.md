# Phân hệ RAG, Truy xuất Ngữ cảnh và Trích dẫn

Tài liệu này đặc tả phân hệ **RAG (Retrieval-Augmented Generation)** của My Notebook, tập trung vào cách hệ thống liên kết câu hỏi của người dùng với kho tri thức cục bộ và sinh ra câu trả lời có tính xác thực.

## 1. Bài toán cần giải quyết (Problem Solved)

Một hệ thống AI quản lý tri thức cá nhân không thể chỉ dựa vào kiến thức chung chung của LLM. Bài toán đặt ra là:
- Khi người dùng đặt câu hỏi, làm sao để tìm ra chính xác các đoạn văn bản (chunk) có chứa câu trả lời trong số hàng trăm tài liệu đã nạp?
- Làm sao để ép LLM trả lời dựa **đúng** trên thông tin tìm được thay vì "bịa" ra thông tin (hallucination)?
- Làm sao để người dùng biết LLM lấy thông tin từ đâu? Cần một cơ chế trích dẫn (Citation) cho phép click ngược về nguồn gốc văn bản, và cơ chế này phải chặn được trường hợp LLM sinh ra các thẻ trích dẫn giả mạo.
- Phải gom bao nhiêu ngữ cảnh vào prompt để LLM có đủ thông tin mà không vượt quá khả năng xử lý của phần cứng máy tính cá nhân (RAM/VRAM)?

## 2. Cơ sở lý thuyết và Kỹ thuật cốt lõi (Fundamental Technique)

Phân hệ RAG giải quyết bài toán trên bằng ba kỹ thuật cốt lõi:
- **Retrieval (Truy xuất):** Kết hợp Vector Search (tìm theo ý nghĩa qua Cosine Similarity) và Text Search (tìm theo từ khóa qua BM25) để chọn lọc ra Top-K đoạn văn bản liên quan nhất tới câu hỏi.
- **Grounding & Prompt Engineering (Tiếp đất):** Kỹ thuật chèn các đoạn văn bản vừa tìm được vào Prompt, kèm theo mệnh lệnh bắt buộc LLM chỉ được phép trả lời dựa trên nội dung này và phải gắn mã ID nguồn (ví dụ: `[source:doc_1]`) vào sau mỗi luận điểm.
- **Citation Validation (Hậu kiểm trích dẫn):** Kỹ thuật dùng Regular Expression bóc tách các thẻ ID mà LLM trả về, sau đó đối chiếu chéo (cross-check) với danh sách ID của các đoạn văn bản ban đầu. Nếu ID không khớp, nó bị đánh dấu là ảo giác (hallucinated citation) và bị loại bỏ.

## 3. Hiện thực trong Codebase (Codebase Implementation Path)

Trong My Notebook, phân hệ RAG phục vụ chủ yếu ở router hỏi đáp (`api/routers/notebooks.py`) và `Ask Graph` (`my_notebook/graphs/ask.py`).

### 3.1. Truy xuất Ngữ cảnh (Context Retrieval)
- **Ưu tiên thủ công:** Nếu người dùng tick chọn thủ công các nguồn hoặc ghi chú trên UI, backend dùng trực tiếp chúng. Việc này tiết kiệm token, giảm nhiễu và dễ giải thích nhất.
- **Truy xuất tự động (Vector Search):** Nếu không chọn thủ công, hệ thống tính toán query embedding bằng mô hình local và gọi hàm `fn::vector_search` của SurrealDB để lấy ra các đoạn chunk liên quan nhất. Nếu rỗng, hệ thống dùng thuật toán Fallback (lấy các mục notebook gần nhất).
- **Trạng thái Tìm kiếm Lai (Hybrid Search):** Hiện tại codebase đang chạy độc lập Vector Search và Full-text Search (đã định nghĩa index BM25 trong SurrealQL). Việc tự động định tuyến và trộn kết quả bằng Reciprocal Rank Fusion (RRF) được xem là **Hướng phát triển (Planned Hardening)**, chưa phải là hiện trạng sản phẩm.

### 3.2. Quản lý Token Budget với ContextBuilder
Mô-đun `ContextBuilder` (`my_notebook/utils/context.py`) chịu trách nhiệm gom các chunk lại. Nó đánh giá giới hạn token (Token budget, ví dụ 4000 tokens) để cắt bớt ngữ cảnh kém quan trọng, bảo vệ máy tính cá nhân khỏi việc OOM (Out Of Memory) VRAM.

### 3.3. Hậu kiểm Trích dẫn (Citation Validation)
Phân biệt 4 mức độ trích dẫn:
1. **Citation Prompt:** Ép LLM chèn chuỗi `[source:id]` (Đã triển khai hoàn chỉnh).
2. **Citation Extraction:** Dùng Regex bóc tách thẻ `[source:id]` để UI hiển thị link (Đã triển khai hoàn chỉnh).
3. **Citation ID Validation:** Đối chiếu ID bóc tách với danh sách `allowed_ids` truyền vào Prompt. Nếu ID không có trong danh sách gốc, loại bỏ (Đã triển khai trên `Writer Node` của Multi-Agent Graph, **Planned Hardening** cho toàn bộ Chat/Ask).
4. **Claim-level Grounding:** Đánh giá độ tin cậy mệnh đề bằng AI chéo (Out of scope).

*Thuật toán hậu kiểm trích dẫn (đang được mở rộng áp dụng):*
```python
def validate_citations(answer: str, allowed_context_ids: set[str]) -> tuple[str, list[str]]:
    pattern = r"\[(source|note):([a-zA-Z0-9_\-#]+)\]"
    matches = re.findall(pattern, answer)
    valid_citations = []
    cleaned_answer = answer
    
    for doc_type, doc_id in matches:
        full_citation_id = f"{doc_type}:{doc_id}"
        full_tag = f"[{doc_type}:{doc_id}]"
        
        if full_citation_id in allowed_context_ids:
            if full_citation_id not in valid_citations:
                valid_citations.append(full_citation_id)
        else:
            # Loại bỏ trích dẫn giả mạo (hallucinated)
            cleaned_answer = cleaned_answer.replace(full_tag, "")
            
    return cleaned_answer, valid_citations
```

## 4. Luồng dữ liệu (Data Flow)

Để hình dung sự di chuyển của dữ liệu qua RAG, dưới đây là một ví dụ luồng dữ liệu hoàn chỉnh từ câu hỏi tới câu trả lời:

### 4.1. Quy trình Truy xuất Nhiều bước (Multi-step Retrieval Pipeline)
Quy trình hiện tại kết hợp hướng phát triển RRF như sau:
```text
Query từ người dùng
   ↓
[Bước 1: Chuẩn hóa câu hỏi] -> Làm sạch ký tự
   ↓
[Bước 2: Gọi Mô hình Nhúng] -> Tạo Vector Query qua Ollama
   ↓
[Bước 3: Truy xuất song song]
   ├──> Vector Search (fn::vector_search) -> Top K chunk ngữ nghĩa
   └──> BM25 Full-text Search (fn::text_search) -> Top K chunk từ khóa (Sắp triển khai Hybrid)
   ↓
[Bước 4: Trộn kết quả (RRF Merge)] -> Gộp kết quả, tính điểm (Planned)
   ↓
[Bước 5: Dựng Ngữ cảnh (ContextBuilder)] -> Cắt bớt văn bản theo token budget
   ↓
[Bước 6: An toàn dữ liệu] -> Qua Privacy Gate kiểm tra secret
   ↓
[Bước 7: Sinh câu trả lời] -> Chạy LLM Generation (Prompt + Context) qua Ollama
   ↓
[Bước 8: Hậu kiểm Trích dẫn] -> Chạy hàm validate_citations kiểm tra tính hợp lệ
   ↓
Câu trả lời grounded hoàn chỉnh trả về giao diện
```

### 4.2. Ví dụ luồng RAG với dữ liệu giả lập
- **Câu hỏi:** *"Vì sao hệ thống cần ưu tiên local-first?"*
- **Ngữ cảnh hiện có (trong DB):**
  - *Chunk A:* "Hệ thống local-first lưu giữ toàn bộ thông tin nhạy cảm của người dùng trên máy cá nhân, tránh nguy cơ rò rỉ dữ liệu qua internet." (ID: `source:doc_01#chunk_1`)
  - *Chunk B:* "Thiết kế giao diện ba cột giúp tối ưu hóa không gian làm việc của người dùng." (ID: `source:doc_01#chunk_2`)
  - *Chunk C:* "Sử dụng Ollama cục bộ cho phép thực thi suy luận ngoại tuyến với tốc độ cao nhờ kết nối trực tiếp localhost." (ID: `source:doc_01#chunk_3`)
- **Truy xuất:** Hệ thống chọn ra **Chunk A** và **Chunk C** làm ngữ cảnh liên quan.
- **Xây dựng ngữ cảnh & Prompt:**
  ```text
  Hãy trả lời câu hỏi dựa trên các tài liệu sau. Trích dẫn ID nguồn dạng [source:ID] khi sử dụng thông tin.
  [Tài liệu 1]: source:doc_01#chunk_1
  Hệ thống local-first lưu giữ toàn bộ thông tin...
  [Tài liệu 2]: source:doc_01#chunk_3
  Sử dụng Ollama cục bộ cho phép thực thi suy luận...
  Câu hỏi: Vì sao hệ thống cần ưu tiên local-first?
  ```
- **Sinh câu trả lời:**
  LLM trả về thô: *"Hệ thống ưu tiên local-first để bảo vệ dữ liệu nhạy cảm trên máy cá nhân [source:doc_01#chunk_1] và đạt tốc độ suy luận cao [source:doc_01#chunk_3]."*
- **Hậu kiểm trích dẫn:**
  Hệ thống bóc tách được `source:doc_01#chunk_1` và `source:doc_01#chunk_3`. Đối chiếu với danh sách allowed_ids ban đầu, cả hai đều hợp lệ. Trả về kết quả hoàn chỉnh hiển thị UI.

## 5. Kết quả đạt được (Achieved Result)

- Hệ thống đã thiết lập một đường ống RAG hoàn chỉnh (Context extraction, Vector search, LLM routing) vận hành mượt mà với Ollama và SurrealDB cục bộ.
- Có khả năng xử lý linh hoạt hai trường hợp: truy vấn với Context Pack được xác định trước (đảm bảo độ chính xác tuyệt đối) và vector search tự động (tăng tính linh hoạt).
- Cơ chế Citation Validation mức độ 1 và 2 đã đi vào hoạt động, giúp giao diện Frontend hiển thị được các link bấm ngược về nguồn (UI Traceability).

## 6. Giới hạn và Hướng phát triển (Limitations/Future Work)

- **Trích dẫn chưa bắt buộc đồng bộ (Citation Enforcement):** Chức năng lọc thẻ giả mạo (ID Validation) mới đang thử nghiệm ở đồ thị Multi-Agent, cần được mở rộng và bắt buộc áp dụng trên toàn bộ đường dẫn hỏi đáp thông thường.
- **Truy xuất Lai chưa tự động:** Hệ thống có cả hàm Vector Search và BM25, nhưng việc tự động gọi song song và trộn bằng thuật toán RRF (Reciprocal Rank Fusion) vẫn đang nằm ở mục tiêu tối ưu tiếp theo (planned hardening).
- **Trích dẫn cho đa phương tiện hạn chế:** Hiện tại thẻ citation trỏ về Chunk Text (`source:id#chunk_id`), nhưng thiếu metadata thời gian/trang (timestamp, page number) nên không thể trỏ tới giây chính xác trong Video YouTube hay trang số 20 của file PDF. Đây là hướng phát triển cần cải tiến ở mô-đun Data Pipeline.
