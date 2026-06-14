# Tổng Quan Dự Án My Notebook (Project Overview)

## 1. Đề tài và Bài toán cần giải quyết

### 1.1. Bối cảnh đề tài
Trong kỷ nguyên trí tuệ nhân tạo (AI), việc khai thác các mô hình ngôn ngữ lớn (LLM) để xây dựng hệ thống quản lý tri thức cá nhân ngày càng trở nên phổ biến. Tuy nhiên, các giải pháp AI Personal Knowledge Assistant hiện đại (ví dụ: NotebookLM, ChatGPT Plus, Claude Projects) hầu hết đều dựa trên kiến trúc điện toán đám mây (Cloud-first). Điều này đặt ra những thách thức nghiêm trọng về mặt an toàn thông tin và quyền riêng tư đối với các tài liệu nội bộ, thông tin cá nhân và dữ liệu nhạy cảm của doanh nghiệp.

**My Notebook** được định vị là một **AI Personal Knowledge Cockpit** (Buồng lái tri thức cá nhân tích hợp AI) hoạt động với triết lý ưu tiên cục bộ (Local-first by design). Dự án kế thừa giao diện và trải nghiệm làm việc trực quan tương tự như NotebookLM nhưng tối ưu hóa hoàn toàn cho việc bảo mật dữ liệu riêng tư ở mức tối đa bằng cách xử lý tất cả các luồng dữ liệu ngay trên hạ tầng cục bộ của người dùng.

### 1.2. Bài toán cần giải quyết
Dự án tập trung giải quyết các bài toán kỹ thuật và bảo mật then chốt sau:
- **Rò rỉ dữ liệu nhạy cảm lên Cloud AI:** Ngăn chặn việc vô tình gửi thông tin định danh, khóa bí mật (API keys), mật khẩu, hoặc thông tin cá nhân (PII) ra Internet trong quá trình truy vấn AI.
- **Tính độc lập và hoạt động ngoại tuyến (Offline Availability):** Đảm bảo hệ thống quản lý tri thức vẫn hoạt động ổn định và có khả năng trả lời các câu hỏi dựa trên tài liệu ngay cả khi ngắt kết nối Internet hoàn toàn.
- **Kiểm soát quyền sở hữu dữ liệu (Data Ownership):** Người dùng có toàn quyền kiểm soát cơ sở dữ liệu vật lý và các tệp đính kèm mà không chịu sự can thiệp từ các nhà cung cấp dịch vụ đám mây bên thứ ba.
- **Xác thực và phân quyền truy cập cục bộ:** Thiết lập các chốt chặn an toàn cho các kết nối từ bên ngoài (ví dụ như tiện ích thu thập dữ liệu web - Web Clipper) vào cơ sở dữ liệu cá nhân mà không tạo ra các lỗ hổng bảo mật mạng.

---

## 2. Triết lý Local-First by Default

Hệ thống My Notebook được thiết kế xoay quanh triết lý **Local-first by Default** (Mặc định ưu tiên cục bộ) với ba nguyên tắc cốt lõi:

```mermaid
graph TD
    A[Triết lý Local-First] --> B[Lưu trữ Cục bộ - Local Storage]
    A --> C[Xử lý AI Cục bộ - Local LLM Engine]
    A --> D[Chốt chặn Biên giới - Boundary Protection]
    
    B --> B1[SurrealDB cục bộ]
    B --> B2[Tệp tin vật lý lưu trữ tại data/]
    
    C --> C1[Ollama LLM Engine]
    C --> C2[Local Embedding Models]
    
    D --> D1[Khóa cứng allow_external_providers = False]
    D --> D2[Ràng buộc API_HOST = 127.0.0.1]
```

1. **Lưu trữ cục bộ tuyệt đối (Local Storage):** Toàn bộ dữ liệu ghi chú (Notes), tài liệu nguồn (Sources), thông tin cấu hình và dấu vết thực thi của AI (AI Trace) đều được lưu trữ trong cơ sở dữ liệu **SurrealDB** chạy cục bộ dưới dạng container Docker hoặc tiến trình nội bộ. Thư mục dữ liệu lưu trữ vật lý nằm hoàn toàn trong tầm kiểm soát của người dùng (`./data/`).
2. **Xử lý AI cục bộ (Local Processing):** Mặc định sử dụng **Ollama** (`http://localhost:11434`) để vận hành các mô hình ngôn ngữ lớn cục bộ (như Llama 3, Qwen, Phi-3) và các mô hình trích xuất vector đặc trưng (Embedding). Dữ liệu văn bản từ tài liệu nguồn không bao giờ được gửi lên các dịch vụ đám mây trừ khi người dùng chủ động cấu hình vượt qua các rào cản bảo mật nghiêm ngặt.
3. **Chốt chặn biên giới dữ liệu (Boundary Protection):** Hệ thống tích hợp sẵn bộ kiểm soát kết nối ngoại biên, tự động khóa các nhà cung cấp bên thứ ba và quét lọc thông tin nhạy cảm trước khi nạp vào bộ nhớ ngữ cảnh (Context Pack) cung cấp cho AI.

---

## 3. Phạm vi Dự án (Project Scope)

Mã nguồn của hệ thống My Notebook được tổ chức thành các phân vùng chức năng rõ ràng, phản ánh đầy đủ kiến trúc của một hệ thống Cockpit tri thức chuyên nghiệp:

