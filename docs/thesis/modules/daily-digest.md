# Phân hệ Tóm tắt Hàng ngày (Daily Digest Module)

Phân hệ Daily Digest chịu trách nhiệm tổng hợp, cô đọng toàn bộ kiến thức, ghi chép mới được thêm vào hệ thống trong vòng 24 giờ qua thành một bản tin tóm tắt tri thức hữu ích, đi kèm các câu hỏi gợi mở và hành động tiếp theo. Phân hệ được thiết kế theo đúng triết lý local-first và private-by-default.

---

## 1. Mục tiêu (Objective)
- Tự động hóa việc tổng hợp thông tin hàng ngày giúp người dùng nhanh chóng nắm bắt tiến trình học tập và làm việc.
- Ưu tiên thực thi ngoại tuyến bằng mô hình ngôn ngữ lớn cục bộ (Local LLM).
- Giảm rủi ro rò rỉ thông tin bằng cách kiểm duyệt dữ liệu qua chốt chặn bảo mật (Privacy Gate) và lọc nhạy cảm trước khi gửi tới LLM.
- Giữ vết nguồn gốc thông tin (trace/citation) và ghi nhật ký hoạt động (tokens, note ID).

---

## 2. Các tệp tin liên quan (Related Files)
- **Backend Service:** [digest_service.py](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/api/digest_service.py) (Logic thu thập dữ liệu, quét bảo mật, gọi LLM, lưu trữ và ghi log).
- **API Router:** [digest.py](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/api/routers/digest.py) (Các endpoints `/generate`, `/latest`, và `/summary` với error handling chuẩn hóa).
- **Frontend API Client:** [digest.ts](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/frontend/src/lib/api/digest.ts) (Tương tác API thật, loại bỏ hoàn toàn mock data).
- **Dashboard UI:** [page.tsx](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/frontend/src/app/page.tsx) (Giao diện hiển thị trực quan các trạng thái hoạt động thực tế).

---

## 3. Dữ liệu Đầu vào (Input)
- Toàn bộ các bản ghi thuộc bảng `source` có trạng thái khác `archived` và được cập nhật trong vòng 24 giờ qua.
- Toàn bộ các bản ghi thuộc bảng `note` có loại khác `insight` (loại dành riêng cho digest) và được cập nhật trong 24 giờ qua.
- Cơ chế khởi động nguội (Cold Start): Nếu không có cập nhật trong 24 giờ, hệ thống sẽ lấy 5 tài liệu nguồn và 5 ghi chú được cập nhật gần nhất để làm đầu vào.

---

## 4. Các bước Xử lý (Processing Steps)

```mermaid
flowchart TD
    A[Start Request] --> B[Truy vấn dữ liệu 24 giờ qua]
    B --> C{Có dữ liệu?}
    C -->|No| D[Lấy 5 phần tử gần nhất - Cold Start]
    C -->|Yes| E[Ghép dữ liệu thô thành ngữ cảnh]
    D --> E
    E --> F[Quét bảo mật qua check_privacy_gate]
    F --> G{Phát hiện Secrets?}
    G -->|Yes| H[Ghi digest_log failed và ném SecurityError]
    G -->|No| I[Che mờ nhạy cảm qua redact_text_for_privacy]
    I --> J[Nạp system.txt & human.txt để render prompt]
    J --> K[Gọi Local LLM sinh tóm tắt]
    K --> L[Lưu Note origin daily_digest & liên kết ID gốc]
    L --> M[Ghi nhận nhật ký vào digest_log]
    M --> N[End / Trả về kết quả]
```

