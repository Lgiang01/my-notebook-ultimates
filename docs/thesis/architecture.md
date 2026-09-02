# Kiến trúc hệ thống

Tài liệu này mô tả kiến trúc hiện tại của **My Notebook** theo góc nhìn triển khai cục bộ. Nội dung tập trung vào các thành phần đã có trong codebase, các ranh giới bảo mật, các điểm nghẽn tài nguyên và những hạng mục cần hardening trước khi công bố cho người dùng phổ thông.

## 1. Tổng quan kiến trúc ba lớp

```mermaid
flowchart TD
    subgraph Client["Lớp giao diện - Next.js/React"]
        A[Dashboard và Notebook Workspace]
        B[Studio, Podcast, Settings]
    end

    subgraph API["Lớp dịch vụ - FastAPI"]
        C[API Routers]
        D[Inbox, Notebook, Context Pack]
        E[Recipe, Digest, Export, Privacy]
        F[LangGraph Workflows]
    end

    subgraph Local["Lớp lưu trữ và suy luận cục bộ"]
        G[(SurrealDB)]
        H[Ollama]
        I[content-core]
        J[surreal_commands / embedding jobs]
    end

    A --> C
    B --> C
    C --> D
    C --> E
    D --> F
    E --> F
    F --> I
    F --> H
    D --> G
    E --> G
    J --> H
    J --> G
```

### 1.1. Lớp giao diện

Frontend nằm trong `frontend/`, dùng Next.js, React và TypeScript. Giao diện chính là workspace ba cột cho từng notebook: danh sách nguồn/ghi chú, vùng xem chi tiết và cột AI/Studio. Frontend gọi backend qua REST API, nhận trạng thái recipe bằng polling và hiển thị các kết quả như context pack, trace metadata, export hoặc chat response.

### 1.2. Lớp dịch vụ

Backend nằm trong `api/` và `my_notebook/`. FastAPI chịu trách nhiệm:

- định tuyến request;
- xác thực request qua middleware;
- điều phối notebook, context pack, recipe, privacy, export, digest và podcast;
- gọi LangGraph cho các workflow AI;
- lưu/đọc dữ liệu từ SurrealDB;
- gọi Ollama hoặc model adapter nội bộ khi cần suy luận.

### 1.3. Lớp lưu trữ và suy luận

SurrealDB lưu dữ liệu nghiệp vụ, quan hệ notebook-source-note, embedding, full-text index và log workflow. Credential lưu trong DB được mã hóa bằng Fernet.

Về lớp suy luận AI, hệ thống hỗ trợ 3 nhóm Provider với ranh giới rõ ràng:
1. **Local Provider**: Ollama running local LLM/embedding (`ollama`, `local`). Mặc định được phép hoạt động.
2. **Private LAN Provider**: LM Studio hoặc các server tương thích OpenAI trong mạng nội bộ (`lm_studio`, `openai_compatible`).
3. **External Cloud Provider**: Đường tích hợp external hiện có là Google Gemini API (`google`). Nó bị chặn mặc định và chỉ được phép khi bật `ALLOW_EXTERNAL_PROVIDERS=true`. `safety.py` vẫn phân loại các provider cloud khác là `external`, nhưng không nên mô tả chúng là đường provisioning đã triển khai trong phạm vi này.
4. **Tunnel Colab**: `COLAB_NGROK_URL` là cấu hình của đường OCR qua Colab; nó không phải endpoint Gemini hay một provider LLM.

## 2. Minh chứng Triển khai từ Codebase (Evidence)

Để chứng minh thiết kế đã được hiện thực hóa thành mã nguồn, dưới đây là bảng ánh xạ các thành phần lõi của hệ thống tới các file và hàm/class cụ thể trong dự án:

