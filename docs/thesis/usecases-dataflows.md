# Đặc tả Use Case và Luồng Dữ liệu Hệ thống

Tài liệu này đặc tả chi tiết các chức năng đã và đang thiết kế trong hệ thống **My Notebook** chạy cục bộ (local-first) dưới góc nhìn **Use Case** tiêu chuẩn và **Luồng dữ liệu (Data Flow)**. Tài liệu được biên soạn phục vụ báo cáo luận văn tốt nghiệp, bám sát cấu trúc mã nguồn thực tế và ranh giới bảo mật của dự án.

---

## 1. Tác nhân hệ thống (Actors)

Hệ thống My Notebook tương tác với bốn tác nhân chính sau:

| Tác nhân | Loại | Mô tả |
| --- | --- | --- |
| **Người dùng cá nhân (User)** | Con người | Tác nhân chính sử dụng giao diện Next.js cockpit để quản trị tri thức, hỏi đáp, chạy công thức AI và quản lý cấu hình. |
| **Web Clipper (Clipper Client)** | Hệ thống | Trình thu thập dữ liệu web/tiện ích mở rộng trình duyệt gửi văn bản hoặc URL trang web cần ingest vào hệ thống thông qua API xác thực bằng token. |
| **Local LLM / Ollama** | Dịch vụ | Bộ engine suy luận ngôn ngữ tự nhiên và tính toán vector nhúng (embeddings) chạy ngoại tuyến trên máy cục bộ. |
| **SurrealDB** | Cơ sở dữ liệu | Hệ quản trị cơ sở dữ liệu đa mô hình (quan hệ, tài liệu, vector, đồ thị) lưu trữ toàn bộ dữ liệu nghiệp vụ, checkpoint và index tìm kiếm. |

---

## 2. Sơ đồ Use Case tổng thể (System Use Case Diagram)

Dưới đây là sơ đồ Use Case mô tả mối quan hệ giữa các tác nhân và các phân hệ chức năng trong hệ thống My Notebook:

```mermaid
flowchart TD
    user((User))
    clipper((Web Clipper))
    ollama((Local LLM / Ollama))
    db[(SurrealDB)]

    subgraph KNS["Phân hệ Quản lý Tri thức & Không gian Chứng cứ"]
        UC1[Quản lý Notebook]
        UC2[Nạp & Quản lý Nguồn tài liệu - Ingest]
        UC3[Quản lý Ghi chú & Insight]
        UC4[Thiết lập Gói Ngữ cảnh - Context Pack]
    end

    subgraph AIS["Phân hệ Trợ lý AI & Tìm kiếm Grounded"]
        UC5[Hỏi đáp / Chat Sổ tay & Nguồn]
        UC6[Vector/Text Search & Hybrid Search/RRF - planned]
        UC7[Citation Extraction [CURRENT] & Citation Validation strict enforcement [PLANNED]]
    end

    subgraph AUT["Phân hệ Tự động hóa & Chuyển đổi nội dung"]
        UC8[Thực thi Công thức AI - Recipe Run]
        UC9[Sinh Bản tin Tóm tắt Hàng ngày - Daily Digest]
        UC10[Sinh Kịch bản & Âm thanh Podcast]
    end

    subgraph SEC["Phân hệ Cấu hình & Bảo mật cục bộ"]
        UC11[Cấu hình Mô hình & Mã hóa Thông tin xác thực]
        UC12[Kiểm duyệt Biên an toàn - Privacy Scan]
        UC13[Xuất dữ liệu an toàn - Safe Export]
    end

    user --> UC1
    user --> UC2
    user --> UC3
    user --> UC4
    user --> UC5
    user --> UC8
    user --> UC9
    user --> UC10
    user --> UC11
    user --> UC13

    clipper --> UC2

    UC2 -.->|Kích hoạt tự động| UC6
    UC5 -.->|Bao gồm| UC6
    UC5 -.->|Bao gồm| UC7
    UC8 -.->|Bao gồm| UC12
    UC9 -.->|Bao gồm| UC12

    UC1 --- db
    UC2 --- db
    UC3 --- db
    UC4 --- db
    UC5 --- ollama
    UC6 --- db
    UC8 --- ollama
    UC9 --- ollama
    UC10 --- ollama
    UC12 --- db
    UC11 --- db
```

---

## 3. Đặc tả chi tiết Use Case tiêu chuẩn

### 3.1. Phân hệ 1: Quản lý Tri thức & Không gian Chứng cứ

#### Use Case 1: Quản lý Notebook (Manage Notebook)
* **Mô tả:** Cho phép Người dùng tạo, đặt tên, chỉnh sửa mô tả và xóa các Notebook — không gian làm việc cấp cao nhất trong hệ thống, mỗi Notebook gom nhóm tài liệu nguồn, ghi chú và gói ngữ cảnh theo một chủ đề nghiên cứu.
* **Tác nhân:** User, SurrealDB.
* **Tiền điều kiện:** Người dùng đã xác thực thành công với hệ thống (session hợp lệ).
* **Hậu điều kiện:** Bản ghi `Notebook` được tạo/sửa/xóa trong SurrealDB. Khi xóa, toàn bộ tài liệu nguồn và ghi chú liên kết được đánh dấu để dọn dẹp.
* **Luồng sự kiện chính:**
  1. Người dùng nhấn nút tạo mới hoặc chọn notebook cần sửa/xóa trên giao diện dashboard.
  2. Frontend gửi request đến API tương ứng: `POST /api/notebooks` (tạo), `PATCH /api/notebooks/{notebook_id}` (sửa), `DELETE /api/notebooks/{notebook_id}` (xóa).
  3. Backend kiểm tra xác thực và quyền sở hữu notebook.
  4. SurrealDB thực hiện thao tác nghiệp vụ.
  5. Backend trả về trạng thái thành công. Frontend cập nhật giao diện danh sách notebook.