1. **Thu thập dữ liệu nguồn:** Đọc dữ liệu từ cơ sở dữ liệu SurrealDB qua hàm `repo_query`.
2. **Kiểm tra Privacy Gate:** Chạy dữ liệu ngữ cảnh thô qua `check_privacy_gate()` nhằm phát hiện API keys, thông tin tài khoản hoặc secrets. Nếu phát hiện vi phạm, hệ thống lập tức ném lỗi `SecurityError` và hủy tác vụ.
3. **Che mờ dữ liệu (Redaction):** Làm sạch các nhạy cảm thông thường bằng cách thay thế chúng với placeholder `[REDACTED_...]`.
4. **Cấp phát Prompt:** Đọc prompt mẫu từ các tệp `prompts/digest/system.txt` và `human.txt`.
5. **Thực thi Mô hình ngôn ngữ cục bộ:** Gọi mô hình `chat` hoặc `transformation` mặc định thông qua LangChain `ainvoke`.
6. **Lưu vết và Nhật ký:**
   - Lưu kết quả tóm tắt thành một ghi chú (`Note`) mới có `note_type = 'insight'`, `origin = 'daily_digest'` và `privacy_mode = 'local'`.
   - Lưu trữ danh sách tài liệu nguồn tham chiếu vào thuộc tính `linked_source_ids`.
   - Tạo bản ghi trong bảng `digest_log` cho cả lượt thành công và thất bại, gồm `status`, `note_id`, `tokens_used`, `provider_mode`, `error_type` và `error_message` đã được che mờ nhạy cảm khi có lỗi.

---

## 5. Mô hình / Thư viện sử dụng (Models / Libraries)
- **Mô hình AI:** Local Chat LLM (như Llama 3 hoặc Qwen chạy qua Ollama cục bộ).
- **Thư viện AI:** LangChain (cho cấu trúc tin nhắn và gọi mô hình), `tiktoken` hoặc wrapper nội bộ để ước lượng số token.
- **Cơ sở dữ liệu:** SurrealDB (lưu trữ vector và dữ liệu quan hệ), SurrealQL.

---

## 6. Dữ liệu Đầu ra (Output)
- Bản ghi `Note` chứa tiêu đề, ngày tháng và nội dung tóm tắt được cấu trúc gồm:
  - Bản tóm tắt tri thức cốt lõi.
  - Các câu hỏi mở gợi suy nghĩ trong ngày.
  - Các hành động/tài liệu đề xuất cần đọc tiếp theo.
  - Danh sách tài liệu được tổng hợp.
- Trả về mã lỗi HTTP 403 Forbidden nếu bị chặn bởi bảo mật hoặc HTTP 422 nếu thiếu cấu hình mô hình LLM.

---

## 7. Quan hệ với các Phân hệ khác (Pipeline Connections)
- Nhận dữ liệu đầu vào từ phân hệ **Ingestion & Inbox** (các sources được triaged).
- Trực tiếp lưu trữ sản phẩm đầu ra vào phân hệ **Notebook & Workspace** dưới dạng Ghi chú.
- Sử dụng trực tiếp cấu phần **Privacy Guard** (`privacy_service.py` và `privacy_scan.py`) để kiểm soát biên an toàn dữ liệu.

---

## 8. Trạng thái Triển khai & Nhận xét (Implementation Status & Evaluation)
- **Trạng thái:** **Đã có đường chạy E2E cơ bản**.
- **Hành vi quan sát cần kiểm chứng bằng bộ đánh giá:**
  - Khi có dữ liệu mới, hệ thống có thể sinh bản tin tóm tắt và ghi nhận trace/citation metadata.
  - Khi phát hiện secrets (như OpenAI key hay AWS key), Privacy Gate được kỳ vọng chặn request và hiển thị cảnh báo trên UI; cần tiếp tục đo tỷ lệ false positive/false negative trên bộ dữ liệu kiểm thử.
  - Endpoint lấy bản tin mới nhất chỉ đọc các ghi chú có `origin = 'daily_digest'`, tránh nhầm lẫn với các ghi chú `insight` do công thức AI khác tạo ra.
  - Lọc bỏ hoàn toàn mock data trên UI, dashboard đồng bộ trực tiếp với số lượng ghi chú và tài liệu thật của người dùng qua endpoint `/api/digest/summary`.
- **Hạn chế:** Tốc độ tạo bản tin digest phụ thuộc vào cấu hình phần cứng cục bộ chạy Ollama; chất lượng tóm tắt và độ chính xác citation cần được đo bằng golden dataset.
- **Đề xuất cải tiến:** Tích hợp cơ chế lập lịch tự động (cron job cục bộ), hàng đợi tài nguyên AI và bộ đánh giá định kỳ cho digest.
