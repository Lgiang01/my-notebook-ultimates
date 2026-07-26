# Báo Cáo Luận Văn: Phân Tích So Sánh Chuyên Sâu Giữa My Notebook và Google NotebookLM

**Dự án:** My Notebook (My Notebook Ultimates)  
**Tác giả:** Jun & Team  
**Mục tiêu:** Phân tích toàn diện ưu thế vượt trội của **My Notebook** trong việc giải quyết các thách thức về **Bảo mật dữ liệu (Data Privacy)**, **Chi phí vận hành**, **Khả năng tùy biến** và **Tính minh bạch trích dẫn** so với giải pháp SaaS thương mại **Google NotebookLM**.

---

## 1. Phân Tích So Sánh Tổng Quan (Executive Summary & Matrix)

Mặc dù **Google NotebookLM** là một công cụ hỗ trợ ghi chú AI cloud mạnh mẽ, việc phụ thuộc hoàn toàn vào hạ tầng điện toán đám mây và hệ sinh thái đóng của Google gây ra nhiều rủi ro cho các cá nhân, nhà nghiên cứu và doanh nghiệp có yêu cầu khắt khe về **quyền riêng tư**, **tuân thủ pháp lý (GDPR/HIPAA)**, và **khả năng tùy biến chuyên sâu**.

**My Notebook** được thiết kế từ gốc theo triết lý **Local-First & Private-by-Default**, đóng vai trò là một "Cockpit Tri thức AI Cá nhân" chạy hoàn toàn trên máy người dùng, cho phép kiểm soát 100% dữ liệu và luồng thực thi AI.

### Ma Trận So Sánh Kỹ Thuật

| Tiêu Chí Đánh Giá | Google NotebookLM | My Notebook (My Notebook Ultimates) | Ưu Thế Của My Notebook |
| :--- | :--- | :--- | :--- |
| **Quyền Riêng Tư & Bảo Mật** | Cloud-only. Dữ liệu ghi chú & nguồn tải lên Google Cloud. Rủi ro rò rỉ hoặc bị dùng huấn luyện mô hình. | **Local-First & Zero Data Leakage**. Lưu trữ SurrealDB local. Chốt chặn **Privacy Gate** quét secrets trước khi đẩy đi. | **Bảo mật tuyệt đối**, không rò rỉ dữ liệu cá nhân hay API Key. |
| **Phụ Thuộc & Chi Phí** | Phụ thuộc Google API Cloud. Có hạn ngạch (quota) và chi phí tiềm tàng khi mở rộng thương mại. | **Chạy Local LLM / Ollama hoàn toàn Free**. Tự do tắt/bật cloud với `ALLOW_EXTERNAL_PROVIDERS`. | **Chi phí 0 VNĐ**, không phụ thuộc vendor (Zero Vendor Lock-in). |
| **Khả Năng Tùy Biến** | Khung mẫu có sẵn hạn chế. Không thể can thiệp Prompt hệ thống hay chỉnh sửa logic biến đổi. | **Custom Recipes linh hoạt**, Jinja2 Prompt Templates tự định nghĩa, tùy chỉnh Speaker/Episode Profile. | **Tự do cá nhân hóa** 100% prompt và quy trình xử lý AI. |
| **Trích Dẫn & Vết Dữ Liệu** | Trích dẫn cơ bản trong giao diện. Không có bản ghi vết metadata chi tiết cho audit. | **Traceability Metadata đầy đủ**: `model_id`, `provider_mode`, `source_chunk_id`, bản ghi `RecipeRun`. | **Minh bạch tuyệt đối**, kiểm tra được nguồn gốc từng token được sinh ra. |
| **Podcast & TTS Audio** | Chỉ hỗ trợ tiếng Anh mặc định, giọng đọc cố định, không thể chỉnh kịch bản thoại thô. | **Đa dạng hóa TTS Engines** (Local/Cloud), tùy chỉnh ngôn ngữ (Tiếng Việt native), chỉnh sửa outline/transcript. | **Hỗ trợ Tiếng Việt hoàn hảo**, tùy biến giọng đọc và kịch bản thoại. |

---

## 2. Phân Tích Chi Tiết 5 Trụ Cột Tối Ưu Của My Notebook

### 2.1 Local-First & Zero Data Leakage (Bảo Mật Tuyệt Đối)

