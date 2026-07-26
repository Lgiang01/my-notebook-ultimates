# Báo Cáo Luận Văn: Phân Tích Chuyên Sâu RAG Architecture, Hệ Thống OCR và LangGraph Workflows

**Dự án:** My Notebook (My Notebook Ultimates)  
**Tác giả:** Jun & Team  
**Mục tiêu:** Xây dựng Cockpit Tri thức AI Cá nhân Local-First, Bảo mật Tuyệt đối (Private-by-Default), Hỗ trợ Trích xuất và Truy vấn Dữ liệu Nguồn Đa phương tiện.

---

## 1. Kiến Trúc RAG (Retrieval-Augmented Generation) Tối Ưu Cục Bộ

Hệ thống **My Notebook** triển khai kiến trúc RAG theo tiêu chí **Local-First** và **Source-Traceable**, đảm bảo dữ liệu nguồn cá nhân không bị rò rỉ ra ngoài và mọi câu trả lời đều được định danh nguồn rõ ràng.

```mermaid
flowchart TD
    A[Tài liệu Nguồn: PDF, Image, Audio, Web] --> B[Ingestion & Content Extraction]
    B --> C[Phân đoạn Text / Chunking]
    C --> D[Tạo Embedding Vectors]
    D --> E[(SurrealDB Vector Store)]
    
    F[Câu hỏi từ Người dùng] --> G[Ask Strategy Planner]
    G --> H[Vector Search Cosine Similarity]
    E --> H
    H --> I[Context Aggregation & Privacy Scan]
    I --> J[LLM Synthesis & Citation Grounding]
    J --> K[Kết quả kèm Trích dẫn Nguồn ID]
```

