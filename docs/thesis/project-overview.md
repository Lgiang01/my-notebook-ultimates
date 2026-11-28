# Tổng quan Dự án My Notebook

## 1. Định vị Báo cáo Khóa luận

**My Notebook** không được thiết kế như một sản phẩm thương mại hoàn chỉnh (production-ready) nhằm cạnh tranh với các giải pháp SaaS khổng lồ trên thị trường. Thay vào đó, đây là **một hệ thống thử nghiệm có kiến trúc đầy đủ nhằm minh họa và hiện thực các kỹ thuật AI hiện đại trong xử lý tri thức cá nhân local-first**.

Đồ án này tập trung hiện thực một hệ thống mang phong cách NotebookLM nhằm chứng minh khả năng vận dụng các kiến thức cốt lõi của Khoa học máy tính và Trí tuệ nhân tạo, bao gồm:
- Data pipeline và NLP preprocessing.
- Chunking, Embedding và Vector Storage.
- Kỹ thuật RAG (Retrieval-Augmented Generation).
- LLM workflow orchestration (LangChain & LangGraph).
- Thiết kế hệ thống AI có kiểm soát ranh giới dữ liệu (Privacy Gate).

Bằng việc ép toàn bộ hệ thống (dữ liệu, vector index, LLM) phải chạy cục bộ trên máy cá nhân, hệ thống đối mặt và phải giải quyết trực tiếp các bài toán về giới hạn tài nguyên (RAM/VRAM), quản trị ngữ cảnh (Context budget), và kiểm soát tính xác thực của luồng dữ liệu (Citation generation). Sản phẩm phần mềm cuối cùng chính là phương tiện minh chứng cho những kiến thức này.

### 1.1. Bốn nhóm bài toán được giải quyết
Để hiện thực hóa mục tiêu trên, dự án xây dựng các module để xử lý bốn bài toán chính:
1. **Thu nhận tri thức cá nhân:** Nạp tài liệu từ file, văn bản, URL hoặc Web Clipper vào một không gian làm việc có cấu trúc.
2. **Tìm kiếm và hỏi đáp theo chứng cứ:** RAG pipeline cho phép người dùng hỏi trên các tài liệu đã nạp, sinh câu trả lời có nguồn dẫn (citation tag).
3. **Tự động hóa xử lý nội dung:** Áp dụng luồng đồ thị (Stateful Graph) để tự động hóa trích xuất insight, tóm tắt, biến đổi nội dung qua các công thức (Recipes).
4. **Bảo vệ quyền riêng tư:** Thiết lập các "chốt chặn bảo mật" (Privacy scanner, Safe export) ngay tại biên hệ thống nhằm ngăn chặn dữ liệu rò rỉ khi tương tác với AI.

### 1.2. Các Báo cáo Chuyên đề và Đối sánh Chuyên sâu
Để cung cấp cái nhìn chi tiết và khoa học nhất về kiến trúc hệ thống, hệ thống tài liệu luận văn bổ sung 3 chuyên đề chuyên sâu gắn liền với mã nguồn thực tế:
- **[`01-rag-ocr-langgraph-deepdive.md`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/docs/thesis/01-rag-ocr-langgraph-deepdive.md):** Phân tích chuyên sâu RAG Pipeline, OCR Extraction, Ingestion Pipeline và Điều phối Luồng Đồ thị LangGraph.
- **[`02-ai-generation-podcast-tts.md`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/docs/thesis/02-ai-generation-podcast-tts.md):** Phân tích chi tiết quy trình Sinh văn bản AI (Ask Graph, Context Pack), Sinh tóm tắt (Transformation Graph), Sinh kịch bản Podcast đa phân đoạn và Tổng hợp âm thanh Gemini TTS.
- **[`03-comparison-notebooklm.md`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/docs/thesis/03-comparison-notebooklm.md):** Báo cáo đối sánh chi tiết giữa My Notebook và Google NotebookLM về mặt kiến trúc, tính quyền riêng tư, chi phí vận hành và khả năng tuỳ biến.

## 2. Bảng Ánh xạ Kiến thức và Codebase

Báo cáo khóa luận này đánh giá sự thành công thông qua mức độ vận dụng lý thuyết vào thực tế. Dưới đây là bảng tổng hợp các kiến thức/kỹ thuật đã học được áp dụng vào dự án và minh chứng trong codebase:

| Kiến thức/Kỹ thuật | Module thể hiện | Kết quả đã có trong codebase & Tài liệu chi tiết |
| --- | --- | --- |
| **NLP/Text processing** | `content-core`, source pipeline | Trích xuất văn bản từ nguồn đầu vào, chuẩn hóa và lưu `source.full_text`. ([`01-rag-ocr-langgraph-deepdive.md`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/docs/thesis/01-rag-ocr-langgraph-deepdive.md)) |
| **Chunking** | Data pipeline / embedding job | Tài liệu được chia nhỏ thành các chunk dựa trên token budget. |
| **Embedding** | Ollama embedding + `source_embedding` | Chuyển đổi văn bản thành vector, lưu trữ phục vụ retrieval. |
| **Vector Search** | SurrealDB `fn::vector_search` | Truy xuất các chunk có độ tương đồng ngữ nghĩa với câu hỏi. |
| **BM25/Text Search** | SurrealDB text index / `fn::text_search` | Hỗ trợ truy vấn chính xác theo keyword hoặc mã số. |
| **RAG & Citation** | Ask/Chat pipeline | Quy trình hỏi đáp: lấy ngữ cảnh → ghép prompt → sinh câu trả lời có thẻ trích dẫn `[source:id]`. ([`01-rag-ocr-langgraph-deepdive.md`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/docs/thesis/01-rag-ocr-langgraph-deepdive.md)) |
| **Context Management** | `ContextPack` & `token_utils` | Ước lượng token và cắt giảm context theo giới hạn của model cục bộ. ([`02-ai-generation-podcast-tts.md`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/docs/thesis/02-ai-generation-podcast-tts.md)) |
| **LLM Orchestration** | LangChain model adapter & `Prompter` | Chuẩn hóa interface gọi mô hình, quản lý Jinja prompt template và output parser. |
| **Workflow Orchestration** | LangGraph graphs | Điều phối luồng xử lý nhiều bước có trạng thái (`source_graph`, `ask_graph`, `transformation_graph`). |
| **Multi-Agent System** | `multi_agent_graph` | Phân rã vai trò: Researcher → Critic → Writer để tăng chất lượng và hậu kiểm. |
| **Podcast Scripting & TTS** | `podcast_service.py` | Sinh kịch bản thoại JSON qua Jinja templates, tổng hợp audio WAV bằng Google Gemini TTS. ([`02-ai-generation-podcast-tts.md`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/docs/thesis/02-ai-generation-podcast-tts.md)) |
| **Privacy/Safety** | Privacy Gate, Safe Export | Quét regex chặn secret, redaction (che mờ) thông tin nhạy cảm. |
| **Traceability** | `RecipeRun`, `AgentWorkflowRun` | Lưu lại trạng thái, đầu ra (Note), và siêu dữ liệu (metadata) nguồn gốc. |
| **UI Evidence Workflow** | Evidence Workspace (Frontend) | Giao diện chọn source/note để tạo context pack và chạy recipe trực quan. |

## 3. Kiến trúc hệ thống dạng tầng (Layered Architecture)

Mặc dù là hệ thống thử nghiệm, dự án tuân thủ thiết kế phân tầng rõ rệt để tách bạch các vùng trách nhiệm xử lý:

```mermaid
flowchart TD
    subgraph UI["1. Lớp giao diện (Frontend Cockpit)"]
        A[Next.js Dashboard / Notebook Workspace / Studio / Settings]
    end
    subgraph API["2. Lớp ứng dụng & Dịch vụ (Application Layer)"]
        B[FastAPI Gateway / REST API Routers / Background Tasks]
        C[Services: Inbox, ContextPack, Podcast, Daily Digest, Export, Privacy]
    end
    subgraph WF["3. Lớp điều phối Workflow (Orchestration Layer)"]
        D[LangGraph: source_graph, ask_graph, transformation_graph, multi_agent_graph]
    end
    subgraph AB["4. Lớp trừu tượng hóa mô hình (AI Abstraction Layer)"]
        E[LangChain Client / Local Model Adapters / Prompter Jinja Templates]
    end
    subgraph INF["5. Hạ tầng cục bộ & Synthesis Engine (Local Infrastructure & Engines)"]
        F[(SurrealDB - Vector / Checkpoints)]
        G[Ollama - Local LLM / Embedding Engine]
        H[Google Gemini TTS Engine / Audio Artifacts]
    end

    A <-->|REST API / SSE| B
    B <--> C
    C <--> D
    D <--> E
    E <--> F
    E <--> G
    C <--> H
    C <--> F
```

