# Luồng Công việc Mô hình AI (Model Workflow)

Tài liệu này mô tả chi tiết cơ chế điều phối mô hình ngôn ngữ lớn (LLM), hoạt động của các đồ thị tác vụ LangGraph, việc quản lý prompt động và quy trình lưu vết siêu dữ liệu (tracing/citation) trong **My Notebook**. Tài liệu được chuẩn hóa phục vụ báo cáo luận văn tốt nghiệp.

---

## 1. Điều phối Đồ thị LangGraph (LangGraph Coordination Workflows)

Hệ thống sử dụng **LangGraph** để xây dựng các đồ thị trạng thái tuần tự hoặc song song (State Graphs), cho phép quản lý các luồng hội thoại và xử lý AI phức tạp, bất đồng bộ và có khả năng phục hồi lỗi.

```mermaid
graph TD
    subgraph Ask Graph Flow [1. Luồng Hỏi đáp Ask Graph]
        A[START] --> B[agent: Tạo chiến lược 1-5 sub-searches]
        B -->|Parallel Send| C[provide_answer: Tìm kiếm Vector & Trích xuất câu trả lời phụ]
        C --> D[write_final_answer: Tổng hợp các câu trả lời phụ]
        D --> E[END]
    end

    subgraph Recipe Coordinator [2. Luồng Công thức Personal Agent Graph]
        F[START] --> G[load_configuration: Nạp Context Pack]
        G --> H[build_context_and_verify: Ghép ngữ cảnh & Quét bảo mật]
        H --> I[run_recipe: Chạy transform_graph cho công thức]
        I --> J[save_output_and_trace: Lưu Ghi chú & Tạo lịch sử RecipeRun]
        J --> K[END]
    end
```

### 1.1 Đồ thị Phối hợp Công thức (Personal Agent Graph)
* **Tệp mã nguồn:** `my_notebook/graphs/personal_agent.py`
* **Vai trò:** Điều phối việc chạy các công thức biến đổi (Recipes) dựa trên dữ liệu đầu vào thu thập từ Gói ngữ cảnh (Context Pack).
* **Quy trình hoạt động:**
  1. `load_configuration`: Truy vấn thông tin cấu hình của gói dữ liệu `ContextPack` chỉ định.
  2. `build_context_and_verify`: Ghép các nguồn tài liệu và ghi chú đã chọn thành một văn bản ngữ cảnh duy nhất thông qua hàm `build_mixed_context`. Đồng thời, thực hiện quét dữ liệu nhạy cảm bằng `privacy_scan.py` và kiểm tra ranh giới tin cậy của mô hình được gọi. Nếu mô hình được cấu hình vượt quá ranh giới cho phép của gói dữ liệu, hệ thống sẽ dừng ngay lập tức.
  3. `run_recipe`: Gọi đồ thị con `transform_graph` để xử lý chuỗi văn bản với prompt công thức đã chọn.
  4. `save_output_and_trace`: Lưu đầu ra của công thức thành một ghi chú (`Note`) mới và lưu vết thực thi dưới dạng bản ghi lịch sử `RecipeRun`.

### 1.2 Đồ thị Biến đổi Văn bản (Transform Graph)
* **Tệp mã nguồn:** `my_notebook/graphs/transformation.py`
* **Vai trò:** Thực hiện xử lý một yêu cầu biến đổi văn bản đơn lẻ (tóm tắt, phân loại, dịch thuật...).
* **Quy trình hoạt động:**
  * Node `run_transformation` tiếp nhận đầu vào, nạp prompt mẫu của công thức từ thực thể `Transformation` thông qua thư viện `ai-prompter`.
  * Thực hiện render prompt mẫu với dữ liệu đầu vào. Gửi yêu cầu đến mô hình ngôn ngữ lớn cục bộ thông qua hàm `provision_langchain_model`.
  * Trích xuất nội dung văn bản đầu ra và làm sạch bằng hàm `clean_thinking_content` (loại bỏ các thẻ `<think>` sinh ra bởi các mô hình suy luận sâu như DeepSeek R1).
  * Ghi nhận insight mới vào tài liệu nguồn thông qua hàm `source.add_insight()`.

### 1.3 Đồ thị Hỏi đáp và Tổng hợp (Ask/Search Synthesis Graph)
* **Tệp mã nguồn:** `my_notebook/graphs/ask.py`
* **Vai trò:** Tiếp nhận câu hỏi phức tạp của người dùng, phân rã thành các câu hỏi phụ, thực hiện tìm kiếm song song và tổng hợp câu trả lời cuối cùng.
* **Quy trình hoạt động:**
  1. Node `agent`: Phân tích câu hỏi của người dùng và sinh ra một chiến lược (`Strategy`) gồm tối đa 5 truy vấn tìm kiếm phụ (`searches`) dưới dạng dữ liệu cấu trúc Pydantic.
  2. Node `provide_answer`: Thực hiện song song (sử dụng API `Send` của LangGraph) cho từng truy vấn phụ. Node này gọi hàm `vector_search()` để tìm kiếm 10 đoạn văn bản tương quan nhất trong SurrealDB, gửi ngữ cảnh đó cho LLM cục bộ để trả lời riêng cho từng câu hỏi phụ.
  3. Node `write_final_answer`: Tiếp nhận toàn bộ các câu trả lời phụ đã thu thập được từ bước trước và tổng hợp chúng thành một câu trả lời hoàn chỉnh, mạch lạc và có độ chính xác cao.

