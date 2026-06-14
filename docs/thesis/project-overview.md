# Tổng quan dự án My Notebook

## 1. Bối cảnh và bài toán

**My Notebook** là hệ thống quản lý tri thức cá nhân theo hướng **local-first**: dữ liệu, chỉ mục tìm kiếm và mô hình AI mặc định chạy trên máy của người dùng. Mục tiêu của dự án là tạo một trải nghiệm tương tự NotebookLM cho tài liệu cá nhân nhưng giảm tối đa rủi ro đưa dữ liệu riêng tư lên dịch vụ đám mây.

Bài toán chính của hệ thống gồm bốn nhóm:

1. **Thu nhận tri thức cá nhân:** nạp tài liệu từ file, văn bản, URL hoặc Web Clipper vào một không gian làm việc có cấu trúc.
2. **Tìm kiếm và hỏi đáp theo chứng cứ:** cho phép người dùng hỏi trên các tài liệu đã nạp, ưu tiên câu trả lời có nguồn dẫn.
3. **Tự động hóa xử lý nội dung:** chạy các công thức AI như tóm tắt, trích xuất insight, tạo digest hoặc biến đổi nội dung.
4. **Bảo vệ quyền riêng tư:** giữ dữ liệu trong máy cục bộ, quét thông tin nhạy cảm và chặn đường thoát dữ liệu không mong muốn.

Triết lý thiết kế không phải là thay thế hoàn toàn các hệ thống cloud AI mạnh hơn, mà là cung cấp một lựa chọn thực dụng cho dữ liệu cá nhân, tài liệu nội bộ, ghi chú học tập và các kho tri thức mà người dùng không muốn gửi ra ngoài.

## 2. Phạm vi hệ thống

Mã nguồn được chia thành các vùng chức năng chính:

| Vùng mã nguồn | Vai trò |
| --- | --- |
| `frontend/` | Giao diện Next.js/React cho dashboard, notebook workspace, studio, settings và các thao tác người dùng. |
| `api/` | FastAPI gateway, router nghiệp vụ, dịch vụ inbox, notebook, context pack, recipe, privacy, export, digest và podcast. |
| `my_notebook/domain/` | Các thực thể nghiệp vụ như `Notebook`, `Source`, `Note`, `ContextPack`, `RecipeRun`, `Credential`. |
| `my_notebook/database/` | Kết nối SurrealDB, migration SurrealQL, function tìm kiếm vector/toàn văn bản và quản lý schema. |
| `my_notebook/graphs/` | Các đồ thị LangGraph cho ingestion, hỏi đáp, chat nguồn, transformation và personal agent workflow. |
| `my_notebook/ai/` | Phát hiện, quản lý và cấp phát mô hình local qua Ollama hoặc endpoint OpenAI-compatible nội bộ. |
| `my_notebook/utils/` | Tiện ích bảo mật, mã hóa, đếm token, xây context, xử lý privacy scan và lỗi. |
| `prompts/` | Prompt template tách khỏi code để điều chỉnh hành vi AI theo từng workflow. |
| `docs/thesis/` | Bộ tài liệu phục vụ luận văn, mô tả thiết kế, trạng thái triển khai và kế hoạch đánh giá. |

## 3. Nguyên tắc local-first

Hệ thống vận hành theo ba nguyên tắc:

```mermaid
flowchart TD
    A[Local-first by default] --> B[Lưu trữ cục bộ]
    A --> C[Suy luận AI cục bộ]
    A --> D[Kiểm soát biên dữ liệu]
    B --> B1[SurrealDB]
    B --> B2[Thư mục data/]
    C --> C1[Ollama]
    C --> C2[Embedding model local]
    D --> D1[allow_external_providers = False]
    D --> D2[Privacy scan]
    D --> D3[Safe export]
```