* **Luồng ngoại lệ:**
  * *Xóa notebook chứa tài liệu đang được xử lý:* Hệ thống cảnh báo người dùng và yêu cầu xác nhận lại trước khi tiến hành.

#### Use Case 3: Quản lý Ghi chú & Insight (Manage Notes & Insights)
* **Mô tả:** Cho phép Người dùng tạo thủ công, chỉnh sửa, đánh dấu loại (`manual`, `insight`, `recipe_output`) và xóa các Ghi chú. Hệ thống cũng cho phép tạo ghi chú AI tự động thông qua các workflow Recipe hoặc Daily Digest.
* **Tác nhân:** User, SurrealDB, Local LLM (gián tiếp qua recipe/digest).
* **Tiền điều kiện:** Notebook đã tồn tại.
* **Hậu điều kiện:** Bản ghi `Note` được lưu vào SurrealDB và embedding của ghi chú được tính toán nền để hỗ trợ tìm kiếm vector.
* **Luồng sự kiện chính (Tạo ghi chú thủ công):**
  1. Người dùng nhập nội dung ghi chú vào textarea trên giao diện Workspace.
  2. Frontend gửi `POST /api/notes` kèm nội dung và `notebook_id`.
  3. Backend xác thực và lưu bản ghi `Note` mới (trường `note_type = 'manual'`).
  4. Nếu không có tiêu đề, backend gọi `prompt_graph` để sinh tiêu đề ngắn từ nội dung.
  5. Hệ thống kích hoạt `embed_note` nền để tính vector nhúng cho ghi chú.
  6. Ghi chú xuất hiện ngay trên giao diện; embedding sẵn sàng sau khi job nền hoàn tất.
* **Luồng ngoại lệ:**
  * *Nội dung ghi chú rỗng:* API trả về HTTP 422 Validation Error.

#### Use Case 2: Nạp & Quản lý Nguồn tài liệu (Ingest Source)
* **Mô tả:** Cho phép Người dùng tải lên tài liệu (PDF, DOCX, TXT), dán văn bản thô, gửi link trang web hoặc YouTube; hoặc Web Clipper tự động gửi trang web đã chụp vào inbox để trích xuất nội dung và tạo chỉ mục vector.
* **Tác nhân:** User, Web Clipper, SurrealDB, Local LLM.
* **Tiền điều kiện:** Hệ thống đã kết nối SurrealDB và cài đặt Ollama thành công.
* **Hậu điều kiện:** Nội dung văn bản thô được trích xuất hoàn thiện, lưu vào bảng `source` và các vector embedding được lưu vào bảng `source_embedding`.
* **Luồng sự kiện chính:**
  1. Tác nhân (User hoặc Web Clipper) gửi yêu cầu ingest kèm tài liệu/văn bản/URL qua endpoint API (`/api/sources` hoặc `/api/clipper`).
  2. API kiểm tra xác thực (bearer token đối với Web Clipper hoặc password đối với User).
  3. API lưu một bản ghi `Source` với trạng thái `processing`.
  4. Hệ thống chạy `source_graph` (đồ thị LangGraph) hoặc đưa tác vụ trích xuất văn bản vào hàng đợi nền.
  5. Mô-đun `content-core` thực hiện trích xuất nội dung văn bản thô dựa trên định dạng (PDF/TXT/HTML/YouTube transcript).
  6. Lưu kết quả trích xuất văn bản thô vào trường `full_text` của `Source`.
  7. Kích hoạt job nền `embed_source` để tính toán vector nhúng của từng chunk tài liệu qua mô hình embedding local của Ollama.
  8. Lưu các vector nhúng vào bảng `source_embedding` kết nối với bảng `source`.
  9. Cập nhật trạng thái `Source` thành `completed`.
* **Luồng ngoại lệ / Rẽ nhánh:**
  * *Lỗi định dạng không hỗ trợ:* Hệ thống lưu trạng thái `failed`, ghi nhận loại lỗi và trả về thông báo lỗi an toàn (ví dụ: "Định dạng tệp không được hỗ trợ").
  * *Lỗi mất kết nối Ollama khi embedding:* Tiến trình nền thử lại (retry) theo cấu hình hoặc chuyển trạng thái sang `failed`, ghi nhận log kỹ thuật nội bộ mà không rò rỉ ra UI.

#### Use Case 4: Thiết lập Gói Ngữ cảnh (Context Pack)
* **Mô tả:** Cho phép Người dùng duyệt danh sách nguồn/ghi chú trong Sổ tay, tick chọn thủ công các chứng cứ muốn làm việc, tạo thành một Context Pack đóng vai trò là ranh giới dữ liệu để đưa vào các tác vụ AI tiếp theo.
* **Tác nhân:** User, SurrealDB.
* **Tiền điều kiện:** Notebook đã chứa các tài liệu nguồn và ghi chú.
* **Hậu điều kiện:** Bản ghi `ContextPack` được tạo và lưu trữ liên kết với các `Source` và `Note` được chọn.
* **Luồng sự kiện chính:**
  1. Người dùng mở giao diện workspace 3 cột (`Workspace3Cols.tsx`), chọn các checkbox bên cạnh các nguồn/ghi chú.
  2. Người dùng nhấn nút lưu hoặc hệ thống tự động lưu bản nháp gói ngữ cảnh.
  3. Frontend gọi endpoint API `POST /api/notebooks/{notebook_id}/context` kèm cấu hình `ContextConfig`.
  4. Backend xử lý cấu hình (lọc nguồn bị bỏ qua `not in`, xác định kiểu hiển thị `insights` - ngắn hay `full content` - dài).
  5. Đếm số token ước lượng bằng thư viện `tiktoken` hoặc wrapper token local.
  6. Lưu hoặc chuẩn bị dữ liệu `ContextPack` phục vụ truyền dữ liệu vào Agent.
  7. Trả về payload cấu trúc ngữ cảnh kèm tổng số token (`total_tokens`).

---

