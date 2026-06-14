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

SurrealDB lưu dữ liệu nghiệp vụ, quan hệ notebook-source-note, embedding, full-text index và log workflow. Ollama chạy LLM/embedding local. `content-core` xử lý trích xuất nội dung từ nguồn đầu vào, còn các job embedding được kích hoạt qua domain method và cơ chế command/worker của dự án.

## 2. Ranh giới tin cậy

Hệ thống local-first vẫn cần ranh giới rõ ràng, vì “chạy trên máy cá nhân” không tự động đồng nghĩa với an toàn.

```mermaid
flowchart LR
    A[Browser / Web Clipper] -->|Bearer token hoặc password| B[FastAPI]
    B -->|Privacy scan, config gate| C[AI workflow]
    C -->|Local model only| D[Ollama]
    B -->|Repository layer| E[(SurrealDB)]
```

| Ranh giới | Mục tiêu |
| --- | --- |
| Client -> API | Chặn truy cập trái phép vào backend local, đặc biệt với Web Clipper và các endpoint ghi dữ liệu. |
| API -> AI workflow | Quét privacy, kiểm tra cấu hình provider và giới hạn dữ liệu đưa vào prompt. |
| AI workflow -> Model | Mặc định chỉ gọi provider local hoặc OpenAI-compatible nội bộ được cấu hình an toàn. |
| API -> Database | Gom logic truy cập DB qua repository/domain để kiểm soát kết nối và lỗi. |

## 3. Kết nối SurrealDB và đồng bộ concurrency

SurrealDB được truy cập qua kết nối bất đồng bộ. Backend có cơ chế khóa bằng `asyncio.Lock` khi khởi tạo hoặc tái tạo kết nối để tránh nhiều coroutine cùng tạo client mới trong lúc kết nối cũ bị lỗi.

Cơ chế này giải quyết nhóm rủi ro:

- nhiều request cùng lúc tạo nhiều WebSocket tới SurrealDB;
- trạng thái `_db_client` bị ghi đè;
- lỗi kết nối ngắt quãng lan ra nhiều request cùng lúc;
- tài nguyên socket bị lãng phí.

Điểm cần phân biệt: khóa kết nối DB không phải khóa tài nguyên AI. Nó bảo vệ đường truy cập SurrealDB, nhưng không giới hạn số lần gọi Ollama song song.

## 4. Luồng dữ liệu chính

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

## 5. Phân tích nút thắt tài nguyên

### 5.1. RAM và VRAM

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

### 5.3. Kích thước context và state

Các workflow hiện đã có `ContextBuilder` để cắt bớt context theo token budget, nhưng chưa có cơ chế quản trị đầy đủ cho mọi loại state phát sinh trong graph. Với workflow dài, state có thể phình ra vì chứa prompt, search result, intermediate answer hoặc trace. Do đó, kiến trúc nên có thêm:

- giới hạn số search branch;
- chỉ lưu ID hoặc summary thay vì full text trong state dài hạn;
- xóa intermediate field sau khi dùng;
- ghi trace rút gọn vào DB;
- phân biệt dữ liệu cần cho model và dữ liệu chỉ cần cho audit.

## 6. Đánh đổi kiến trúc

| Quyết định | Lợi ích | Chi phí / rủi ro |
| --- | --- | --- |
| Local-first với Ollama | Dữ liệu không rời máy người dùng, không phát sinh phí token cloud. | Phụ thuộc phần cứng; model nhỏ dễ sai JSON hoặc suy luận yếu hơn cloud model. |
| SurrealDB đa mô hình | Một hệ lưu document, graph, full-text và vector data. | Hệ sinh thái trẻ hơn PostgreSQL; cần kiểm thử kỹ migration và search function. |
| REST + polling cho UI | Đơn giản, dễ debug, đủ dùng với localhost. | Không tối ưu cho nhiều user đồng thời hoặc job realtime phức tạp. |
| LangGraph workflows | Tách node rõ ràng, dễ mô tả trace và mở rộng. | Cần quản lý state, timeout và parser fallback để ổn định với local LLM. |

## 7. Kết luận kiến trúc

Kiến trúc hiện tại đã chứng minh được đường chạy cốt lõi của một AI knowledge cockpit cục bộ: giao diện notebook, backend FastAPI, SurrealDB, Ollama, LangGraph, privacy gate và trace metadata. Để chuyển từ bản kỹ thuật sang sản phẩm dùng rộng rãi, phần quan trọng nhất là bổ sung lớp điều phối tài nguyên local, hàng đợi suy luận, trạng thái job bền vững và bộ benchmark vận hành trên cấu hình phần cứng thực tế.