1. **Dữ liệu nằm trong máy người dùng:** tài liệu nguồn, ghi chú, vector embedding, trace recipe và credential được lưu trong SurrealDB hoặc thư mục dữ liệu cục bộ.
2. **Mô hình mặc định là local:** Ollama là đường chạy chính cho LLM và embedding. Provider bên ngoài bị chặn ở tầng cấu hình nếu không được chủ động mở rộng.
3. **Dữ liệu nhạy cảm được kiểm soát ở biên:** hệ thống có middleware xác thực, privacy scanner, mã hóa credential và quy trình export có bước làm sạch dữ liệu.

## 4. Trạng thái triển khai hiện tại

Bảng dưới đây phân biệt giữa phần đã có trong code, phần mới ở mức thử nghiệm và phần cần bổ sung trước khi vận hành rộng.

| Nhóm chức năng | Trạng thái | Ghi chú |
| --- | --- | --- |
| FastAPI backend, CORS, middleware xác thực | Đã triển khai | Các router chính nằm trong `api/`; xác thực bearer/password và clipper token được kiểm soát ở middleware. |
| SurrealDB schema và migration | Đã triển khai | Có migration cho notebook, source, note, embedding, search function, credential, digest và podcast metadata. |
| Frontend dashboard và notebook workspace | Đã triển khai | Giao diện ba cột hỗ trợ xem nguồn/ghi chú, chat, tạo context pack, chạy recipe và export. |
| Privacy scan và safe export | Đã triển khai | Có regex scanner, redaction và chặn xuất dữ liệu nhạy cảm theo cấu hình. |
| Mã hóa credential | Đã triển khai | Dùng Fernet qua `MY_NOTEBOOK_ENCRYPTION_KEY`; hệ thống chặn khóa mặc định yếu. |
| Ingestion văn bản và URL | Đã triển khai một phần | Luồng `source_graph` và `content-core` đã xử lý nội dung văn bản; chất lượng phụ thuộc parser và cấu hình nguồn đầu vào. |
| Embedding và vector search | Đã triển khai một phần | Schema `source_embedding` và function `fn::vector_search` đã có; pipeline embedding cần được kiểm tra với model local và worker thực tế trước khi công bố. |
| RAG/citation | Đã triển khai một phần | API ask/chat đã dùng context được chọn hoặc vector search; citation hiện dựa trên prompt và regex extraction, chưa có hậu kiểm bắt buộc cho mọi ID. |
| Recipe/Personal Agent | Đã triển khai một phần | Có LangGraph workflow, context pack, trace metadata và note đầu ra; cần bổ sung hàng đợi tài nguyên và đánh giá ổn định với nhiều recipe đồng thời. |
| Daily Digest | Đã triển khai một phần | Có service tạo digest local-first và ghi log; cần benchmark thực tế về chất lượng và thời gian chạy. |
| Podcast/Audio overview | Thử nghiệm | Có bảng dữ liệu và workflow tạo nội dung podcast; file âm thanh hiện vẫn cần được kiểm tra/tích hợp TTS hoàn chỉnh trước khi mô tả như tính năng production. |
| Đánh giá thực nghiệm | Chưa hoàn tất | Cần bộ golden dataset 30-50 câu hỏi và đo các chỉ số retrieval, citation, hallucination, ingestion, latency, tokens/second. |

## 5. Phân tích nút thắt tài nguyên cục bộ

Điểm khác biệt lớn nhất giữa hệ thống local-first và hệ thống cloud-first là toàn bộ chi phí tính toán dồn vào máy người dùng. Vì vậy, vận hành sản phẩm không chỉ là chạy được API và giao diện, mà còn phải kiểm soát **RAM, VRAM, CPU, IO ổ đĩa và số tiến trình suy luận AI**.

### 5.1. Tranh chấp RAM/VRAM giữa SurrealDB và Ollama

SurrealDB cần RAM cho kết nối, cache, dữ liệu tài liệu, index BM25 và mảng embedding. Ollama cần RAM/VRAM để nạp trọng số mô hình, giữ KV cache và xử lý context window. Khi người dùng vừa ingest tài liệu lớn vừa chạy recipe hoặc hỏi đáp, hai nhóm tiến trình này có thể cạnh tranh tài nguyên.