### 1.4 Luồng Tổng hợp Bản tin Hàng ngày (Daily Digest Workflow)
* **Tệp mã nguồn:** `api/digest_service.py`
* **Vai trò:** Định kỳ hoặc theo yêu cầu thu thập dữ liệu nguồn và ghi chú mới trong 24 giờ, kiểm tra bảo mật, nạp prompt và thực thi LLM để tạo ra ghi chú tóm tắt tri thức.
* **Quy trình hoạt động:**
  1. **Tải dữ liệu:** Đọc toàn bộ các nguồn tài liệu và ghi chú được thêm/sửa đổi trong 24 giờ gần nhất.
  2. **Kiểm tra Privacy Gate:** Gọi `check_privacy_gate()` với danh sách IDs của nguồn dữ liệu và toàn bộ văn bản ngữ cảnh. Nếu phát hiện vi phạm bảo mật, quá trình sẽ dừng ngay lập tức và báo lỗi `SecurityError`.
  3. **Làm sạch dữ liệu (Redact):** Gọi hàm `redact_text_for_privacy()` che giấu API keys/credentials trong ngữ cảnh đầu vào.
  4. **Nạp prompt & Sinh nội dung:** Đọc prompt hệ thống từ `prompts/digest/system.txt` và human template từ `prompts/digest/human.txt`, render ngữ cảnh sạch và gọi mô hình `chat` LLM cục bộ qua `ainvoke`.
  5. **Lưu trữ và Ghi log:** Tạo ghi chú mới với loại `insight`, `origin = 'daily_digest'`, chế độ bảo mật `local`, đồng thời ghi log thông tin trạng thái, số token, note ID hoặc lỗi đã được che mờ vào bảng `digest_log`.

---

## 2. Quản lý và Cấp phát Mô hình Cục bộ (Local Model Execution)

Hệ thống đặt ra giới hạn nghiêm ngặt nhằm ưu tiên chạy offline hoàn toàn để bảo vệ quyền riêng tư người dùng.

### 2.1 Quản lý Mô hình (`ModelManager`)
* **Tệp mã nguồn:** `my_notebook/ai/models.py`
* **Cơ chế hoạt động:**
  * **Cấm Cloud Model ở mức mã nguồn:** Nhằm ngăn chặn dữ liệu cá nhân bị gửi lên cloud không kiểm soát, phương thức `get_model` lọc bỏ các nhà cung cấp đám mây:
    ```python
    provider_lower = model.provider.lower().replace("-", "_")
    if provider_lower not in ("ollama", "openai_compatible"):
        raise ConfigurationError("Cloud AI providers are disabled by local privacy policy.")
    ```
    Mọi mô hình sử dụng đều phải thuộc về `ollama` (chạy offline qua Docker/Local Service) hoặc `openai_compatible` (được cấu hình trỏ tới máy chủ cục bộ trong mạng LAN).
  * **Tự động phát hiện mô hình cục bộ (Automatic Model Discovery):**
    Thông qua `model_discovery.py`, hệ thống kết nối tới endpoint `/api/tags` của Ollama cục bộ để quét và đăng ký tự động các mô hình đang khả dụng vào cơ sở dữ liệu SurrealDB, phân loại loại mô hình (language hoặc embedding) dựa trên tên (ví dụ: llama, qwen, deepseek, nomic-embed).

### 2.2 Cấp phát Động theo Kích thước Ngữ cảnh (`provision_langchain_model`)
* **Tệp mã nguồn:** `my_notebook/ai/provision.py`
* **Cơ chế hoạt động:**
  * Khi thực thi một tác vụ AI, hệ thống tính toán tổng số lượng token của prompt đầu vào (`token_count`).
  * Nếu số lượng token vượt quá ngưỡng **105,000 tokens**, hệ thống sẽ tự động chuyển đổi sang mô hình có ngữ cảnh lớn (`large_context_model` - ví dụ: các mô hình Llama-3-Gradient hoặc Qwen có cửa sổ ngữ cảnh cực rộng) thay vì sử dụng mô hình chat mặc định để tránh tràn bộ nhớ ngữ cảnh.
  * Trả về thực thể `BaseChatModel` tương thích với LangChain thông qua phương thức `model.to_langchain()` của thư viện `esperanto`.

---

## 3. Quản lý Prompt bằng Mẫu Jinja (Prompt Templates)