| Module chính | File code | Hàm/Class chính | Input | Output | Vai trò trong hệ thống |
| --- | --- | --- | --- | --- | --- |
| **Source Graph** | `my_notebook/graphs/source.py` | `source_graph` | Source/Ingest request | `source.full_text`, embedding job | Điều phối extraction và vectorization |
| **Context Builder** | `my_notebook/utils/context_builder.py` | `ContextBuilder` | `ContextConfig` (nguồn/ghi chú) | Prompt context + token count | Xây dựng ngữ cảnh, giới hạn dữ liệu đưa vào LLM |
| **Ask Graph** | `my_notebook/graphs/ask.py` | `ask_graph` | User query, `selected_ids` | Final answer | Pipeline Plan-search-synthesize |
| **Model Provision** | `my_notebook/ai/provision.py` | `provision_langchain_model` | `model_id`, config, context size | LangChain chat model | Trừu tượng hóa việc chọn model phù hợp |
| **Key Provider** | `my_notebook/ai/key_provider.py` | `get_api_key`, `PROVIDER_CONFIG` | `provider` name | API Key / env var | Quản lý key (DB/env) và kiểm tra `ALLOW_EXTERNAL_PROVIDERS` đối với external provider như Google Gemini |
| **Model Discovery** | `my_notebook/ai/model_discovery.py` | `discover_google_models` | Credential đã lưu hoặc `GOOGLE_API_KEY`/`GEMINI_API_KEY` | `List[DiscoveredModel]` | Tự động phát hiện model Google Gemini từ REST API Google sau provider gate |
| **AI Safety Gate** | `my_notebook/ai/safety.py` | `classify_provider_mode`, `enforce_model_call_policy` | Text, `model_id` | `AISafetyDecision` | Phân loại `local`/`private-lan`/`external` và thực thi Privacy Gate quét secret trước khi gọi API bên ngoài |
| **Citation** | `my_notebook/graphs/writer.py` | `extract_citations`, `validate_citations` | Answer, `allowed_ids` | Valid/invalid citations | Regex parse tag và kiểm soát citation giả mạo |
| **Privacy Service** | `api/privacy_service.py` | `check_privacy_gate` | Context string | Safe context (hoặc ném lỗi) | Quét Regex thông tin nhạy cảm ở biên |

## 3. Ranh giới tin cậy

Hệ thống local-first vẫn cần ranh giới rõ ràng, vì “chạy trên máy cá nhân” không tự động đồng nghĩa với an toàn.

```mermaid
flowchart LR
    A[Browser / Web Clipper] -->|Bearer token hoặc password| B[FastAPI]
    B -->|Privacy scan, config gate| C[AI workflow]
    C -->|Local model only| D[Ollama]
    C -->|Opt-in + Privacy Gate scan| F[Google Gemini / External Cloud]
    B -->|Repository layer| E[(SurrealDB)]
```

| Ranh giới | Mục tiêu |
| --- | --- |
| Client -> API | Chặn truy cập trái phép vào backend local, đặc biệt với Web Clipper và các endpoint ghi dữ liệu. |
| API -> AI workflow | Quét privacy, kiểm tra cấu hình provider và giới hạn dữ liệu đưa vào prompt. |
| AI workflow -> Local Model | Mặc định gọi provider local (Ollama) hoặc OpenAI-compatible nội bộ được cấu hình an toàn. |
| AI workflow -> External Model | Google Gemini / Cloud API classified là `external`. Bắt buộc `ALLOW_EXTERNAL_PROVIDERS=true` và vượt qua Privacy Gate scan (không chứa secret). |
| API -> Database | Gom logic truy cập DB qua repository/domain để kiểm soát kết nối và lỗi; mã hóa Fernet cho API keys. |

## 4. Kết nối SurrealDB và đồng bộ concurrency

SurrealDB được truy cập qua kết nối bất đồng bộ. Backend có cơ chế khóa bằng `asyncio.Lock` khi khởi tạo hoặc tái tạo kết nối để tránh nhiều coroutine cùng tạo client mới trong lúc kết nối cũ bị lỗi.

Cơ chế này giải quyết nhóm rủi ro:

- nhiều request cùng lúc tạo nhiều WebSocket tới SurrealDB;
- trạng thái `_db_client` bị ghi đè;
- lỗi kết nối ngắt quãng lan ra nhiều request cùng lúc;
- tài nguyên socket bị lãng phí.

