# Phân hệ Tóm tắt Hàng ngày (Daily Digest Module)

Phân hệ Daily Digest chịu trách nhiệm tự động tổng hợp, cô đọng toàn bộ kiến thức, ghi chép mới được thêm vào hệ thống trong vòng 24 giờ qua thành một bản tin tóm tắt tri thức hữu ích.

## 1. Bài toán cần giải quyết (Problem Solved)

Người dùng quản lý tri thức thường đối mặt với tình trạng "quá tải thông tin" (Information Overload) khi nạp hàng loạt bài báo, tài liệu và ghi chú mỗi ngày. Bài toán đặt ra là:
- Làm sao để hệ thống tự động lọc và tóm tắt những gì người dùng vừa nạp trong 24 giờ qua thành một bức tranh toàn cảnh?
- Vì đây là dữ liệu cá nhân, làm sao để quá trình tổng hợp này được thực hiện hoàn toàn ngoại tuyến mà không rò rỉ dữ liệu qua các API đám mây?
- Nếu trong lúc tóm tắt, LLM vô tình lấy phải dữ liệu cực kỳ nhạy cảm (như mật khẩu, API key) được lưu trong sổ tay, làm sao để hệ thống chặn đứng nguy cơ này?

## 2. Cơ sở lý thuyết và Kỹ thuật cốt lõi (Fundamental Technique)

Phân hệ giải quyết bài toán bằng cách áp dụng các kỹ thuật:
- **Retrieval & Summarization:** Truy vấn dữ liệu theo khung thời gian (Time-window retrieval) từ cơ sở dữ liệu thay vì quét toàn bộ kho tri thức, sau đó ghép nối thành ngữ cảnh thô (Context Concatenation) để LLM xử lý.
- **Privacy Gate (Chốt chặn bảo mật):** Sử dụng kỹ thuật Pattern Matching (RegEx) để quét qua văn bản thô nhằm phát hiện chữ ký (signatures) của thông tin nhạy cảm. Quá trình này áp dụng hai chính sách: Che mờ (Redaction) cho các thông tin rủi ro thấp và Chặn cứng (Hard Block) cho các secrets rủi ro cao.
- **Systematic Prompting:** Sử dụng kỹ thuật nhắc nhở hệ thống (System Prompt) có cấu trúc, buộc LLM không chỉ tóm tắt mà phải sinh ra "câu hỏi gợi mở" và "hành động tiếp theo".

## 3. Hiện thực trong Codebase (Codebase Implementation Path)

Các tệp tin cấu trúc lõi của phân hệ này bao gồm:
- **Tầng Dịch vụ:** `api/digest_service.py` điều phối logic thu thập dữ liệu, quét bảo mật, gọi LLM, lưu trữ và ghi log.
- **Tầng Giao tiếp (Router):** `api/routers/digest.py` chứa các endpoint `/generate`, `/latest`, và `/summary`.
- **Chốt chặn Bảo mật:** `api/privacy_service.py` chứa hàm `check_privacy_gate()` đóng vai trò cổng gác.

### 3.1. Dữ liệu Đầu vào (Input)
Hệ thống truy vấn cơ sở dữ liệu SurrealDB để lấy ra hai nhóm dữ liệu:
- Các `Source` được cập nhật trong 24 giờ qua (trừ trạng thái `archived`).
- Các `Note` được cập nhật trong 24 giờ qua (trừ loại `insight` dành riêng cho hệ thống).
- **Cơ chế Khởi động nguội (Cold Start):** Nếu không có dữ liệu nào trong 24 giờ, hệ thống tự động fallback lấy 5 tài liệu nguồn và 5 ghi chú cập nhật gần nhất.

## 4. Luồng dữ liệu (Data Flow)

Luồng hoạt động từ khi kích hoạt đến khi sinh ra bản tin được mô tả qua sơ đồ sau:

```mermaid
flowchart TD
    A[Start Request] --> B[Truy vấn dữ liệu 24 giờ qua từ SurrealDB]
    B --> C{Có dữ liệu?}
    C -->|No| D[Lấy 5 phần tử gần nhất - Cold Start]
    C -->|Yes| E[Ghép dữ liệu thô thành ngữ cảnh]
    D --> E
    E --> F[Quét bảo mật qua check_privacy_gate]
    F --> G{Phát hiện Secrets?}
    G -->|Yes| H[Ghi digest_log failed và ném SecurityError]
    G -->|No| I[Che mờ thông tin nhạy cảm nhẹ (Redaction)]
    I --> J[Nạp system.txt & human.txt để render prompt]
    J --> K[Gọi Local LLM sinh tóm tắt]
    K --> L[Lưu Note origin daily_digest & liên kết ID gốc]
    L --> M[Ghi nhận nhật ký vào bảng digest_log]
    M --> N[End / Trả về kết quả cho UI]
```

## 5. Kết quả đạt được (Achieved Result)

- Xây dựng thành công tính năng tổng hợp dữ liệu định kỳ chạy hoàn toàn bằng LLM cục bộ (Ollama).
- Tích hợp thành công **Privacy Gate**: Nếu phát hiện secrets (như OpenAI key hay AWS key), hệ thống sẽ lập tức dừng Request, ghi log lỗi an toàn và hiển thị cảnh báo chặn trên UI mà không làm lộ secret gốc.
- Dữ liệu được quản lý minh bạch: Bản tin tóm tắt được lưu dưới dạng `Note` có gán nhãn `origin = 'daily_digest'` giúp hệ thống không bị nhầm lẫn khi đọc lại dữ liệu vào ngày hôm sau. Nhật ký chạy (Trace) cũng được lưu đầy đủ vào bảng `digest_log` bao gồm số lượng tokens đã tiêu thụ.

## 6. Giới hạn và Hướng phát triển (Limitations/Future Work)

- **Tràn cửa sổ ngữ cảnh (Context Overflow):** Nếu người dùng nạp quá nhiều tài liệu dài (như sách, báo cáo) trong 24 giờ, việc ghép nối ngữ cảnh thô (Context Concatenation) sẽ gây tràn giới hạn Token của LLM nhỏ. Cần tích hợp thuật toán đo lường và cắt bớt ngữ cảnh (Token-aware truncation) từ `ContextBuilder` vào `digest_service`.
- **Cần lập lịch tự động:** Hiện tại Daily Digest vẫn đang yêu cầu người dùng kích hoạt thủ công (nhấn nút "Generate"). Hướng phát triển tiếp theo là xây dựng cơ chế lập lịch tự động (Local Cron Job) chạy chìm vào một giờ cố định mỗi ngày.
- **Tính toán Hàng đợi (Queueing):** Việc gọi LLM để tóm tắt một lượng lớn văn bản rất tiêu tốn tài nguyên GPU. Nếu hệ thống đồng thời phải xử lý các tác vụ RAG khác, ứng dụng sẽ bị treo. Cần thiết lập hàng đợi suy luận toàn cục (Global Inference Semaphore).