### 3.2. Phân hệ 2: Trợ lý AI & Tìm kiếm Grounded (RAG & AI Assistant)

#### Use Case 5: Hỏi đáp / Chat Sổ tay & Nguồn (RAG Ask/Chat)
* **Mô tả:** Người dùng gửi câu hỏi đối thoại trong phạm vi Notebook hoặc một Nguồn tài liệu cụ thể. Trợ lý AI thực hiện tìm kiếm, tổng hợp câu trả lời và gắn trích dẫn nguồn chính xác.
* **Tác nhân:** User, Local LLM / Ollama, SurrealDB.
* **Tiền điều kiện:** Người dùng đã cấu hình mô hình LLM hợp lệ; dữ liệu đã được nạp và tạo chỉ mục.
* **Hậu điều kiện:** Sinh câu trả lời grounded dựa trên context đã chọn/truy xuất; citation được trích xuất ở mức cơ bản, còn strict citation validation toàn cục là hướng hardening.
* **Luồng sự kiện chính:**
  1. Người dùng nhập câu hỏi trên UI và chọn phạm vi (toàn bộ Notebook hoặc một vài Source/Note cụ thể).
  2. Frontend gửi request tới API chat/ask (`/api/search/ask` hoặc `/api/source-chat/{source_id}`).
  3. Nếu người dùng chọn đích danh chứng cứ: backend lấy trực tiếp nội dung (`full_text`/`content`) của các tài liệu đó qua `ContextBuilder`.
  4. Nếu người dùng không chọn: backend gọi truy vấn vector `fn::vector_search` trong SurrealDB tìm top K chunk tương đồng nhất.
  5. Nếu truy vấn vector lỗi hoặc rỗng: backend áp dụng fallback lấy các nguồn cập nhật gần nhất trong notebook.
  6. Xây dựng prompt chứa ngữ cảnh và câu hỏi, gửi qua `check_privacy_gate()` để quét thông tin nhạy cảm.
  7. Truyền prompt tới mô hình ngôn ngữ local (Ollama) để sinh câu trả lời (có thể stream SSE hoặc trả về dạng JSON).
  8. Trợ lý AI sinh nội dung có chứa thẻ trích dẫn cấu trúc (ví dụ: `[source:source_id]`).
  9. Hiện tại hệ thống trích xuất citation tag bằng regex và trả về citation cho frontend. Đối với một số workflow nâng cao như Multi-Agent Writer, `validate_citations()` đã được áp dụng để kiểm tra `allowed_context_ids`. Việc bắt buộc `validate_citations()` trên toàn bộ các đường Ask/Chat là hạng mục planned hardening.
  10. Trả về kết quả hoàn chỉnh (chứa `answer` và danh sách `citations` đã trích xuất) hiển thị lên UI.

#### Use Case 6: Tìm kiếm Vector & Toàn văn bản (Vector Search & BM25 Full-text Search) — *Planned Hardening*
* **Mô tả:** Hệ thống cung cấp hai cơ chế tìm kiếm bổ sung nhau: (1) **Vector Search** tìm kiếm theo ngữ nghĩa dựa trên cosine similarity của embedding, và (2) **BM25 Full-text Search** tìm kiếm chính xác theo từ khóa. Hybrid Search kết hợp cả hai bằng thuật toán RRF là hướng nâng cấp tiếp theo, chưa triển khai hoàn chỉnh.
* **Tác nhân:** API Backend, SurrealDB, Local LLM (Ollama - cho embedding vector).
* **Tiền điều kiện:** Tài liệu đã được nạp, chunked và tạo embedding. SurrealDB đã có đầy đủ index BM25 và vector.
* **Hậu điều kiện:** Trả về danh sách chunk/source liên quan nhất được sắp xếp theo điểm tương đồng, phục vụ đầu vào cho `ContextBuilder`.
* **Luồng sự kiện chính (Vector Search):**
  1. Backend nhận câu hỏi người dùng, gửi câu hỏi đến Ollama embedding model để sinh query vector.
  2. Gọi function SurrealDB `fn::vector_search(query_vector, limit=10)` thực hiện tính cosine similarity trên bảng `source_embedding`.
  3. SurrealDB trả về top-K chunk cùng với điểm tương đồng và `source_id` gốc.
  4. `ContextBuilder` nhận danh sách chunk và xây dựng context theo token budget.
* **Luồng sự kiện chính (BM25 Text Search):**
  1. Backend gọi function SurrealDB `fn::text_search(query_text)` trên các index BM25 đã định nghĩa.
  2. SurrealDB thực hiện tìm kiếm toàn văn bản dựa trên BM25 scoring (ưu tiên tần suất từ khóa và nghịch đảo tần suất tài liệu).
  3. Kết quả top-K chunk/source được trả về.
* **Trạng thái triển khai:** Vector Search và BM25 Full-text Search đã có function và code gọi trong ask/chat pipeline. Hybrid Search tự động (RRF Merge) là **hướng nâng cấp tiếp theo, chưa triển khai**.

---

### 3.3. Phân hệ 3: Tự động hóa & Chuyển đổi nội dung (Automation & Transformations)