### 3.1. Phân vùng Backend (`api/` & `my_notebook/`)
Chạy trên nền tảng **FastAPI (Python)**, chịu trách nhiệm xử lý logic nghiệp vụ, quản lý dữ liệu và tích hợp bảo mật:
- **`api/main.py`:** Khởi tạo ứng dụng FastAPI, cấu hình CORS Middleware kiểm soát nguồn gốc chéo, tích hợp các Middleware xác thực mật khẩu bảo vệ toàn diện các endpoint.
- **`api/auth.py`:** Định nghĩa lớp `PasswordAuthMiddleware` thực hiện xác thực người dùng thông qua mã hóa và so sánh an toàn (`compare_digest`), bảo vệ các cổng kết nối dữ liệu.
- **`api/export_service.py` & `api/privacy_service.py`:** Triển khai dịch vụ xuất dữ liệu an toàn và bộ lọc kiểm duyệt quyền riêng tư.
- **`my_notebook/config.py`:** Quản lý toàn bộ cấu hình hệ thống từ biến môi trường, khóa cứng các tính năng kết nối ngoài.
- **`my_notebook/domain/`:** Định nghĩa các thực thể nghiệp vụ cốt lõi như `Notebook`, `Note`, `Source`, `ContextPack`, `Credential`, `PrivacyReport`.
- **`my_notebook/database/`:** Tương tác với SurrealDB, thực hiện di cư dữ liệu (migrations) thông qua SurrealQL.
- **`my_notebook/graphs/`:** Xây dựng các tác vụ Agentic AI dựa trên **LangGraph** (bao gồm luồng trả lời `ask.py`, trò chuyện tổng quát `chat.py`, và tương tác với tài liệu nguồn `source_chat.py`).
- **`my_notebook/ai/`:** Quản lý việc định danh và cung cấp mô hình AI (Ollama).
- **`my_notebook/utils/`:** Các công cụ tiện ích quan trọng hỗ trợ bảo mật như mã hóa thực thể (`encryption.py`), quét chuỗi nhạy cảm (`privacy_scan.py`), xử lý thẻ token văn bản (`token_utils.py`).

### 3.2. Phân vùng Frontend (`frontend/`)
Xây dựng trên nền tảng **Next.js (React/TypeScript)**, cung cấp giao diện "Buồng lái" trực quan:
- Quản lý và trực quan hóa tài liệu nguồn (PDF, TXT, Web Clipper URL).
- Giao diện chat tương tác với trợ lý AI dựa trên ngữ cảnh đã chọn (Context Packs).
- Công cụ cấu hình và tự động hóa quy trình xử lý nội dung (Recipes).
- Bảng điều khiển bảo mật hiển thị báo cáo quét quyền riêng tư (Privacy Scan Report) và giao diện trích xuất dữ liệu an toàn (Safe Export).

### 3.3. Phân vùng Prompts (`prompts/`)
Nơi lưu trữ các mẫu chỉ thị (Prompt Templates) viết bằng cú pháp Jinja2, giúp chuẩn hóa các hành vi của AI Agent đối với dữ liệu cục bộ mà không cần can thiệp trực tiếp vào mã nguồn logic.

---

## 4. Trạng thái Triển khai Thực tế (Implementation Status)

Dưới đây là bảng tổng hợp trạng thái các thành phần chức năng phục vụ báo cáo luận văn tốt nghiệp của hệ thống:

| STT | Thành phần / Tính năng | Trạng thái thực tế | Ghi chú kỹ thuật |
|:---:|:---|:---:|:---|
| 1 | **Lưu trữ Cơ sở dữ liệu** | **Đã triển khai** | Sử dụng SurrealDB và các file di cư SurrealQL (`my_notebook/database/`). |
| 2 | **Tác nhân AI Agent cục bộ** | **Đã triển khai** | Vận hành thông qua LangGraph (`my_notebook/graphs/`) kết hợp với Ollama. |
| 3 | **Khóa cứng Nhà cung cấp ngoài** | **Đã triển khai** | Thuộc tính `allow_external_providers = False` được thiết lập tĩnh trong `config.py`. |
| 4 | **Bộ quét và Che mờ Secrets** | **Đã triển khai** | Quét 12 loại chữ ký nhạy cảm và gán biến trong `my_notebook/utils/privacy_scan.py`. |
| 5 | **Bảo mật CORS Middleware** | **Đã triển khai** | Tự động tắt `allow_credentials` khi sử dụng nguồn gốc đại diện `*` trong `api/main.py`. |
| 6 | **Xác thực Clipper Token** | **Đã triển khai** | Hỗ trợ Token 32-byte ngẫu nhiên và so sánh an toàn `compare_digest` trong `api/auth.py`. |
| 7 | **Xuất Dữ liệu An toàn (Safe Export)** | **Đã triển khai** | Scrub Metadata bắt buộc và khóa cứng trên giao diện React (`ExportScanner.tsx`). |
| 8 | **Mã hóa khóa API trong DB** | **Đã triển khai** | Mã hóa đối xứng Fernet (AES-128-CBC + HMAC-SHA256) trong `encryption.py`. |
| 9 | **Xử lý hội thoại nâng cao (Recipes)** | **Thử nghiệm** | Các quy trình tự động hóa phân tích văn bản chuyên sâu đang được tối ưu hóa. |
| 10 | **Tạo và chuyển đổi dạng Podcast** | **Thử nghiệm** | Tạo sinh hội thoại âm thanh từ tài liệu nguồn thông qua mô hình chuyển văn bản thành giọng nói. |
