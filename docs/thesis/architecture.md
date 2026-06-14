# Kiến trúc Hệ thống (System Architecture)

Tài liệu này mô tả chi tiết thiết kế kiến trúc hệ thống của **My Notebook**, một không gian làm việc ghi chú cá nhân ưu tiên xử lý cục bộ (local-first) tích hợp trí tuệ nhân tạo (AI). Tài liệu được cấu trúc theo chuẩn báo cáo luận văn tốt nghiệp ngành Công nghệ thông tin / Kỹ thuật phần mềm.

---

## 1. Tổng quan Kiến trúc 3 lớp (3-Tier Architecture)

Hệ thống được thiết kế theo mô hình kiến trúc 3 lớp độc lập, đảm bảo tính phân tách trách nhiệm (Separation of Concerns), khả năng bảo mật dữ liệu tuyệt đối và khả năng vận hành ngoại tuyến (offline-first).

```mermaid
graph TD
    subgraph Client Layer [1. Frontend Cockpit - Next.js]
        A[Browser Dashboard] -->|REST API + Bearer Token| B[FastAPI Gateway]
    end

    subgraph Service Layer [2. Backend Services - FastAPI]
        B --> C[Inbox & Triage Service]
        B --> D[Context Pack Service]
        B --> E[Recipe Run Service]
        B --> F[Export & Privacy Service]
        
        C -->|LangGraph Workflow| G[Source Graph]
        E -->|LangGraph Coordinator| H[Personal Agent Graph]
        G -->|Extraction| I[content-core]
    end

    subgraph Storage & Inference [3. Local Data & Model Layer]
        J[(SurrealDB - Docker)]
        K[Ollama - Local AI]
        
        G -->|Queue Job| L[surreal_commands Worker]
        L -->|Generate Embedding| K
        L -->|Save Vector Chunks| J
        
        H -->|Local-only Inference| K
        C & D & E & F -->|Async Connection Pool with Lock| J
    end
```

### Lớp 1: Lớp Giao diện Người dùng (Frontend Cockpit - Next.js)
* **Công nghệ sử dụng:** Next.js, React, Tailwind CSS, TypeScript.
* **Trạng thái:** *Đã triển khai*.
* **Vai trò:**
  * Cung cấp bảng điều khiển Dashboard ba cột (`Workspace3Cols.tsx`) hiển thị danh sách thư mục, nội dung tài liệu và khu vực chat trực quan.
  * Tích hợp Studio Workspace hỗ trợ viết công thức (Recipes), tạo tóm tắt Podcast và chạy các gói dữ liệu.
  * Giao tiếp trực tiếp với Backend API bằng các yêu cầu HTTP/REST API bất đồng bộ. Mọi yêu cầu được bảo mật thông qua tiêu đề `Authorization: Bearer <Password/Clipper Token>` được cấu hình trong cài đặt hệ thống.

### Lớp 2: Lớp Dịch vụ (Backend API - FastAPI)
* **Công nghệ sử dụng:** FastAPI (Python 3.11+), Uvicorn, LangChain/LangGraph, Pydantic v2.
* **Trạng thái:** *Đã triển khai*.
* **Vai trò:**
  * Đóng vai trò là cổng API Gateway điều phối toàn bộ tài nguyên hệ thống thông qua các bộ định tuyến (routers): `/api/inbox`, `/api/context-packs`, `/api/recipes`, `/api/privacy`, `/api/exports`, `/api/clipper`, `/api/digest`, `/api/podcast`.
  * Thực thi các workflow phức tạp bằng **LangGraph** (ví dụ: `personal_agent_graph` cho việc chạy Recipe và `source_graph` để trích xuất nội dung nguồn).
  * Sử dụng thư viện `content-core` để bóc tách thông tin từ các định dạng tệp (PDF, TXT) hoặc các liên kết (URL, YouTube transcript) và `esperanto` làm cổng giao tiếp trung gian với các mô hình ngôn ngữ lớn (LLM).