#### Use Case 8: Thực thi Công thức AI (Recipe Run)
* **Mô tả:** Người dùng áp dụng một "Công thức" xử lý tri thức (như Tóm tắt ý chính, Trích xuất thuật ngữ, Đọc phản biện) lên một gói chứng cứ đã chọn (Context Pack).
* **Tác nhân:** User, Local LLM, SurrealDB.
* **Tiền điều kiện:** Có ít nhất một Gói ngữ cảnh và Công thức AI được định nghĩa.
* **Hậu điều kiện:** Kết quả được lưu thành một ghi chú mới, ghi nhận đầy đủ siêu dữ liệu vết (`RecipeRun` trace metadata).
* **Luồng sự kiện chính:**
  1. Người dùng chọn Context Pack và chọn Recipe AI trên tab Studio (`StudioWorkspace.tsx`).
  2. Người dùng kích hoạt chạy Recipe. Frontend gửi yêu cầu `POST /api/transformations/execute`.
  3. Backend khởi tạo trạng thái chạy và lưu bản ghi `RecipeRun` với status `running`.
  4. Kích hoạt đồ thị LangGraph `personal_agent_graph` xử lý bất đồng bộ.
  5. Đồ thị dựng dữ liệu ngữ cảnh thô từ Context Pack và thực hiện quét `Privacy Gate` để chặn các thông tin nhạy cảm.
  6. Nếu an toàn, đồ thị chuyển tiếp ngữ cảnh và prompt công thức vào `transformation_graph` để gọi LLM local sinh kết quả.
  7. Đồ thị nhận kết quả văn bản thô, tạo một ghi chú (`Note`) mới lưu kết quả.
  8. Cập nhật `RecipeRun` ghi nhận siêu dữ liệu trace (ID của note đầu ra, danh sách ID nguồn đầu vào, ID của recipe, và chế độ provider/model đã chạy).
  9. Cập nhật status `RecipeRun` thành `completed`.
  10. Frontend liên tục polling trạng thái job (khoảng 1 giây/lần) phát hiện hoàn tất và cập nhật hiển thị ghi chú mới trên màn hình.

#### Use Case 9: Sinh Bản tin Tóm tắt Hàng ngày (Daily Digest)
* **Mô tả:** Hệ thống tự động hoặc người dùng kích hoạt tổng hợp toàn bộ các nguồn tài liệu và ghi chép mới được thêm vào hệ thống trong vòng 24 giờ qua thành một bản tin tóm tắt tri thức hữu ích.
* **Tác nhân:** User, Local LLM, SurrealDB.
* **Tiền điều kiện:** Hệ thống có phát sinh hoạt động thêm/sửa tài liệu hoặc ghi chú trong vòng 24 giờ qua (hoặc cold-start kích hoạt).
* **Hậu điều kiện:** Tạo một ghi chú insight tóm tắt, lưu vết lịch sử chạy trong `digest_log`.
* **Luồng sự kiện chính:**
  1. Người dùng nhấn nút "Generate Daily Digest" trên dashboard hoặc hệ thống kích hoạt tự động.
  2. API `/api/digest/generate` truy vấn SurrealDB lấy các nguồn và ghi chú cập nhật trong 24 giờ qua.
  3. Nếu không có dữ liệu (Cold Start): Hệ thống tự động fallback lấy 5 nguồn và 5 ghi chú cập nhật gần nhất.
  4. Xây dựng ngữ cảnh tổng hợp, chạy qua chốt chặn an toàn `check_privacy_gate()`. Nếu phát hiện secret/API key, dừng ngay lập tức, ghi nhận log lỗi `SecurityError` và trả về HTTP 403.
  5. Thực hiện che mờ thông tin nhạy cảm thông thường (redaction).
  6. Render hệ thống prompt mẫu từ `prompts/digest/system.txt` và `human.txt`.
  7. Gọi Local LLM qua LangChain `ainvoke` sinh bản tin tóm tắt tri thức, câu hỏi gợi mở và hành động tiếp theo.
  8. Lưu bản tin thành `Note` mới có `note_type = 'insight'` và `origin = 'daily_digest'`.
  9. Lưu thông tin vết thực thi (chế độ provider, model, tokens đã dùng, note_id đầu ra) vào bảng `digest_log`.
  10. Trả về kết quả hiển thị lên giao diện dashboard của người dùng.

#### Use Case 10: Sinh Kịch bản & Âm thanh Podcast — *Thử nghiệm*
* **Mô tả:** Hệ thống sinh nội dung kịch bản podcast (script) dạng hội thoại hai người dẫn từ một bộ tài liệu được chọn. Tính năng TTS (Text-to-Speech) để sinh file âm thanh thực sự vẫn đang trong giai đoạn tích hợp và chưa ổn định trên mọi cấu hình.
* **Tác nhân:** User, Local LLM, SurrealDB.
* **Tiền điều kiện:** Notebook đã có tài liệu nguồn; mô hình LLM và TTS (nếu có) đã được cấu hình.
* **Hậu điều kiện:** Kịch bản podcast được lưu thành `Note`. File âm thanh (nếu TTS thành công) được lưu vào thư mục output.
* **Luồng sự kiện chính:**
  1. Người dùng kích hoạt tính năng Podcast từ Workspace Studio (`StudioWorkspace.tsx`).
  2. API `/api/podcast/generate` nhận yêu cầu, đọc context từ notebook/context pack.
  3. `podcast_service.py` dựng outline kịch bản rồi gọi LLM sinh script dạng hội thoại (Host A / Host B).
  4. Script được lưu vào bảng `podcast` dưới dạng JSON có cấu trúc.
  5. Nếu TTS đã cấu hình: hệ thống đọc từng đoạn script, gọi TTS engine sinh file audio, ghép thành file podcast hoàn chỉnh.
  6. Trả về script và đường dẫn file audio (hoặc chỉ script nếu TTS chưa sẵn sàng).
* **Trạng thái triển khai:** Schema và workflow tạo script podcast đã triển khai. TTS offline và ghép audio là tính năng **đang tích hợp (experimental)**.

---

### 3.4. Phân hệ 4: Cấu hình & Bảo mật cục bộ