## 4. Kết quả đạt được

Hệ thống đã hiện thực hóa thành công một pipeline xử lý tri thức local-first gồm các thành phần sau:

### 4.1. Kết quả về xử lý dữ liệu
- Có pipeline ingest hỗ trợ nạp tài liệu từ văn bản, URL, file PDF/TXT.
- Có lưu trữ cấu trúc `Source`, `Note`.
- Đã có luồng trích xuất văn bản thô (`source.full_text`), chia chunk tự động và nhúng embedding nền.
- Có vector index và text index cơ bản hoạt động trên SurrealDB.

### 4.2. Kết quả về RAG
- Có tính năng hỏi đáp chỉ dùng các source/note được chỉ định thủ công (ưu tiên chứng cứ).
- Có vector search tự động cho tìm kiếm ngữ cảnh khi không chỉ định chứng cứ.
- Có fallback xử lý ngoại lệ khi truy xuất lỗi hoặc rỗng.
- Có prompt grounding yêu cầu mô hình đính kèm citation tag.
- Có logic trích xuất (extraction) citation tag từ câu trả lời của mô hình.

### 4.3. Kết quả về Workflow AI & Podcast Generation
- Đã định nghĩa và thực thi thành công các đồ thị LangGraph: `Source Graph`, `Ask Graph`, `Transformation Graph`, `Multi-Agent Graph`.
- Hỗ trợ sinh Podcast đa phân đoạn: Outline -> Transcript (Solo / Multi-speaker) -> Gemini TTS Synthesis (`.wav`).
- Có lưu metadata (trace) cho từng công việc để phục vụ truy vết dữ liệu (audit).

### 4.4. Kết quả về Local-first & Safety
- Ollama đóng vai trò là đường chạy LLM độc lập hoàn toàn.
- SurrealDB đóng vai trò cơ sở dữ liệu và lưu checkpoint đa mô hình cục bộ.
- Có `Privacy Gate` quét chặn bí mật (secrets).
- Có `Safe Export` với tùy chọn làm sạch/loại bỏ ghi chú nhạy cảm.

### 4.5. Kết quả về UI/UX
- Đã triển khai workspace ba cột (Danh sách chứng cứ - Khung Chat/Recipe - Khung Nội dung nguồn).
- Giao diện cho phép gom nhóm chứng cứ (Context Pack) và tạo Podcast trong Studio.
- Hiển thị kết quả (Note), câu trả lời, trình phát âm thanh (Audio player) và siêu dữ liệu vết (Trace metadata).

## 5. Phạm vi không thực hiện (Out of Scope)
Để tập trung minh chứng các kiến thức cốt lõi của khóa luận, hệ thống chủ động không thực hiện các chức năng sau:
- **Hệ thống SaaS nhiều người dùng:** Dự án là Single-user local-first, không có thiết kế phân quyền nhóm hay đồng bộ cloud trực tuyến.
- **Tối ưu hóa OCR ở cấp độ nhận dạng cao:** OCR chỉ được tích hợp như một nhánh xử lý phụ thuộc thư viện cho file ảnh/scan. Việc làm sạch nhiễu quang học không phải là trọng tâm.
- **Đóng gói sản phẩm thương mại:** Không có installer hoàn chỉnh kiểu "1-click install" hay quản lý bộ nhớ ở mức hệ điều hành. Hệ thống cần được cài đặt thông qua môi trường phát triển (Python/Node/Docker).
- **Benchmarking tải lớn:** Hệ thống không được thiết kế để chịu tải (High Load) với hàng ngàn request đồng thời, do giới hạn vật lý của Local LLM.

Đây là cơ sở thực tiễn minh chứng rằng các kỹ thuật AI hiện đại không chỉ tồn tại trên lý thuyết hoặc trên mây (cloud), mà hoàn toàn có thể được tổ chức thành một cấu trúc mạch lạc, có phương pháp luận ngay tại máy cá nhân.