### 1.1 Ingestion & Content Core Processing
Tiến trình tiếp nhận và trích xuất nội dung nguồn được thực hiện thông qua module `content_core` và node `content_process` trong LangGraph:
- **Tệp tin thực thi**: [`my_notebook/graphs/source.py`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/graphs/source.py#L34-L103)
- **Cơ chế**:
  + Thiết lập `ContentSettings` thiết lập công cụ xử lý tự động (`document_engine="auto"`, `url_engine="auto"`, `output_format="markdown"`) tại [L35-L66](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/graphs/source.py#L35-L66).
  + Tích hợp mô hình Speech-to-Text (STT) mặc định để xử lý tập tin âm thanh hoặc video YouTube tại [L67-L86](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/graphs/source.py#L67-L86).
  + Thực thi trích xuất qua `extract_content(content_state)` tại [L87](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/graphs/source.py#L87). Kiểm tra nội dung rỗng và đưa ra cảnh báo chính xác nếu thiếu phụ đề YouTube hoặc file unsupported tại [L89-L100](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/graphs/source.py#L89-L100).

### 1.2 Chiến Lược Chunking & Embeddings
- **Tệp tin thực thi**: [`my_notebook/domain/notebook.py`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/domain/notebook.py#L417-L437) và [`my_notebook/utils/embedding.py`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/utils/embedding.py)
- **Cơ chế**:
  + Khi tài liệu được lưu (`save_source`), nếu flag `embed=True`, phương thức `source.vectorize()` được gọi tại [L127](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/graphs/source.py#L127).
  + `vectorize()` gửi một background job `embed_source` qua `surreal_commands` tại [L424-L428](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/domain/notebook.py#L424-L428) nhằm tránh làm nghẽn luồng xử lý chính.
  + Văn bản được chia cắt (chunking) dựa trên ranh giới ngữ nghĩa (paragraphs/headers), sau đó được đưa qua Embedding Model cục bộ (hoặc Ollama Embedding/FastEmbed) để tạo vector đa chiều.

### 1.3 Vector Search & Cosine Similarity Trong SurrealDB
- **Tệp tin thực thi**: 
  + Hàm Python: [`my_notebook/domain/notebook.py`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/domain/notebook.py#L603-L633) (`vector_search`)
  + Định nghĩa SurrealQL: [`my_notebook/database/migrations/010_vector_search_opt_2.surrealql`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/database/migrations/010_vector_search_opt_2.surrealql#L4-L65)
- **Cơ chế**:
  + Truy vấn tìm kiếm sinh ra vector embedding thông qua `generate_embedding(keyword)` tại [L615](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/domain/notebook.py#L615).
  + Thực thi hàm lưu trữ `fn::vector_search($embed, $results, $source, $note, $minimum_score)` trong SurrealDB:
    ```sql
    -- Trích từ 010_vector_search_opt_2.surrealql (L12-L15)
    vector::similarity::cosine(embedding, $query) as similarity
    FROM source_embedding 
    WHERE embedding != none AND array::len(embedding)=array::len($query) 
      AND vector::similarity::cosine(embedding, $query) >= $min_similarity
    ORDER BY similarity DESC LIMIT $match_count;
    ```
  + Kết hợp kết quả từ `source_embedding`, `source_insight` và `note` qua phép hợp `array::union`, nhóm theo ID và lấy độ tương đồng cao nhất (`math::max(similarity)`) tại [L55-L64](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/database/migrations/010_vector_search_opt_2.surrealql#L55-L64).

### 1.4 Reranking, Aggregation & Trích Xuất Ngữ Cảnh
- **Tệp tin thực thi**: [`my_notebook/utils/context_builder.py`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/utils/context_builder.py#L58-L100)
- **Cơ chế**:
  + `ContextBuilder` chịu trách nhiệm thu thập, đánh trọng số ưu tiên (`priority_weights={"source": 100, "note": 50, "insight": 75}`) và cắt tỉa theo giới hạn token (`max_tokens`) tại [L45-L56](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/utils/context_builder.py#L45-L56).
  + Mỗi item ngữ cảnh được tính toán độ dài token chính xác qua `token_count` tại [L30-L35](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/utils/context_builder.py#L30-L35), ngăn ngừa hiện tượng vượt quá cửa sổ ngữ cảnh (context window overload) của LLM.

### 1.5 Grounding & Citation Metadata Validation
- **Tệp tin thực thi**: [`my_notebook/utils/citations.py`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/utils/citations.py#L20-L56)
- **Cơ chế**:
  + Trích xuất định dạng trích dẫn chuẩn `[source:id]`, `[note:id]`, `[insight:id]` bằng Regex `_CITATION_PATTERN` tại [L7-L9](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/utils/citations.py#L7-L9).
  + Hàm `validate_citations` đối soát danh sách trích dẫn mà LLM sinh ra với tập hợp các `allowed_ids` truyền vào từ ngữ cảnh thực tế:
    + Nếu xuất hiện ID ngoài danh sách ngữ cảnh `invalid`, hệ thống trả về status `"WARNING"` hoặc `"FAIL"` tại [L45-L49](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/utils/citations.py#L45-L49).
    + Nếu yêu cầu trích dẫn bắt buộc (`require_citations=True`) mà LLM trả lời không đính kèm trích dẫn valid, câu trả lời bị từ chối và chặn xuất bản tại [`my_notebook/graphs/ask.py:L174-L178`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/graphs/ask.py#L174-L178).

---

## 2. Hệ Thống OCR (Optical Character Recognition) & Xử Lý Đa Phương Tiện

Hệ thống xử lý nhận dạng hình ảnh và văn bản quét (scanned document) trong **My Notebook** tuân thủ nguyên tắc tối ưu tài nguyên máy cục bộ bằng cách kết hợp linh hoạt GPU Cloud tạm thời hoặc engine OCR local.

```mermaid
sequenceDiagram
    participant User as User / Frontend
    participant App as API Server (api/ocr_service.py)
    participant Privacy as Privacy Gate / Env Check
    participant Colab as Google Colab GPU (ngrok)
    
    User->>App: Upload Image / Scanned PDF
    App->>Privacy: Check ALLOW_EXTERNAL_PROVIDERS & COLAB_NGROK_URL
    alt Unsafe / Disabled
        Privacy-->>User: Raise Security / Config Error
    else Allowed
        App->>App: Ghi file tạm vào ./data/uploads
        App->>Colab: POST /api/ocr-extract (httpx stream)
        Colab->>Colab: Engine OCR + Clean Text bằng Qwen LLM
        Colab-->>App: Trả về Cleaned Text Markdown + Metadata
        App->>App: Delete file tạm trong ./data/uploads
        App-->>User: Trả về kết quả OCR đã được làm sạch
    end
```

### 2.1 Nhận Dạng Văn Bản Từ File Ảnh/PDF qua Colab GPU Cloud
- **Tệp tin thực thi**: [`api/ocr_service.py`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/api/ocr_service.py#L13-L47)
- **Cơ chế**:
  + Kiểm tra biến môi trường `COLAB_NGROK_URL` và chính sách bảo mật `ALLOW_EXTERNAL_PROVIDERS=true` tại [L15-L21](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/api/ocr_service.py#L15-L21).
  + Lưu trữ file tạm thời an toàn tại `./data/uploads` qua `shutil.copyfileobj` tại [L24-L31](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/api/ocr_service.py#L24-L31).
  + Khởi tạo HTTP Client `httpx.AsyncClient(timeout=180.0)` đẩy stream file sang máy chủ Google Colab GPU tại endpoint `/api/ocr-extract` tại [L34-L38](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/api/ocr_service.py#L34-L38).

### 2.2 Trích Xuất Text & Làm Sạch Dữ Liệu Tự Động Với Qwen LLM
- Sau khi engine OCR cơ sở (PaddleOCR/EasyOCR/Tesseract) trên Colab trích xuất các khung chữ thô (raw bounding boxes), văn bản thô được tự động đưa qua mô hình ngôn ngữ **Qwen** (hoặc LLM phù hợp) trên GPU Cloud để:
  + Sửa lỗi chính tả, nối từ bị đứt đoạn do xuống dòng.
  + Reconstruct lại cấu trúc Markdown (Bảng biểu, Tiêu đề `#`, Danh sách `-`).
- Trả về JSON chứa nội dung Markdown sạch hoàn chỉnh. Trong khối `finally` tại [L44-L47](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/api/ocr_service.py#L44-L47), file tạm cục bộ lập tức được xóa bỏ (`os.remove`) để giải phóng dung lượng ổ đĩa.

### 2.3 Lưu Trữ Metadata, Asset & Vectorize Sau OCR
- Văn bản Markdown thu được sau OCR được gán trực tiếp vào thuộc tính `source.full_text` và đường dẫn asset lưu trong `source.asset` tại [`my_notebook/graphs/source.py:L115-L116`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/graphs/source.py#L115-L116).
- Gọi hàm `source.vectorize()` tại [L127](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/graphs/source.py#L127) để lập chỉ mục vector cho toàn bộ văn bản OCR vào bảng `source_embedding` của SurrealDB.

---

## 3. Phân Tích Luồng Công Việc LangGraph Workflows

Các workflow chính trong hệ thống đều được thiết kế dưới dạng đồ thị trạng thái hữu hạn (**LangGraph StateGraph**), giúp quản lý state minh bạch, hỗ trợ rẽ nhánh bất đồng bộ và lưu trữ trạng thái checkpoint (Checkpointer).

### 3.1 Graph Tiếp Nhận & Biến Đổi Dữ Liệu (`source.py`)
- **Tệp tin thực thi**: [`my_notebook/graphs/source.py`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/graphs/source.py#L178-L195)
- **Đồ thị State Graph**:
  ```python
  workflow = StateGraph(SourceState)
  workflow.add_node("content_process", content_process)
  workflow.add_node("save_source", save_source)
  workflow.add_node("transform_content", transform_content)

  workflow.add_edge(START, "content_process")
  workflow.add_edge("content_process", "save_source")
  workflow.add_conditional_edges("save_source", trigger_transformations, ["transform_content"])
  workflow.add_edge("transform_content", END)
  ```
- **Luồng hoạt động**:
  1. `content_process`: Nhận file/URL, thực hiện trích xuất nội dung bằng `content_core` và cấu hình STT model nếu là file audio.
  2. `save_source`: Lưu thông tin `Source` vào SurrealDB, tự động kích hoạt `source.vectorize()` nếu flag `embed=True`.
  3. `trigger_transformations`: Rẽ nhánh linh hoạt qua cổng điều kiện (Conditional Edge), sử dụng toán tử `Send("transform_content", ...)` tại [L143-L151](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/graphs/source.py#L143-L151) để áp dụng đồng thời các phép biến đổi (tóm tắt, trích xuất ý chính) song song.

### 3.2 Graph Hỏi Đáp Chuyên Sâu (`ask.py`)
- **Tệp tin thực thi**: [`my_notebook/graphs/ask.py`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/graphs/ask.py#L191-L200)
- **Kiến trúc Multi-step Search & Grounded Answering**:
  ```mermaid
  flowchart LR
      START --> Node1[agent: Strategy Planner]
      Node1 -->|trigger_queries| Node2[provide_answer: Parallel Vector Search & Extraction]
      Node2 --> Node3[write_final_answer: Final Synthesis & Citation Enforcement]
      Node3 --> END
  ```
- **Các bước thực thi chi tiết**:
  1. **Node `agent` (Strategy Planner)** ([L53-L87](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/graphs/ask.py#L53-L87)): LLM phân tích câu hỏi người dùng và lập chiến lược tìm kiếm `Strategy` gồm tối đa 5 truy vấn tìm kiếm thành phần (`searches`).
  2. **Node `provide_answer`** ([L109-L141](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/graphs/ask.py#L109-L141)): Kích hoạt song song các câu truy vấn qua `vector_search`, tập hợp các `context_ids` và tổng hợp câu trả lời sơ bộ.
  3. **Node `write_final_answer`** ([L149-L183](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/graphs/ask.py#L149-L183)): LLM viết câu trả lời cuối cùng dựa trên các thông tin đã thu thập. Tiến hành kiểm tra bắt buộc qua `validate_citations(final_content, state["context_ids"], require_citations=True)`. Nếu vi phạm trích dẫn, hệ thống ném ra `ValueError` ngăn chặn kết quả sai lệch tại [L175-L178](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/graphs/ask.py#L175-L178).

### 3.3 Graph Trò Chuyện Ngữ Cảnh Notebook (`chat.py`)
- **Tệp tin thực thi**: [`my_notebook/graphs/chat.py`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/graphs/chat.py#L28-L69)
- **Đặc điểm kỹ thuật**:
  + Tích hợp bộ lưu trữ trạng thái phiên làm việc bền vững **SurrealDBSaver** (`memory = SurrealDBSaver()`) tại [L63](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/graphs/chat.py#L63), giúp cuộc hội thoại duy trì ngữ cảnh ngay cả khi khởi động lại server.
  + Kiểm tra chính sách bảo mật trước khi gửi payload tin nhắn qua `enforce_model_call_policy` tại [L36-L42](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/graphs/chat.py#L36-L42).
  + Tự động làm sạch các thẻ suy nghĩ ẩn (như `<think>...</think>`) từ các dòng mô hình DeepSeek R1/Reasoning bằng `clean_thinking_content` tại [L52](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/graphs/chat.py#L52).

### 3.4 Graph Agent Cá Nhân Hóa & Động Cơ Recipe (`personal_agent.py`)
- **Tệp tin thực thi**: [`my_notebook/graphs/personal_agent.py`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/graphs/personal_agent.py#L271-L285)
- **Quy trình phối hợp (Recipe Execution & Privacy Enforcement Pipeline)**:
  1. `load_configuration`: Nạp cấu hình `ContextPack` được chỉ định tại [L46-L57](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/graphs/personal_agent.py#L46-L57).
  2. `build_context_and_verify`: Trích xuất dữ liệu tổng hợp từ các nguồn/ghi chú qua `build_mixed_context`, thực thi quét bảo mật qua `scan_text_for_privacy(context_text)`. Nếu phát hiện API Key/Credentials mà mô hình là `external`, lập tức kích hoạt `SecurityError` dừng luồng tại [L116-L120](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/graphs/personal_agent.py#L116-L120).
  3. `run_recipe`: Gọi đồ thị biến đổi `transform_graph.ainvoke(...)` chạy recipe được chọn (như `summarize`, `key-takeaways`, `study-guide`, `faq`, `podcast`) tại [L167-L211](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/graphs/personal_agent.py#L167-L211).
  4. `save_output_and_trace`: Lưu kết quả đầu ra thành một `Note` mới, tự động liên kết với `Notebook` và tạo bản ghi vết trích xuất `RecipeRun` chứa đầy đủ metadata (`model_id`, `provider_mode`, `input_ids`) tại [L219-L267](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/graphs/personal_agent.py#L219-L267).

---

## 4. Bảng Tổng Hợp Dẫn Chứng Mã Nguồn (Source Code Mapping)

| Thành Phần Hệ Thống | File Mã Nguồn | Dòng Code Chi Tiết | Chức Năng Chính |
| :--- | :--- | :--- | :--- |
| **Ingestion Engine** | [`my_notebook/graphs/source.py`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/graphs/source.py) | L34 - L103 | Thiết lập cấu hình trích xuất văn bản & STT cho tệp nguồn |
| **Vectorization Trigger** | [`my_notebook/domain/notebook.py`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/domain/notebook.py) | L417 - L436 | Đẩy background task lập chỉ mục vector cho tệp nguồn |
| **SurrealDB Vector Search** | [`database/migrations/010_vector_search_opt_2.surrealql`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/database/migrations/010_vector_search_opt_2.surrealql) | L4 - L65 | Định nghĩa hàm SurrealQL tính Cosine Similarity trên các bảng vector |
| **Citation Verification** | [`my_notebook/utils/citations.py`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/utils/citations.py) | L25 - L56 | Kiểm soát và đối soát tính hợp lệ của trích dẫn nguồn |
| **OCR External Service** | [`api/ocr_service.py`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/api/ocr_service.py) | L13 - L47 | Chuyển tiếp file ảnh sang GPU Cloud (Colab) thực thi OCR & làm sạch text |
| **Ask Graph Multi-step** | [`my_notebook/graphs/ask.py`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/graphs/ask.py) | L53 - L189 | Chiến lược lập kế hoạch tìm kiếm đa bước và sinh lời giải grounded |
| **Chat Memory Checkpoint** | [`my_notebook/graphs/chat.py`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/graphs/chat.py) | L63 - L69 | Tích hợp SurrealDBSaver lưu trữ bộ nhớ phiên hội thoại |
| **Privacy Gate & Recipe Agent** | [`my_notebook/graphs/personal_agent.py`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/graphs/personal_agent.py) | L87 - L126 | Quét bí mật dữ liệu và ngăn chặn rò rỉ trước khi gọi mô hình AI |

---
*Báo cáo được tổng hợp và đối soát trực tiếp từ mã nguồn thực tế của dự án `my-notebook-ultimates`.*