#### Use Case 11: Cấu hình Mô hình & Mã hóa Thông tin xác thực (Credential Management)
* **Mô tả:** Cho phép Người dùng thêm, sửa hoặc xóa thông tin xác thực cho các provider AI bên ngoài (API key) hoặc tùy chỉnh endpoint mô hình local. Dữ liệu nhạy cảm được mã hóa bằng Fernet (AES-128-CBC) trước khi lưu vào SurrealDB.
* **Tác nhân:** User, SurrealDB.
* **Tiền điều kiện:** Biến môi trường `MY_NOTEBOOK_ENCRYPTION_KEY` đã được thiết lập. Chỉ có thể lưu credential khi key hợp lệ.
* **Hậu điều kiện:** Thông tin xác thực được mã hóa và lưu vào bảng `credential` trong SurrealDB. Hệ thống có thể truy xuất và giải mã khi cần gọi provider bên ngoài (nếu được phép).
* **Luồng sự kiện chính:**
  1. Người dùng mở trang Settings trên giao diện.
  2. Nhập tên provider, API key và endpoint (nếu cần).
  3. Frontend gửi `POST /api/credentials` kèm dữ liệu đã nhập.
  4. Backend lấy `MY_NOTEBOOK_ENCRYPTION_KEY` từ cấu hình, mã hóa API key bằng Fernet.
  5. Lưu bản ghi `Credential` (chứa ciphertext, không bao giờ lưu plaintext key) vào SurrealDB.
  6. Trả về HTTP 201 và thông báo thành công mà không echo lại key.
* **Luồng ngoại lệ:**
  * *`MY_NOTEBOOK_ENCRYPTION_KEY` chưa thiết lập:* Hệ thống từ chối lưu credential và trả lỗi cấu hình rõ ràng.

#### Use Case 12: Kiểm duyệt Biên an toàn (Privacy Gate Scan)
* **Mô tả:** Trước khi bất kỳ nội dung người dùng nào được gửi sang mô hình AI, hệ thống bắt buộc chạy quét bảo mật (Privacy Gate) để phát hiện và xử lý thông tin nhạy cảm như API key, mật khẩu, private keys, địa chỉ email nhạy cảm, và số thẻ tín dụng.
* **Tác nhân:** API Backend (tự động), SurrealDB.
* **Tiền điều kiện:** Dữ liệu ngữ cảnh đã được xây dựng và sẵn sàng đưa vào prompt.
* **Hậu điều kiện:** Context được xác nhận an toàn (hoặc đã che mờ) trước khi truyền cho LLM. Nếu phát hiện secret nguy hiểm, luồng bị dừng và ghi log.
* **Luồng sự kiện chính:**
  1. Bất kỳ workflow nào (RAG Ask, Recipe, Daily Digest, Multi-Agent) trước khi gọi LLM đều gọi `check_privacy_gate(context_text)`.
  2. Hàm `check_privacy_gate()` chạy một tập Regex pattern để phát hiện các mẫu secrets phổ biến (API key pattern, SSH private key header, password pattern...).
  3. **Nhánh A - Phát hiện Secret nguy hiểm (hard block):** Ném `SecurityError`, cập nhật trạng thái job thành `failed`, trả về HTTP 403 Forbidden với thông báo an toàn (không tiết lộ nội dung bị phát hiện).
  4. **Nhánh B - Phát hiện thông tin nhạy cảm thông thường (redact):** Che mờ (redact) thông tin bằng placeholder (ví dụ: `[REDACTED]`), luồng tiếp tục với context đã làm sạch.
  5. **Nhánh C - Không phát hiện gì (safe):** Trả về context nguyên vẹn, luồng tiếp tục bình thường.
* **Luồng ngoại lệ:**
  * *Nội dung quá lớn khiến regex timeout:* Hệ thống áp dụng giới hạn kích thước context trước khi scan, từ chối xử lý context vượt ngưỡng.

#### Use Case 13: Xuất dữ liệu an toàn (Safe Export)
* **Mô tả:** Cho phép Người dùng xuất nội dung Notebook (ghi chú, tóm tắt, kết quả recipe) ra các định dạng file (Markdown, JSON). Trước khi xuất, hệ thống bắt buộc chạy privacy scan để đảm bảo không có thông tin nhạy cảm bị xuất ra ngoài.
* **Tác nhân:** User, SurrealDB.
* **Tiền điều kiện:** Người dùng đã chọn nội dung cần xuất; hệ thống đã cấu hình safe export.
* **Hậu điều kiện:** File export được tạo ra và tải về máy người dùng, đảm bảo không chứa secrets hay thông tin nhạy cảm.
* **Luồng sự kiện chính:**
  1. Người dùng chọn phạm vi xuất (một ghi chú, toàn bộ notebook) và định dạng file.
  2. Frontend gửi `POST /api/export` với cấu hình export.
  3. Backend thu thập dữ liệu cần xuất từ SurrealDB.
  4. Chạy `privacy_scan()` trên toàn bộ nội dung sẽ xuất.
  5. Nếu phát hiện secret: dừng export, trả lỗi 403 với mô tả vị trí vi phạm (không tiết lộ nội dung).
  6. Nếu an toàn: serialize ra định dạng mục tiêu (Markdown/JSON), stream file về browser.
* **Luồng ngoại lệ:**
  * *Nội dung export quá lớn:* Backend phân trang hoặc nén file trước khi trả về.

---

## 4. Sơ đồ luồng dữ liệu (Data Flow Diagrams - DFD)

### 4.1. DFD Cấp 0 (Context Diagram - Sơ đồ ngữ cảnh)

Sơ đồ này xác định ranh giới hệ thống My Notebook cục bộ với các thực thể bên ngoài.

```mermaid
flowchart LR
    clipper[Web Clipper Client] -->|1. URL / HTML / API Token| sys((Hệ thống My Notebook Cục bộ))
    user[User - Browser Client] -->|2. Thao tác / Câu hỏi / File| sys
    sys -->|3. UI / Tóm tắt / Trích dẫn / Note| user
    sys -->|4. Text prompt / context| ollama[Local LLM / Ollama]
    ollama -->|5. Generated text / json| sys
```

---

### 4.2. DFD Cấp 1 (Sơ đồ phân rã chức năng)

Sơ đồ cấp 1 thể hiện luồng dữ liệu đi qua các tiến trình chính, các kho lưu trữ (SurrealDB) và các dịch vụ suy luận.