Rủi ro thực tế:

- **OOM RAM:** máy thiếu bộ nhớ khi SurrealDB giữ nhiều dữ liệu/index và Ollama nạp model lớn.
- **OOM VRAM:** model chạy GPU vượt dung lượng VRAM, đặc biệt khi context dài hoặc nhiều request cùng lúc.
- **Độ trễ tăng mạnh:** CPU bị chia sẻ giữa extraction, embedding và generation.
- **Swap/IO nghẽn:** hệ điều hành chuyển sang swap, khiến toàn bộ UI có cảm giác treo.

Vì vậy, tài liệu vận hành cần ghi rõ cấu hình tối thiểu và cấu hình khuyến nghị theo model:

| Cấu hình | Mục tiêu |
| --- | --- |
| 16 GB RAM, không GPU rời | Chạy thử, tài liệu nhỏ, model nhỏ, không chạy nhiều tác vụ song song. |
| 32 GB RAM, GPU 8-12 GB VRAM | Vận hành cá nhân ổn định hơn với model 7B/8B và embedding local. |
| 64 GB RAM, GPU 16 GB+ VRAM | Phù hợp ingest nhiều tài liệu, context dài và chạy recipe định kỳ. |

### 5.2. Nhu cầu hàng đợi suy luận tuần tự

Code hiện tại có các workflow bất đồng bộ và frontend có thể gửi nhiều thao tác gần nhau: ask, chat, recipe, digest, podcast hoặc embedding job. Tuy nhiên, với local LLM, “đồng thời” không phải lúc nào cũng tốt. Hai request LLM song song có thể làm giảm tokens/second hoặc gây hết VRAM.

Trước khi công bố cho người dùng non-tech, nên bổ sung một tầng điều phối tài nguyên:

1. **Global inference queue:** mọi tác vụ gọi LLM đi qua một hàng đợi chung.
2. **Semaphore theo loại model:** ví dụ chỉ cho phép 1 request generation và 1 request embedding chạy cùng lúc trên máy yếu.
3. **Ưu tiên tác vụ tương tác:** câu hỏi chat của người dùng được ưu tiên hơn recipe nền hoặc batch embedding.
4. **Timeout và cancel:** tác vụ lâu quá ngưỡng phải có trạng thái thất bại rõ ràng, không để frontend polling vô hạn.
5. **Cảnh báo tài nguyên:** UI hiển thị “đang có tác vụ AI chạy” thay vì cho người dùng bấm liên tục.

### 5.3. Khóa tài nguyên và trạng thái chạy

Hệ thống đã có `asyncio.Lock` để bảo vệ kết nối SurrealDB trong backend. Đây là khóa kết nối cơ sở dữ liệu, không phải khóa suy luận mô hình. Vì vậy vẫn cần một cơ chế riêng cho các tác vụ AI:

- khóa hoặc semaphore cho Ollama generation;
- hàng đợi embedding khi ingest nhiều nguồn;
- trạng thái job bền vững trong DB để khôi phục sau khi backend restart;
- giới hạn kích thước context trước khi gọi mô hình.

Các điểm này nên được xem là hạng mục hardening trước khi phát hành bản dùng rộng rãi.

## 6. Kết luận phạm vi luận văn

My Notebook đã có nền tảng local-first rõ ràng: backend, frontend, lưu trữ, workflow AI, privacy gate và workspace chứng cứ. Phần cần nhấn mạnh trong luận văn là hệ thống đã chứng minh được kiến trúc khả thi cho AI knowledge cockpit chạy cục bộ, đồng thời vẫn cần hoàn thiện ba lớp trước khi công bố như sản phẩm đại trà:

1. **Đánh giá định lượng:** đo chất lượng RAG, citation, hallucination và hiệu năng local.
2. **Điều phối tài nguyên:** hàng đợi AI, giới hạn concurrency và cảnh báo OOM.
3. **Đóng gói vận hành:** installer hoặc Docker Compose/desktop launcher để người dùng non-tech không phải chạy nhiều lệnh thủ công.
