# Đặc tả Use Case và Luồng Dữ liệu (Usecases & Dataflows)

Tài liệu này đặc tả cách các luồng chức năng của hệ thống được thiết kế và vận hành dưới góc nhìn Use Case tiêu chuẩn và Data Flow, bám sát kiến trúc mã nguồn thực tế.

## 1. Bài toán cần giải quyết (Problem Solved)

Một hệ thống quản trị tri thức AI cá nhân cần một luồng dữ liệu minh bạch và an toàn:
- Làm sao để kết nối được các khối chức năng độc lập (như PDF extraction, Vector Embedding, LangGraph Agent, SurrealDB) thành một luồng chạy thống nhất mà không gây nghẽn UI?
- Làm sao để biểu diễn các tương tác của người dùng với hệ thống dưới dạng các Use Case nghiệp vụ dễ hiểu, đồng thời ánh xạ trực tiếp chúng xuống mã nguồn và cấu trúc cơ sở dữ liệu?
- Làm sao để hệ thống có khả năng phục hồi (Resilience) khi phần cứng yếu gặp lỗi, ví dụ: Ollama chạy timeout, hoặc backend bị tắt đột ngột giữa quá trình trích xuất PDF?

## 2. Cơ sở lý thuyết và Kỹ thuật cốt lõi (Fundamental Technique)

Hệ thống được thiết kế theo mô hình Actor-System tương tác qua Data Flows:
- **Người dùng (User) / Web Clipper:** Kích hoạt các luồng nghiệp vụ thông qua API.
- **FastAPI / Services:** Tiếp nhận, xác thực và điều phối dữ liệu. Lớp này đóng vai trò bảo vệ biên (Privacy Gate Scan) trước khi dữ liệu đi tiếp.
- **Background Workers / LangGraph:** Xử lý các tác vụ AI mất nhiều thời gian theo cơ chế bất đồng bộ (Asynchronous processing).
- **Ollama / SurrealDB:** Kho lưu trữ và bộ engine tính toán cơ sở.

## 3. Hiện thực trong Codebase (Codebase Implementation Path)

Hệ thống xoay quanh 4 nhóm chức năng chính. Dưới đây là bảng ánh xạ (Mapping) từ Use Case nghiệp vụ xuống trực tiếp mã nguồn và bảng cơ sở dữ liệu:

| Use Case | API Endpoint / Router | Xử lý nghiệp vụ (Service / Graph) | Bảng dữ liệu liên quan (SurrealDB) |
| --- | --- | --- | --- |
| **Ingest Source** (Nạp tài liệu) | `POST /api/sources`<br>`POST /api/clipper/ingest` | `source_graph`<br>`content-core` | `source`, `source_embedding` |
| **Context Pack Setup** (Gói ngữ cảnh) | `POST /api/notebooks/{id}/context` | `ContextBuilder`<br>`token_count()` | `source`, `note`, `context_pack` |
| **RAG Ask/Chat** (Hỏi đáp) | `POST /api/search/ask`<br>`POST /api/chat/sessions/...` | `ask_graph`<br>`ContextBuilder` | `source`, `source_embedding`, `note` |
| **Vector Search / Text Search** [CURRENT] & **Hybrid Search** [PLANNED] | Gọi ngầm từ `ask_graph` | `fn::vector_search`<br>`fn::text_search` | `source_embedding` |
| **Citation Extraction** [CURRENT] & **Citation Strict Validation** [PLANNED] | Gọi ngầm từ `ask_graph` / `multi_agent_graph` | `extract_citations`<br>`validate_citations` | `note`, `source` |
| **Recipe Run** (Chạy công thức AI) | `POST /api/transformations/execute` | `personal_agent_graph`<br>`transformation_graph` | `recipe_run`, `note` |
| **Daily Digest** (Bản tin ngày) | `POST /api/digest/generate` | `digest_service.py`<br>`check_privacy_gate()` | `note`, `digest_log` |
| **Multi-Agent Run** (Nhóm Agent) | `POST /api/agent-workflows/runs` | `multi_agent_service.py`<br>`multi_agent_graph` | `agent_workflow_run`, `note` |
| **Privacy Gate Scan** (Quét an toàn) | (Nội bộ, gọi trước AI) | `check_privacy_gate()` (`privacy_service.py`) | (Chỉ chuyển trạng thái job) |
| **Manage Credentials** (Cấu hình) | `POST /api/credentials` | `credentials_service.py` (Fernet) | `credential` |

## 4. Luồng dữ liệu (Data Flow)

Để hình dung sự phối hợp của các thành phần, dưới đây là Sơ đồ luồng dữ liệu Cấp 1 (Phân rã chức năng):