```mermaid
flowchart TD
    user([Người dùng / Web Clipper])
    db[(SurrealDB)]
    ollama([Local LLM / Ollama])

    subgraph Processes["Các Tiến trình Hệ thống"]
        P1["[1.0] Ingest & Xử lý Tài liệu"]
        P2["[2.0] Dựng Context Pack & Quét Bảo mật"]
        P3["[3.0] Hỏi đáp RAG & Hậu kiểm Trích dẫn"]
        P4["[4.0] Thực thi Recipe & Daily Digest"]
    end

    %% Luồng 1: Ingest
    user -->|Tài liệu / URL / Text| P1
    P1 -->|Text extraction / content_core| db
    P1 -->|Text chunks| ollama
    ollama -->|Embedding vectors| P1
    P1 -->|Embedding records| db

    %% Luồng 2: Context Pack & Privacy
    db -->|Source / Note data| P2
    user -->|Lựa chọn chứng cứ| P2
    P2 -->|Regex security scanning| db
    P2 -->|Context pack / Clean text| P3
    P2 -->|Context pack / Clean text| P4

    %% Luồng 3: Hỏi đáp RAG
    user -->|Câu hỏi| P3
    P3 -->|Query embedding| ollama
    ollama -->|Vector| P3
    P3 -->|Vector similarity search| db
    db -->|Matched chunks| P3
    P3 -->|Prompt| ollama
    ollama -->|Answer text| P3
    P3 -->|Citation extraction / optional validation| db
    P3 -->|Grounded Answer + Citations| user

    %% Luồng 4: Recipe & Digest
    user -->|Kích hoạt Recipe / Digest| P4
    P4 -->|System/Human prompts| ollama
    ollama -->|Insight / Note content| P4
    P4 -->|Output Note & RecipeRun trace| db
    P4 -->|Bản tin Digest / Kết quả chuyển đổi| user
```

---

## 5. Đặc tả luồng dữ liệu (Data Flow) chi tiết cho các luồng nghiệp vụ lõi

### 5.1. Luồng Hỏi đáp RAG và Hậu kiểm Trích dẫn (RAG & Citation Flow)

Quy trình này mô tả chi tiết đường đi của dữ liệu từ khi người dùng đặt câu hỏi đến khi nhận được câu trả lời được xác thực trích dẫn.

```mermaid
sequenceDiagram
    autonumber
    actor User as Người dùng
    participant API as FastAPI Router (api/routers/search.py)
    participant CB as ContextBuilder (my_notebook/utils)
    participant DB as SurrealDB (Vector / Relational)
    participant PS as PrivacyService (api/privacy_service.py)
    participant LLM as Local LLM (Ollama)
    participant VAL as Citation Validator (my_notebook/graphs)

    User->>API: Gửi câu hỏi (message, selected_ids)
    alt Có tài liệu chọn thủ công (selected_ids)
        API->>CB: Dựng context từ danh sách ID được chọn
        CB->>DB: Đọc nội dung Source/Note chi tiết
        DB-->>CB: Trả về văn bản thô
        CB-->>API: Trả về context thô + allowed_ids
    else Không chọn tài liệu (RAG tự động)
        API->>LLM: Gửi câu hỏi để tạo vector query nhúng
        LLM-->>API: Trả về vector nhúng
        API->>DB: fn::vector_search(query_vector, limit=10)
        DB-->>API: Trả về danh sách chunk khớp nhất + parent IDs
        API->>CB: Dựng context từ kết quả tìm kiếm vector
        CB-->>API: Trả về context thô + allowed_ids
    end

    API->>PS: check_privacy_gate(context)
    Note over PS: Quét Regex kiểm tra Secrets
    alt Phát hiện Secret nguy hiểm
        PS-->>API: Ném SecurityError
        API-->>User: Trả lỗi HTTP 403 Forbidden
    else An toàn / Đã che mờ nhạy cảm
        PS-->>API: Trả về context an toàn
    end

    API->>LLM: Gửi Prompt (context an toàn + câu hỏi + yêu cầu citation)
    LLM-->>API: Trả về câu trả lời thô có gắn nhãn citation (ví dụ: [source:id_1])
    
    API->>VAL: extract_citations(answer) [Planned: validate_citations]
    Note over VAL: Parse regex lấy các thẻ trích dẫn
    alt Planned Hardening
        VAL->>VAL: So sánh ID trích dẫn với allowed_ids để loại bỏ giả mạo
    end
    VAL-->>API: Trả về câu trả lời + danh sách trích dẫn đã trích xuất
    API-->>User: Hiển thị câu trả lời + link nguồn dẫn chứng
```

---

### 5.2. Luồng Nạp và Xử lý tài liệu nền (Document Ingestion & Background Embedding)

Quy trình xử lý bất đồng bộ để nạp tài liệu và tính toán vector nhúng tránh làm nghẽn luồng xử lý chính.

```mermaid
sequenceDiagram
    autonumber
    actor User as Người dùng / Clipper
    participant API as FastAPI Router (api/routers/sources.py)
    participant DB as SurrealDB (Dữ liệu quan hệ)
    participant W as Background Worker (surreal_commands)
    participant CC as content-core (Trích xuất văn bản)
    participant LLM as Local LLM (Ollama)

    User->>API: Upload File / Gửi URL trang web
    API->>DB: Lưu Source record (status='processing')
    API-->>User: Trả về source_id & Đánh dấu xử lý nền thành công (HTTP 202)
    
    Note over API, W: Kích hoạt job xử lý nền bất đồng bộ
    W->>CC: Gọi trích xuất text dựa trên loại file / URL
    CC-->>W: Trả về văn bản thô (full text)
    W->>DB: Cập nhật source.full_text
    
    W->>W: Chia nhỏ văn bản thành các Chunk (token-aware chunking)
    loop Với từng Chunk
        W->>LLM: Gửi Chunk text yêu cầu tính embedding vector
        LLM-->>W: Trả về vector nhúng (ví dụ: 1024-dim)
        W->>DB: Lưu bản ghi source_embedding (chunk_text, embedding_vector, source_id)
    end
    W->>DB: Cập nhật source.status = 'completed'
    Note over DB: Index vector và BM25 được tự động cập nhật
```