* **Vị trí lưu trữ:** `prompts/`
* **Công cụ hỗ trợ:** Thư viện `ai-prompter`.
* **Mô tả:**
  * Toàn bộ prompt hệ thống được tách rời khỏi mã nguồn Python và viết dưới dạng các tệp tin template `.jinja` (ví dụ: `ask/entry.jinja`, `ask/query_process.jinja`, `ask/final_answer.jinja`).
  * Việc sử dụng công cụ `Prompter` giúp hệ thống render các prompt động một cách an toàn bằng cú pháp Jinja2, truyền các biến trạng thái từ đồ thị LangGraph (như danh sách kết quả tìm kiếm, lịch sử chat, nội dung ghi chú) vào prompt một cách dễ dàng và tường minh.

---

## 4. Sinh Trích dẫn & Truy vết Siêu dữ liệu (Citations & Trace Metadata)

Để đáp ứng tiêu chuẩn học thuật của luận văn tốt nghiệp, hệ thống triển khai cơ chế sinh trích dẫn nguồn dữ liệu gốc và truy vết chuỗi cung ứng dữ liệu (Data Lineage) một cách khoa học:

### 4.1 Cơ chế Sinh Trích dẫn (Citation Generation)
* Trong node `provide_answer` của đồ thị `ask.py`, khi kết quả tìm kiếm vector được trả về từ SurrealDB, hệ thống thu thập danh sách định danh bản ghi (`ids = [r["id"] for r in results]`) tương ứng với từng đoạn văn bản.
* Danh sách ID này được truyền trực tiếp vào template `ask/query_process.jinja`. Mô hình LLM được yêu cầu bắt buộc phải đánh dấu các nhận định của mình bằng các thẻ trích dẫn chứa ID nguồn tương ứng (ví dụ: `[source:xxx]`, `[note:yyy]`).
* Nhờ đó, người dùng có thể click trực tiếp vào trích dẫn trên giao diện để mở tài liệu gốc, triệt tiêu hiện tượng ảo giác (hallucination) của LLM.

### 4.2 Truy vết Siêu dữ liệu AI (Trace Metadata & RecipeRun)
* **Trạng thái:** *Đã triển khai*.
* Khi một công thức AI chạy thành công, node `save_output_and_trace` trong `personal_agent.py` lưu vết toàn bộ quá trình bằng cách tạo một bản ghi `RecipeRun` trong cơ sở dữ liệu:
  * **`recipe_id`**: Định danh công thức AI đã chạy.
  * **`input_ids`**: Danh sách ID của toàn bộ tài liệu nguồn (`source`) và ghi chú (`note`) nằm trong Gói ngữ cảnh đã đóng góp vào đầu vào cho LLM.
  * **`model_id`**: Định danh mô hình đã thực thi tác vụ.
  * **`provider_mode`**: Trạng thái bảo mật khi thực thi (local).
  * **`output_note_id`**: ID của ghi chú kết quả được sinh ra.
* Ghi chú kết quả sinh ra cũng được đính kèm các trường siêu dữ liệu bảo mật: `created_by_model`, `privacy_mode`, `linked_recipe_run_id`, và `linked_source_ids`.
* **Ý nghĩa khoa học:** Tạo ra một cây phả hệ dữ liệu rõ ràng. Người dùng hoặc các kiểm toán viên bảo mật có thể truy vết ngược lại chính xác ghi chú AI này được tạo ra bởi mô hình nào, công thức nào, và từ những nguồn tài liệu thô nào của người dùng.
* **Hiển thị giao diện (UI Integration):** Trong phiên bản Evidence Workspace v1, siêu dữ liệu trace này được render trực quan ngay trên cột Studio của giao diện Notebook (`Workspace3Cols`) sau khi Recipe chạy xong (bao gồm Run ID, Recipe ID, Provider Mode, Context Pack ID và số lượng nguồn đầu vào), đảm bảo tính minh bạch dữ liệu (Data Lineage) tuyệt đối cho người sử dụng.

### 4.3 Truy vết và Lưu vết cho Daily Digest (Daily Digest Tracing)
* **Trạng thái:** *Đã triển khai hoàn thiện*.
* **Mô tả chi tiết:**
  * Mỗi bản tin Daily Digest sau khi sinh ra sẽ được lưu vào cơ sở dữ liệu như một `Note` thông thường nhưng có trường `note_type` được đánh dấu là `insight`, `origin` là `daily_digest` và `privacy_mode` là `local`.
  * Ghi chú này liên kết trực tiếp tới các tài liệu nguồn thô thông qua trường `linked_source_ids` (chứa danh sách ID của các tài liệu nguồn được tổng hợp trong 24 giờ qua).
  * Mỗi lượt sinh thành công hoặc thất bại đều ghi nhận vào bảng `digest_log` lưu trữ `status`, `note_id`, `tokens_used`, `provider_mode`, `error_type`, `error_message` đã che mờ dữ liệu nhạy cảm và thời gian khởi tạo `created` để theo dõi hiệu suất và lịch sử vận hành của Local LLM.
  * API lấy bản tin mới nhất lọc theo `origin = 'daily_digest'`, do đó không trộn lẫn ghi chú `insight` được tạo bởi các recipe khác.