Điểm cần phân biệt: khóa kết nối DB không phải khóa tài nguyên AI. Nó bảo vệ đường truy cập SurrealDB, nhưng không giới hạn số lần gọi Ollama song song.

## 5. Luồng dữ liệu chính

### 4.1. Ingestion

1. Người dùng thêm nguồn qua UI, API hoặc Web Clipper.
2. Backend tạo `Source`/Inbox item và gọi workflow xử lý nguồn.
3. `content-core` trích xuất nội dung văn bản nếu định dạng được hỗ trợ.
4. Nội dung được lưu vào `source.full_text`.
5. Tác vụ embedding tạo các dòng `source_embedding` để phục vụ truy xuất ngữ nghĩa.

### 4.2. Hỏi đáp và chat

1. Người dùng hỏi trong notebook.
2. Nếu người dùng chọn nguồn/ghi chú cụ thể, backend ưu tiên dùng trực tiếp các nội dung đã chọn.
3. Nếu không có lựa chọn cụ thể, backend thử vector search.
4. Nếu retrieval không có kết quả hoặc lỗi, backend có fallback dùng dữ liệu notebook sẵn có.
5. LLM local sinh câu trả lời, frontend hiển thị câu trả lời và citation nếu có.

### 4.3. Recipe và digest

1. Người dùng tạo context pack từ các nguồn/ghi chú đã chọn.
2. Backend xây context, kiểm tra privacy và provider mode.
3. `personal_agent_graph` chạy transformation.
4. Kết quả được lưu thành `Note`, đồng thời ghi `RecipeRun`/trace metadata.
5. Frontend polling trạng thái run và tải note đầu ra khi hoàn tất.

## 6. Phân tích nút thắt tài nguyên

### 6.1. RAM và VRAM

Trong kiến trúc này, SurrealDB và Ollama dùng chung tài nguyên máy cá nhân:

- SurrealDB cần RAM cho dữ liệu, index tìm kiếm, kết nối và truy vấn.
- Ollama cần RAM/VRAM cho model weights, KV cache, context window và batch inference.
- `content-core` và embedding worker cần CPU/RAM khi xử lý tài liệu lớn.

Khi người dùng chạy nhiều tác vụ cùng lúc, ví dụ ingest một PDF dài, hỏi đáp notebook và chạy recipe, hệ thống có thể gặp:

- hết RAM hoặc VRAM;
- tốc độ sinh token giảm mạnh;
- truy vấn DB chậm do IO/swap;
- UI polling lâu nhưng backend vẫn đang chờ model;
- lỗi không ổn định nếu Ollama bị hủy request hoặc model unload.

### 5.2. Concurrency của Local LLM

FastAPI có thể nhận nhiều request đồng thời, nhưng local LLM thường không nên xử lý nhiều generation nặng cùng lúc trên máy cá nhân. Một request context dài có thể chiếm gần hết VRAM. Nếu thêm request thứ hai, tổng tải có thể vượt ngưỡng.

Thiết kế vận hành nên bổ sung:

| Cơ chế | Mục đích |
| --- | --- |
| Global AI queue | Tuần tự hóa các tác vụ generation nặng. |
| Semaphore embedding | Giới hạn số job embedding song song khi ingest nhiều nguồn. |
| Priority queue | Ưu tiên chat/ask tương tác hơn batch recipe/digest. |
| Timeout/cancel | Dừng tác vụ quá lâu, trả trạng thái rõ ràng cho UI. |
| Resource banner | Báo cho người dùng biết đang có tác vụ AI khác chạy. |

### 6.3. Kích thước context và state

Các workflow hiện đã có `ContextBuilder` để cắt bớt context theo token budget, nhưng chưa có cơ chế quản trị đầy đủ cho mọi loại state phát sinh trong graph. Với workflow dài, state có thể phình ra vì chứa prompt, search result, intermediate answer hoặc trace. Do đó, kiến trúc nên có thêm:

- giới hạn số search branch;
- chỉ lưu ID hoặc summary thay vì full text trong state dài hạn;
- xóa intermediate field sau khi dùng;
- ghi trace rút gọn vào DB;
- phân biệt dữ liệu cần cho model và dữ liệu chỉ cần cho audit.

## 7. Xử lý Lỗi và Vết hệ thống (Error Handling & Trace)

Hệ thống local-first thường xuyên đối mặt với các lỗi phần cứng, mất kết nối, hoặc hết bộ nhớ. Các cơ chế xử lý lỗi chính:

| Tình huống Lỗi | Xử lý & Phục hồi |
| --- | --- |
| **Ollama Timeout / Crash** | API bắt lỗi timeout, ngừng tiến trình sinh text, trả về thông báo an toàn cho UI: "Mô hình AI phản hồi quá chậm". Không crash backend. |
| **Embedding Fail** | Tác vụ (Task) chạy nền được đánh dấu trạng thái `failed`, lưu `error_message`. Dữ liệu nguồn không bị hỏng, có thể retry từ UI. |
| **Context Overflow** | `ContextBuilder` chủ động chặt bớt (truncate) context theo `token_budget` trước khi gọi mô hình. Báo cảnh báo "Một phần ngữ cảnh bị cắt giảm" trong trace. |
| **SurrealDB Disconnect** | Sử dụng `asyncio.Lock` tái thiết lập kết nối (reconnect) khi query thất bại. Nếu DB sập hẳn, API trả HTTP 500 lỗi kết nối. |
| **Backend Restart** | Tác vụ AI như RecipeRun có lưu trạng thái `processing`. Khi khởi động lại, hệ thống có thể tìm và đánh dấu `failed` hoặc resume các tác vụ dở dang. |

### 7.1. Mẫu Metadata Trace (RecipeRun Trace Sample)

Dưới đây là một ví dụ minh họa về cấu trúc siêu dữ liệu dạng JSON được lưu trữ cùng kết quả sinh ra của mô hình, giúp hỗ trợ debug và cung cấp tính minh bạch (Traceability):

```json
{
  "run_id": "recipe_run:01J0...",
  "recipe_name": "Tóm tắt Insight",
  "model_id": "llama3.1:8b",
  "retrieval_mode": "selected_context",
  "input_tokens": 1450,
  "output_tokens": 320,
  "execution_time_ms": 12500,
  "status": "completed",
  "used_sources": ["source:docs1", "note:note5"],
  "hallucination_warnings": []
}
```

## 8. Đánh đổi kiến trúc

| Quyết định | Lợi ích | Chi phí / rủi ro |
| --- | --- | --- |
| Local-first với Ollama | Dữ liệu không rời máy người dùng, không phát sinh phí token cloud. | Phụ thuộc phần cứng; model nhỏ dễ sai JSON hoặc suy luận yếu hơn cloud model. |
| SurrealDB đa mô hình | Một hệ lưu document, graph, full-text và vector data. | Hệ sinh thái trẻ hơn PostgreSQL; cần kiểm thử kỹ migration và search function. |
| REST + polling cho UI | Đơn giản, dễ debug, đủ dùng với localhost. | Không tối ưu cho nhiều user đồng thời hoặc job realtime phức tạp. |
| LangGraph workflows | Tách node rõ ràng, dễ mô tả trace và mở rộng. | Cần quản lý state, timeout và parser fallback để ổn định với local LLM. |

## 9. Kết luận kiến trúc

Kiến trúc hiện tại đã chứng minh được đường chạy cốt lõi của một AI knowledge cockpit cục bộ: giao diện notebook, backend FastAPI, SurrealDB, Ollama, LangGraph, privacy gate và trace metadata. Để chuyển từ bản kỹ thuật sang sản phẩm dùng rộng rãi, phần quan trọng nhất là bổ sung lớp điều phối tài nguyên local, hàng đợi suy luận, trạng thái job bền vững và bộ benchmark vận hành trên cấu hình phần cứng thực tế.