---

### 5.3. Luồng Thực thi Công thức AI (Recipe Run Flow)

Mô tả luồng đi của dữ liệu khi người dùng chạy công thức xử lý dữ liệu phức tạp dựa trên Gói ngữ cảnh.

```mermaid
sequenceDiagram
    autonumber
    actor User as Người dùng
    participant UI as Workspace UI (Next.js)
    participant API as FastAPI Router (api/routers/transformations.py)
    participant DB as SurrealDB
    participant PAG as Personal Agent Graph (LangGraph)
    participant TG as Transformation Graph (LangGraph)
    participant LLM as Local LLM (Ollama)

    User->>UI: Chọn Gói ngữ cảnh + Chọn Công thức -> Chạy Recipe
    UI->>API: POST /api/transformations/execute (context_pack_id, recipe_id)
    API->>DB: Tạo bản ghi RecipeRun (status='running')
    API-->>UI: Trả về recipe_run_id (bắt đầu polling)
    
    Note over API, PAG: Chạy đồ thị LangGraph nền (async)
    PAG->>DB: Đọc ContextPack (danh sách ID nguồn/ghi chú được chọn)
    DB-->>PAG: Trả về dữ liệu
    PAG->>PAG: Dựng ngữ cảnh thô & Quét bảo mật Privacy Gate
    alt Phát hiện vi phạm an toàn thông tin
        PAG->>DB: Cập nhật RecipeRun (status='failed', error_type='SecurityBlock')
    else Dữ liệu an toàn
        PAG->>TG: Khởi chạy đồ thị chuyển đổi nội dung
        TG->>LLM: Gọi prompt mô hình local với nội dung + công thức
        LLM-->>TG: Trả về nội dung chuyển đổi
        TG-->>PAG: Trả về kết quả
        PAG->>DB: Lưu kết quả thành Note mới (origin='recipe_run')
        PAG->>DB: Cập nhật RecipeRun (status='completed', output_note_id)
    end
    
    loop Polling (1 giây / lần)
        UI->>API: GET /api/transformations/jobs/{recipe_run_id}
        API->>DB: Đọc trạng thái RecipeRun
        DB-->>API: Trả về trạng thái (running / completed / failed)
        API-->>UI: Cập nhật trạng thái lên giao diện
    end
    UI->>UI: Hiển thị Ghi chú kết quả + Siêu dữ liệu vết (Trace metadata)
```

### 5.4. Sơ đồ Quan hệ Thực thể Đơn giản (Simple ERD)

Dưới đây là sơ đồ lược đồ dữ liệu cơ bản trong SurrealDB mô tả cách các thực thể chính liên kết với nhau:

```mermaid
erDiagram
    Notebook ||--o{ Source : "chứa"
    Notebook ||--o{ Note : "chứa"
    Notebook ||--o{ ContextPack : "nhóm ngữ cảnh"
    Source ||--o{ Source_Embedding : "có nhiều (chunks)"
    Source_Embedding ||--o{ Note : "được trích dẫn (citation)"
    Recipe_Run }o--|| Notebook : "chạy trên"
    Recipe_Run ||--o| Note : "sinh ra kết quả"
    ContextPack }o--|| Source : "tham chiếu"

    Notebook {
        string id PK
        string name
        datetime created_at
    }
    Source {
        string id PK
        string notebook_id FK
        string title
        string type
        string status
        datetime created_at
    }
    Source_Embedding {
        string id PK
        string source_id FK
        string text_chunk
        vector embedding
        int chunk_index
    }
    Note {
        string id PK
        string notebook_id FK
        string content
        array citations
        string trace_metadata
    }
    ContextPack {
        string id PK
        string name
        array source_ids
    }
    Recipe_Run {
        string id PK
        string status
        string result_note_id FK
    }
```

## 6. Ánh xạ từ Nghiệp vụ Use Case sang Thành phần Mã nguồn & Database

Bảng dưới đây mô tả cách các Use Case chính được ánh xạ trực tiếp tới các endpoint API, các module xử lý (services/graphs) và các bảng dữ liệu trong SurrealDB:

| Use Case | API Endpoint / Router | Xử lý nghiệp vụ (Service / Graph) | Bảng dữ liệu liên quan (SurrealDB) |
| --- | --- | --- | --- |
| **Ingest Source** (UC2) | `POST /api/sources`<br>`POST /api/clipper/ingest` | `source_graph`<br>`content-core` | `source`, `source_embedding` |
| **Context Pack Setup** (UC4) | `POST /api/notebooks/{notebook_id}/context` | `ContextBuilder`<br>`token_count()` | `source`, `note`, `context_pack` |
| **RAG Ask/Chat** (UC5) | `POST /api/search/ask`<br>`POST /api/chat/sessions/...` | `ask_graph`<br>`ContextBuilder` | `source`, `source_embedding`, `note` |
| **Recipe Run** (UC8) | `POST /api/transformations/execute` | `personal_agent_graph`<br>`transformation_graph` | `recipe_run`, `note` |
| **Daily Digest** (UC9) | `POST /api/digest/generate` | `digest_service.py`<br>`check_privacy_gate()` | `note`, `digest_log` |
| **Multi-Agent Run** | `POST /api/agent-workflows/runs` | `multi_agent_service.py`<br>`multi_agent_graph` | `agent_workflow_run`, `note` |
| **Privacy Gate Scan** (UC12) | (Nội bộ, gọi từ mọi workflow AI) | `check_privacy_gate()` (`api/privacy_service.py`) | (không ghi trực tiếp, chỉ chuyển trạng thái job) |
| **Safe Export** (UC13) | `POST /api/export` | `export_service.py`<br>`privacy_scan()` | `source`, `note` (read-only) |
| **Manage Credentials** (UC11) | `POST /api/credentials` | `credentials_service.py` (Fernet) | `credential` |