```mermaid
flowchart TD
    user([Người dùng / Web Clipper])
    db[(SurrealDB)]
    ollama([Local LLM / Ollama])

    subgraph Processes["Các Tiến trình Hệ thống"]
        P1["[1.0] Ingest & Xử lý Tài liệu"]
        P2["[2.0] Dựng Context Pack & Quét Bảo mật"]
        P3["[3.0] Hỏi đáp RAG & Hậu kiểm Trích dẫn"]
        P4["[4.0] Thực thi Recipe & Daily Digest"]
    end

    %% Luồng 1: Ingest
    user -->|Tài liệu / URL / Text| P1
    P1 -->|Text extraction| db
    P1 -->|Text chunks| ollama
    ollama -->|Embedding vectors| P1
    P1 -->|Embedding records| db

    %% Luồng 2: Context Pack & Privacy
    db -->|Source / Note data| P2
    user -->|Lựa chọn chứng cứ| P2
    P2 -->|Regex security scanning| db
    P2 -->|Context pack / Clean text| P3
    P2 -->|Context pack / Clean text| P4

    %% Luồng 3: Hỏi đáp RAG
    user -->|Câu hỏi| P3
    P3 -->|Query embedding| ollama
    ollama -->|Vector| P3
    P3 -->|Vector similarity search| db
    db -->|Matched chunks| P3
    P3 -->|Prompt| ollama
    ollama -->|Answer text| P3
    P3 -->|Citation extraction / validation| db
    P3 -->|Grounded Answer + Citations| user

    %% Luồng 4: Recipe & Digest
    user -->|Kích hoạt Recipe / Digest| P4
    P4 -->|System/Human prompts| ollama
    ollama -->|Insight / Note content| P4
    P4 -->|Output Note & Trace| db
    P4 -->|Kết quả| user
```

## 5. Kết quả đạt được: Xử lý Lỗi Vận hành Thực tế (Real-world Failure Handling Flows)

Hệ thống đã triển khai thành công cơ chế tự phục hồi và bảo vệ tài nguyên khi chạy trên môi trường cá nhân yếu (laptop):

### 5.1. Khởi động lại khi Job đang xử lý (Backend Restart Recovery)
- **Kịch bản:** Máy tính bị tắt đột ngột khi đang `processing` một tài liệu.
- **Xử lý:** Khi ứng dụng khởi chạy lại, hàm startup quét DB tìm các bản ghi kẹt ở trạng thái `processing` quá 10 phút. Đánh dấu sang `failed` với lỗi "Tiến trình bị gián đoạn", cho phép người dùng bấm Retry trên UI để chạy lại, tránh bị treo vĩnh viễn.

### 5.2. Lỗi Ollama suy luận quá lâu (Ollama Timeout)
- **Kịch bản:** Mô hình LLM nặng làm nghẽn phần cứng, thời gian sinh token vượt quá 60 giây.
- **Xử lý:** Thư viện ném `TimeoutError`. Hàm `enforce_model_call_policy()` bắt lỗi, giải phóng các cờ khóa đồng thời (lock) để không làm sập Database, sau đó trả về cảnh báo an toàn cho UI: *"Yêu cầu quá tải. Vui lòng thử mô hình nhỏ hơn."* (Redacted stacktrace).

### 5.3. Tràn cửa sổ ngữ cảnh (Context Window Overflow)
- **Kịch bản:** Người dùng truyền gói tài liệu dài 50.000 tokens vào mô hình chỉ có khả năng 8.000 tokens.
- **Xử lý:** Trước khi gửi tới LLM, `ContextBuilder` đo token ước lượng. Nếu vượt `token_budget`, hệ thống ưu tiên cắt bớt (truncate) các tài liệu phụ và gắn cờ cảnh báo *"Ngữ cảnh bị cắt bớt do quá dài"*. Nếu ngay cả phần cứng bắt buộc cũng vượt ngưỡng, hệ thống từ chối chạy (ném lỗi 400) để tiết kiệm thời gian chờ của người dùng.

## 6. Giới hạn và Hướng phát triển (Limitations/Future Work)

- **Vector Search vs Hybrid Search:** Hiện tại, Use Case 6 (Tìm kiếm) thực hiện gọi `fn::vector_search` (Cosine similarity) hoặc `fn::text_search` (BM25) một cách độc lập tùy đường dẫn. Hướng phát triển (**Planned Hardening**) là kết hợp hai luồng này thành **Hybrid Search tự động** sử dụng thuật toán gộp điểm RRF (Reciprocal Rank Fusion).
- **Trích dẫn chưa bắt buộc đồng bộ:** Use Case 7 hiện tại bóc tách thẻ trích dẫn (Citation Extraction) qua regex một cách trơn tru để hiển thị UI. Tuy nhiên, việc **bắt buộc kiểm duyệt tính hợp lệ của ID trích dẫn (Strict Validation Enforcement)** mới chỉ được cài đặt cục bộ tại một số đồ thị (như Multi-Agent). Việc ép toàn bộ các đường RAG Chat tuân thủ Strict Validation là lộ trình bắt buộc tiếp theo.