### Lớp 3: Lớp Dữ liệu & Mô hình Cục bộ (Database & Local Inference Layer)
* **Công nghệ sử dụng:** SurrealDB v2 (Multi-model & Graph Database), Ollama (Local AI Server), Docker.
* **Trạng thái:** *Đã triển khai*.
* **Vai trò:**
  * **SurrealDB** lưu trữ toàn bộ dữ liệu dưới dạng mô hình hỗn hợp (quan hệ, tài liệu và đồ thị liên kết): các bảng thực thể như `source`, `note`, `notebook`, `context_pack`, `recipe_run` và các cạnh đồ thị (edges) để thiết lập quan hệ như `reference` (Notebook có chứa Source), `refers_to` (ChatSession liên kết với Notebook), `artifact` (Notebook có chứa Note). SurrealDB cũng đóng vai trò là Vector Database thực thi tìm kiếm ngữ nghĩa (Semantic Search).
  * **Ollama** thực thi các mô hình AI cục bộ như Llama 3, Phi 3, Qwen, DeepSeek và Nomic Embeddings trên thiết bị của người dùng, đảm bảo dữ liệu không bao giờ bị rò rỉ lên Internet.

---

## 2. Ranh giới cấu phần (Component Boundaries)

Mã nguồn phía Backend được tổ chức thành các cấu phần có ranh giới rõ ràng trong thư mục `my_notebook/`:

| Cấu phần | Thư mục/Tệp tin | Trách nhiệm chính | Trạng thái |
| :--- | :--- | :--- | :--- |
| **API Routers** | `api/routers/` | Định nghĩa các endpoint RESTful API, tiếp nhận request và chuyển tiếp cho service xử lý. | Đã triển khai |
| **Business Services** | `api/*_service.py` | Chứa logic nghiệp vụ cốt lõi (Inbox, Context Packs, Export, Podcast...). | Đã triển khai |
| **Domain Models** | `my_notebook/domain/` | Định nghĩa các thực thể dữ liệu kế thừa từ `ObjectModel` (Note, Source, Notebook, ContextPack, RecipeRun...). | Đã triển khai |
| **Database Access** | `my_notebook/database/` | Quản lý kết nối SurrealDB (`repository.py`) và chạy các bản di cư schema (`async_migrate.py`). | Đã triển khai |
| **AI Workflows** | `my_notebook/graphs/` | Xây dựng các đồ thị LangGraph điều phối các tác vụ AI liên kết (`personal_agent.py`, `ask.py`, `source.py`). | Đã triển khai |
| **Local AI Providers** | `my_notebook/ai/` | Quản lý vòng đời mô hình, khám phá mô hình cục bộ (`model_discovery.py`) và cấp phát mô hình (`provision.py`). | Đã triển khai |
| **Security Utilities** | `my_notebook/utils/` | Thực hiện quét mã độc/thông tin nhạy cảm (`privacy_scan.py`), mã hóa thông tin xác thực (`encryption.py`). | Đã triển khai |

---

## 3. Ranh giới Bảo mật Local AI (Ollama Security & Trust Boundaries)

Nhằm đảm bảo tôn chỉ bảo mật tuyệt đối cho dữ liệu cá nhân của người dùng, hệ thống áp dụng các ranh giới bảo mật nghiêm ngặt sau:

```
[Dữ liệu nhạy cảm của người dùng]
               │
               ▼ (Chỉ cho phép chạy Local-Only)
   ┌───────────────────────┐
   │ ModelManager Gate     │ ── Chặn Cloud Providers (OpenAI, Anthropic, Google, v.v.)
   └───────────────────────┘
               │
               ▼ (Chấp thuận: Ollama / Local compatible)
   ┌───────────────────────┐
   │ Local Inference Area  │ <── Chạy an toàn hoàn toàn Offline
   └───────────────────────┘
```

1. **Ranh giới cô lập nhà cung cấp đám mây (Cloud Provider Gating):**
   Trong lớp quản lý mô hình `ModelManager` (tại `my_notebook/ai/models.py`), hệ thống cài đặt bộ lọc bảo mật bắt buộc:
   ```python
   provider_lower = model.provider.lower().replace("-", "_")
   if provider_lower not in ("ollama", "openai_compatible"):
       raise ConfigurationError("Cloud AI providers are disabled by local privacy policy.")
   ```
   Nếu hệ thống cố gắng khởi tạo một mô hình từ các nhà cung cấp đám mây (OpenAI, Anthropic, Google GenAI, Groq, Mistral, v.v.), `ModelManager` sẽ ngay lập tức ném ra lỗi cấu hình `ConfigurationError` và chặn đứng luồng xử lý dữ liệu.