---

## 7. Các luồng xử lý lỗi vận hành thực tế (Real-world failure handling flows)

Do đặc thù hệ thống chạy cục bộ (local-first) trên máy cá nhân, hệ thống phải tự phục hồi hoặc báo lỗi rõ ràng đối với các lỗi tài nguyên thường gặp:

### 7.1. Lỗi Khởi động lại khi Job đang xử lý (FastAPI Backend Restart Recovery)
- **Vấn đề:** Máy tính của người dùng bị tắt hoặc backend bị restart đột ngột trong khi một Job nền (embedding/ingest) đang ở trạng thái `processing`.
- **Luồng xử lý lỗi:**
  1. Khi ứng dụng FastAPI khởi chạy (`run_api.py`), tiến trình khởi động chạy hàm quét startup (hiện đang được thực hiện trong `api/main.py` hoặc service khởi tạo liên quan).
  2. Truy vấn SurrealDB tìm tất cả các bản ghi có trạng thái `processing` trong bảng `source` hoặc `command_job`.
  3. Đối chiếu thời gian cập nhật gần nhất. Nếu quá 10 phút, đánh dấu status sang `failed` và ghi nhận `error_message = "Tiến trình bị gián đoạn do hệ thống restart"`.
  4. Trả quyền kiểm soát cho người dùng trên giao diện để họ có thể bấm "Retry" (thử lại) thủ công.

### 7.2. Lỗi Ollama suy luận quá lâu hoặc bị kẹt (Ollama Timeout / Connection Error)
- **Vấn đề:** Người dùng chạy mô hình local nặng trên phần cứng yếu dẫn đến thời gian suy luận (generation) vượt quá ngưỡng timeout của request HTTP.
- **Luồng xử lý lỗi:**
  1. LangChain model wrapper được cấu hình timeout mặc định (ví dụ: 60 - 90 giây).
  2. Khi đạt ngưỡng timeout mà Ollama không phản hồi, thư viện ném lỗi `TimeoutError`.
  3. Hàm bọc an toàn `enforce_model_call_policy()` bắt được lỗi này.
  4. Redact (làm sạch) stacktrace thô, trả về thông báo lỗi thân thiện: *"Yêu cầu bị quá tải thời gian. Vui lòng kiểm tra trạng thái Ollama hoặc thử lại với mô hình nhỏ hơn."*
  5. Giải phóng `asyncio.Lock` của kết nối cơ sở dữ liệu nếu có để tránh deadlock.

### 7.3. Lỗi vượt quá Cửa sổ Ngữ cảnh (Context Window Overflow)
- **Vấn đề:** Người dùng chọn quá nhiều tài liệu dài làm dữ liệu đầu vào cho prompt, vượt quá giới hạn token tối đa của mô hình (ví dụ: 8,192 tokens của Llama 3).
- **Luồng xử lý lỗi:**
  1. Trước khi gửi prompt sang mô hình, `ContextBuilder` thực hiện ước lượng số token của toàn bộ context.
  2. Nếu vượt quá `token_budget` đã cấu hình cho model hiện tại:
     * Tiến hành cắt bớt (truncation) các tài liệu có độ ưu tiên thấp theo thuật toán token-aware.
     * Gắn cảnh báo `warning = "Ngữ cảnh quá dài, một số tài liệu đã bị cắt bớt để vừa với mô hình"` vào metadata của câu trả lời.
  3. Nếu ngay cả câu hỏi và các tài liệu bắt buộc cũng vượt quá giới hạn, hệ thống chặn trước và ném lỗi `ValueError("Ngữ cảnh đầu vào vượt quá giới hạn cửa sổ ngữ cảnh")` thay vì gửi request lỗi tới Ollama để tiết kiệm tài nguyên.

---

## 8. Giới hạn và hướng phát triển (Limitations/Future Work)

- **Vector Search và Hybrid Search:** Use Case 6 hiện gọi `fn::vector_search` (cosine similarity) hoặc `fn::text_search` (BM25) độc lập tùy đường dẫn. Hướng hardening tiếp theo là kết hợp hai luồng thành Hybrid Search tự động bằng Reciprocal Rank Fusion (RRF).
- **Kiểm tra trích dẫn chưa đồng nhất:** Use Case 7 hiện bóc tách thẻ trích dẫn bằng regex để hiển thị trên UI. Strict citation validation mới được áp dụng trong một số graph như Multi-Agent; các đường RAG Ask/Chat vẫn cần được chuẩn hóa để kiểm tra citation ID theo tập context được phép.

---

## 9. Kết luận đặc tả thiết kế

Việc mô hình hóa hệ thống **My Notebook** theo các chuẩn Use Case và Sơ đồ luồng dữ liệu (DFD) làm nổi bật ba điểm cốt lõi trong kiến trúc:

1. **Ranh giới an toàn cục bộ rõ ràng:** Mọi luồng dữ liệu trước khi đi vào bộ suy luận AI (Local LLM / Ollama) đều bị chặn quét tự động bởi tiến trình `Privacy Gate Scan` (Use Case 12).
2. **Xử lý nền bất đồng bộ để bảo vệ tài nguyên:** Các tiến trình nặng như trích xuất văn bản, tính toán vector nhúng (Use Case 2) hoặc thực thi đa đại lý (Multi-Agent System) đều được chạy bất đồng bộ và kiểm tra tiến trình qua polling, giúp hệ thống không bị treo giao diện người dùng trên môi trường localhost.
3. **Tính liên kết và lưu vết dữ liệu (Data Traceability):** Luồng dữ liệu đi từ Nguồn thô -> Context Pack -> Trợ lý AI -> Ghi chú kết quả luôn giữ nguyên siêu dữ liệu trích dẫn và liên kết bản ghi trong cơ sở dữ liệu SurrealDB, giúp người dùng dễ dàng kiểm toán thông tin.