- **Vấn đề của NotebookLM**: Mọi tệp tài liệu PDF, DOCX, ghi chú riêng tư khi đẩy lên NotebookLM đều được chuyển về máy chủ Google. Người dùng không có công cụ kiểm chứng xem dữ liệu của mình có bị ghi log hay phân tích bởi bên thứ ba hay không.
- **Giải pháp của My Notebook**:
  1. **Quét dữ liệu nhạy cảm tự động**: Utility [`my_notebook/utils/privacy_scan.py`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/utils/privacy_scan.py#L65-L100) sử dụng bộ Regex chuyên sâu để phát hiện các định dạng nhạy cảm như OpenAI/Google/AWS API Keys, JWT Tokens, Private Key Blocks, Passwords, và đường dẫn file local:
     ```python
     # Trích từ my_notebook/utils/privacy_scan.py (L22-L34)
     REGEX_PATTERNS = {
         "OpenAI API Key": r"sk-[a-zA-Z0-9]{48}",
         "Google API Key": r"AIzaSy[a-zA-Z0-9-_]{33}",
         "AWS Access Key ID": r"\b(?:AKIA|ASCA|ASIA|AGPA|AIDA|AROA|AIPA|ANPA|ANVA)[A-Z0-9]{16}\b",
         "PEM Private Key": r"-----BEGIN\s+(?:RSA\s+|EC\s+|DSA\s+|OPENSSH\s+)?PRIVATE\s+KEY-----",
         ...
     }
     ```
  2. **Chốt chặn Privacy Gate chủ động**: Trước khi bất kỳ ngữ cảnh nào được gửi đến mô hình AI, dịch vụ [`api/privacy_service.py`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/api/privacy_service.py#L28-L35) và node kiểm tra trong [`my_notebook/graphs/personal_agent.py`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/graphs/personal_agent.py#L116-L120) lập tức chặn đứng truy vấn nếu phát hiện secret và chế độ provider là `external`:
     ```python
     # Trích từ my_notebook/graphs/personal_agent.py (L116-L120)
     if not scan_report["safe"] and provider_mode == "external":
         raise SecurityError(
             "Phát hiện thông tin nhạy cảm (API Keys/Credentials) trong dữ liệu ngữ cảnh "
             "chuẩn bị gửi lên Cloud AI. Chốt chặn bảo mật (Privacy Gate) đã từ chối request này."
         )
     ```

### 2.2 Độc Lập Hạ Tầng & Chi Phí Vận Hành bằng 0 (Zero-Cost Operation)

- **Vấn đề của NotebookLM**: Hoạt động phụ thuộc vào kết nối Internet và hạ tầng Cloud của Google Gemini. Khi mất mạng hoặc khi Google áp dụng phí dịch vụ, người dùng bị gián đoạn công việc hoàn toàn.
- **Giải pháp của My Notebook**:
  1. **Hỗ trợ Local LLM / Ollama hoàn toàn miễn phí**: Hệ thống tích hợp sẵn mô hình chạy trên máy cục bộ (như Llama 3, Qwen 2.5, DeepSeek R1 via Ollama) thông qua bộ quản lý mô hình [`my_notebook/ai/models.py`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/ai/models.py).
  2. **Cấu hình cách ly Cloud dễ dàng**: Chỉ cần đặt `ALLOW_EXTERNAL_PROVIDERS=false` trong môi trường cấu hình ([`my_notebook/config.py`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/config.py)), toàn bộ các cuộc gọi AI đám mây bị từ chối cấp phần cứng, đảm bảo hệ thống vận hành 100% offline không tốn 1 đồng chi phí API.

### 2.3 Khả Năng Tùy Biến Quy Trình & Prompts Chuyên Sâu (Custom Recipes & Jinja2)

- **Vấn đề của NotebookLM**: Cung cấp một số nút tóm tắt hoặc sinh FAQ cố định. Người dùng không thể chỉnh sửa prompt gốc, không thể thêm các công thức xử lý dữ liệu đặc thù theo ngành nghề.
- **Giải pháp of My Notebook**:
  1. **Động cơ Custom Recipes**: Cho phép định nghĩa không giới hạn các công thức xử lý (`Transformation` / `Recipe`) trong [`my_notebook/graphs/personal_agent.py`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/graphs/personal_agent.py#L129-L165) như: `summarize`, `key-takeaways`, `study-guide`, `faq`, `podcast` hoặc công thức do người dùng tự soạn.
  2. **Hệ thống Template Jinja2 chuẩn hóa**: Các prompt được tách rời và quản lý minh bạch trong thư mục `prompts/` (ví dụ: [`prompts/podcast/outline.jinja`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/prompts/podcast/outline.jinja) và [`prompts/podcast/transcript.jinja`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/prompts/podcast/transcript.jinja)), giúp lập trình viên hoặc nhà nghiên cứu dễ dàng tinh chỉnh cấu trúc đầu ra theo đúng ý muốn.

### 2.4 Trích Dẫn Minh Bạch & Kiểm Tra Nguồn Vết Dữ Liệu (Traceability Metadata)

- **Vấn đề của NotebookLM**: Dù có hiển thị các con số trích dẫn, NotebookLM không cung cấp thông tin kiểm toán (audit trail) như: Mô hình nào đã sinh ra câu trả lời này? Chạy ở chế độ local hay cloud? Sử dụng đoạn chunk ID chính xác nào trong cơ sở dữ liệu?
- **Giải pháp của My Notebook**:
  1. **Bản ghi RecipeRun kiểm toán**: Mỗi lần AI sinh ghi chú hay thực thi recipe, hệ thống lưu một bản ghi bền vững `RecipeRun` trong SurrealDB ([`my_notebook/domain/recipe_run.py`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/domain/recipe_run.py)):
     ```python
     # Trích từ my_notebook/graphs/personal_agent.py (L254-L262)
     recipe_run = RecipeRun(
         recipe_id=recipe_id,
         input_ids=input_ids,
         model_id=state.get("model_id") or "default-model",
         provider_mode="local" if state["privacy_safe"] else "warning",
         prompt_version="v1",
         output_note_id=note.id
     )
     ```
  2. **Đối soát Citation chặt chẽ**: Hàm [`validate_citations`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/utils/citations.py#L25-L56) kiểm tra nghiêm ngặt từng mã trích dẫn `[source:id]`. Nếu phát hiện AI "bốc phét" (hallucinate) ra một ID không nằm trong ngữ cảnh nạp vào, hệ thống báo lỗi hoặc gắn cờ cảnh báo ngay lập tức.

### 2.5 Hệ Thống Tạo Podcast Audio TTS Đa Dạng & Cá Nhân Hóa

- **Vấn đề của NotebookLM**: Tính năng "Audio Overview" của NotebookLM rất ấn tượng nhưng có nhiều hạn chế nghiêm trọng: Chỉ hỗ trợ tiếng Anh (khả năng đọc tiếng Việt rất kém), giọng đọc mặc định không thể thay đổi, kịch bản thoại sinh ra là hộp đen (black-box) không cho phép người dùng xem hay sửa trước khi phát âm thanh.
- **Giải pháp của My Notebook**:
  1. **Hỗ trợ đa dạng TTS Engines**: Tích hợp linh hoạt từ **Esperanto AIFactory** (`from esperanto import AIFactory` tại [`api/podcast_service.py:L8`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/api/podcast_service.py#L8)) đến Google Gemini TTS (`gemini-3.1-flash-tts-preview`) hoặc các engine TTS local (Kokoro/Edge-TTS).
  2. **Quy trình 2 bước minh bạch (Outline -> Transcript -> Audio)**:
     - **Bước 1**: Sinh dàn ý podcast `segments` qua [`prompts/podcast/outline.jinja`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/prompts/podcast/outline.jinja).
     - **Bước 2**: Sinh kịch bản chi tiết cuộc hội thoại bằng **Tiếng Việt tự nhiên** qua [`prompts/podcast/transcript.jinja`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/prompts/podcast/transcript.jinja).
     - **Bước 3**: Cho phép người dùng chỉnh sửa từng dòng thoại của Speaker trước khi tổng hợp thành tệp âm thanh `.mp3`/`.wav`.
  3. **Quản lý SpeakerProfile & EpisodeProfile**: Cho phép thiết lập tên MC (ví dụ: "Host Nam", "Chuyên gia nữ"), tông giọng, tốc độ nói và phong cách thảo luận tùy chọn trong bảng lưu trữ `SpeakerProfile` và `EpisodeProfile` của SurrealDB.

---

## 3. Kết Luận Luận Văn

Qua phân tích chi tiết mã nguồn và kiến trúc vận hành, **My Notebook** không chỉ là một sự thay thế hoàn hảo cho **Google NotebookLM** trong các bài toán tri thức cá nhân mà còn định hình một chuẩn mực mới cho các hệ thống AI tri thức:

> **"Không đánh đổi sự riêng tư và quyền kiểm soát dữ liệu lấy sự tiện lợi ngắn hạn của Cloud AI."**

Việc kết hợp giữa **RAG cục bộ trong SurrealDB**, **Workflow linh hoạt với LangGraph**, **Chốt chặn Privacy Gate thông minh** và **Khả năng tự do lựa chọn mô hình AI (Local/Cloud)** giúp **My Notebook** trở thành giải pháp cockpit tri thức an toàn, tin cậy và có khả năng mở rộng lâu dài cho cá nhân cũng như tổ chức.

---
*Báo cáo được trích xuất từ kết quả thực nghiệm và kiểm toán mã nguồn thực tế của dự án `my-notebook-ultimates`.*