2. **Ranh giới Gói ngữ cảnh (Context Pack Trust Boundary):**
   Trong quy trình phối hợp công thức tại `personal_agent.py`, hệ thống kiểm tra ranh giới tin cậy của Gói ngữ cảnh (`ContextPack.provider_allowed_modes`). Nếu chế độ của mô hình được gọi không trùng khớp với danh sách được cấu hình trong Gói ngữ cảnh (ví dụ: Gói ngữ cảnh chỉ cho phép `"local"`, nhưng mô hình được chọn có cấu hình `"external"`), yêu cầu AI sẽ ngay lập tức bị từ chối bằng lỗi `SecurityError`.

3. **Cổng kiểm duyệt dữ liệu nhạy cảm (Privacy Gate):**
   Trước khi chuyển dữ liệu đến bất kỳ tác vụ AI bên ngoài nào (nếu người dùng chủ động cấu hình qua `openai_compatible`), `privacy_scan.py` sẽ quét nội dung ngữ cảnh nhằm phát hiện các mẫu Credentials, API Keys (OpenAI, AWS, JWT...). Nếu phát hiện dữ liệu nhạy cảm, yêu cầu sẽ bị chặn ngay lập tức hoặc thực hiện che mờ (redaction) để loại bỏ thông tin nhạy cảm.

---

## 4. Cơ chế Connection Pooling trong `repository.py`

Nhằm tối ưu hóa hiệu năng và tránh việc khởi tạo kết nối WebSocket đến SurrealDB liên tục trong môi trường bất đồng bộ (FastAPI chạy đa luồng), hệ thống triển khai cơ chế **Connection Pooling** tự phục hồi và an toàn luồng (Thread-safe) trong `my_notebook/database/repository.py`.

### Chi tiết thiết kế cơ chế:
1. **Tái sử dụng Client AsyncSurreal duy nhất:**
   Hệ thống lưu giữ một biến toàn cục `_db_client` và một mã băm cấu hình `_db_settings_hash` để theo dõi cài đặt kết nối hiện tại. Khi có yêu cầu truy vấn thông qua hàm `db_connection()`, hệ thống sẽ trả về client cũ thay vì tạo mới.

2. **Khóa đồng bộ tránh tranh chấp (asyncio.Lock):**
   Khi FastAPI nhận nhiều yêu cầu API cùng lúc khi hệ thống vừa khởi chạy, việc kết nối cơ sở dữ liệu có thể bị xung đột (race conditions). Hệ thống giải quyết bằng cách áp dụng một khóa bất đồng bộ `_db_lock = asyncio.Lock()`. Quá trình kiểm tra, ngắt kết nối cũ và đăng nhập kết nối mới chỉ được thực hiện bởi duy nhất một tiến trình nắm giữ khóa tại một thời điểm.

3. **Kiểm tra trạng thái WebSocket (WebSocket & Socket Check):**
   Hệ thống kiểm tra thuộc tính socket của SurrealDB client:
   ```python
   socket = getattr(_db_client, "socket", None)
   if socket is not None and getattr(socket, "closed", True):
       need_connect = True
   ```
   Nếu socket bị đóng, hệ thống sẽ chuyển trạng thái `need_connect = True` để kích hoạt kết nối lại tự động.

4. **Kiểm tra truy vấn nhanh (Keep-Alive Probe):**
   Nếu socket vẫn tồn tại, hệ thống thực hiện một truy vấn kiểm tra siêu nhẹ `await _db_client.query("RETURN true;")`. Nếu truy vấn này thất bại (do SurrealDB khởi động lại hoặc mạng lỗi), client sẽ chủ động giải phóng kết nối cũ và tạo một phiên kết nối mới.

5. **Thu hồi tài nguyên khi xảy ra lỗi:**
   Khi có lỗi xảy ra trong quá trình yield kết nối cho repo xử lý, hệ thống sẽ kiểm tra trạng thái socket trong khối `except` và thu hồi (reset `_db_client = None`) dưới sự bảo vệ của `_db_lock` để đảm bảo các truy vấn tiếp theo sẽ bắt buộc phải tạo lại kết nối sạch.

---

## 5. Kết luận trạng thái kiến trúc

* **Đã triển khai ổn định:** Kiến trúc 3 lớp Next.js - FastAPI - SurrealDB, cơ chế Connection Pooling với `asyncio.Lock` và bộ lọc kiểm soát mô hình cục bộ `ModelManager`.
* **Trực quan hóa:** Các ranh giới dữ liệu được phân chia cụ thể và bảo vệ bằng chữ ký số hoặc mã hóa khóa đối xứng cục bộ (Personal Data Lock Engine).
