# Phân hệ Không gian làm việc Chứng cứ (Evidence Workspace Module)

Tài liệu này đặc tả chi tiết thiết kế, kiến trúc và hiện thực hóa của phân hệ **Evidence Workspace v1** trong dự án **My Notebook**. Phân hệ này giải quyết bài toán cốt lộ: Kết nối các cấu phần Inbox, Web Clipper, Daily Digest, Recipe, Context Pack và Export thành một luồng công việc (workflow) tri thức hoàn chỉnh, local-first và private-by-default.

---

## 1. Giới thiệu (Overview)

Phân hệ **Evidence Workspace** cung cấp giao diện làm việc chính cho người dùng để quản lý một Sổ tay (Notebook) cụ thể. Tại đây, người dùng có thể xem danh sách tài liệu nguồn thật, ghi chú thật từ SurrealDB, thực hiện lựa chọn tập bằng chứng (Evidence Set) để đóng gói thành một Gói ngữ cảnh thật (`ContextPack`), sau đó chạy các công thức xử lý AI (`Recipe`) và xuất bản dữ liệu an toàn (`Export`) qua chốt chặn bảo mật (`Privacy Gate`).

```
[Sources / Notes thật] ──> [Đóng gói Context Pack] ──> [Chạy Recipe AI thật] ──> [Sinh Note Insight] ──> [Safe Export]
```

---

## 2. Kiến trúc và Luồng Dữ liệu (Architecture & Data Flow)

Quy trình xử lý đi qua các bước cụ thể từ frontend đến backend như sau:

1. **Lọc dữ liệu Sổ tay thật:** Khi người dùng truy cập route `/notebooks/[id]`, frontend tải thông tin chi tiết notebook cùng danh sách tài liệu nguồn và ghi chú liên kết thật từ cơ sở dữ liệu (thông qua API `/api/notebooks/{notebook_id}`).
2. **Lựa chọn Chứng cứ & Tải trễ (Lazy Loading):** Để tối ưu hóa hiệu năng truyền tải và bảo mật dữ liệu, danh sách ban đầu không chứa trường văn bản thô cực lớn (`full_text` của sources hoặc `content` của notes). Khi người dùng nhấn xem một phần tử cụ thể, frontend thực hiện yêu cầu tải trễ (lazy load) nội dung chi tiết.
3. **Đóng gói Context Pack thật:** Người dùng tick chọn nhiều nguồn/ghi chú qua các checkbox và bấm tạo Context Pack. Hệ thống gửi yêu cầu tạo một thực thể `ContextPack` lưu trong SurrealDB, lưu giữ vết liên kết và cấu hình bảo mật được phép (`provider_allowed_modes`).
4. **Thực thi Recipe AI & Polling:** Khi người dùng chọn công thức AI (nhu Tóm tắt, Trích xuất Q&A) và kích hoạt thực thi:
   - Hệ thống quét bảo mật toàn bộ dữ liệu gộp của Context Pack qua chốt chặn `check_privacy_gate()`. Nếu phát hiện khóa bí mật (API Keys/Credentials) và mô hình được yêu cầu gửi lên Cloud, hệ thống sẽ từ chối thực hiện và ném lỗi `SecurityError`.
   - Backend kích hoạt đồ thị LangGraph `personal_agent_graph` để xử lý.
   - Frontend thực hiện truy vấn trạng thái Recipe Run (`getRecipeRun`) theo cơ chế Polling định kỳ mỗi 1 giây cho đến khi hoàn thành hoặc thất bại.
5. **Chèn và Đồng bộ Insight mới:** Note kết quả được sinh ra (loại `insight`) tự động đính kèm liên kết nguồn (`linked_source_ids`) và liên kết lượt chạy (`linked_recipe_run_id`), chèn trực tiếp vào notebook và đồng bộ giao diện hiển thị mà không cần reload trang.

---

## 3. Đặc tả API Backend (API Specification)

Phân hệ sử dụng các API router chuyên trách:

### 3.1. Notebook Router (`api/routers/notebooks.py`)
* **`GET /api/notebooks`**:
  * Trả về danh sách tất cả các sổ tay thật có trong hệ thống, sắp xếp theo thời gian cập nhật giảm dần, kèm theo counts (`source_count`, `note_count`).
* **`GET /api/notebooks/{notebook_id}`**:
  * Trả về chi tiết siêu dữ liệu của một sổ tay chỉ định. Trả về HTTP 404 nếu không tìm thấy ID.
* **`GET /api/notebooks/{notebook_id}/sources`**:
  * Trả về danh sách tài liệu nguồn liên kết với sổ tay qua quan hệ `reference`. Loại bỏ trường `full_text` để tối ưu hiệu năng.
* **`GET /api/notebooks/{notebook_id}/notes`**:
  * Trả về danh sách ghi chú liên kết với sổ tay qua quan hệ `artifact`. Loại bỏ trường `content` để tối ưu hiệu năng.
* **`GET /api/notebooks/sources/{source_id}`**:
  * Tải trễ nội dung đầy đủ (`full_text`) của một tài liệu nguồn chỉ định.
* **`GET /api/notebooks/notes/{note_id}`**:
  * Tải trễ nội dung đầy đủ (`content`) của một ghi chú chỉ định.

### 3.2. Context Pack Router (`api/routers/context_packs.py`)
* **`POST /api/context-packs`**:
  * Tiếp nhận danh sách `source_ids`, `note_ids`, và tên để tạo một gói ngữ cảnh mới. Trả về ID gói và tổng số tokens ước tính.
* **`GET /api/context-packs/{context_pack_id}`**:
  * Lấy chi tiết thông tin gói ngữ cảnh bao gồm danh sách nguồn/ghi chú đã chọn và cấu hình bảo mật được phép.

### 3.3. Recipe Router (`api/routers/recipes.py`)
* **`POST /api/recipes/{recipe_id}/runs`**:
  * Chạy công thức biến đổi trên một gói ngữ cảnh đã đóng gói. Liên kết note kết quả với notebook chỉ định.
* **`GET /api/recipes/runs/{run_id}`**:
  * Trả về trạng thái xử lý của công thức (`pending`, `running`, `completed`, `failed`).
* **`GET /api/recipes/notes/{note_id}`**:
  * Truy xuất nội dung note do AI sinh ra sau khi chạy công thức hoàn thành.

### 3.4. Export Router (`api/routers/exports.py`)
* **`POST /api/exports`**:
  * Tiếp nhận yêu cầu xuất bản dữ liệu cho Sổ tay. Thực hiện quét sạch các khóa bí mật và thông tin nhạy cảm trước khi ghi tệp Markdown hoặc tạo tệp nén.

---

## 4. Tích hợp Giao diện người dùng (Frontend Integration)

Giao diện chi tiết Notebook sử dụng cấu trúc hiển thị 3 cột tối ưu (`Workspace3Cols.tsx`):

1. **Cột 1 (Danh sách điều hướng):**
   - Hỗ trợ chuyển đổi nhanh giữa hai tab "Nguồn" và "Ghi chú".
   - Bổ sung ô checkbox bên trái mỗi phần tử cho phép người dùng chọn nhiều phần tử để tạo bằng chứng (Evidence Set).
2. **Cột 2 (Vùng xem chi tiết & Soạn thảo):**
   - Khi click vào tài liệu/ghi chú, thực hiện gọi API tải trễ và hiển thị nội dung thô (hoặc khu soạn thảo ghi chú).
3. **Cột 3 (Trình điều khiển thông minh):**
   - Cung cấp hai tab con: **AI Copilot** (Chat giả lập cục bộ) và **Studio & Export** (Tác vụ workflow tri thức).
   - Tab **Studio & Export** cho phép:
     - Đóng gói các tài liệu/ghi chú đã tick chọn ở cột 1 thành một Context Pack thật.
     - Lựa chọn Recipe AI và kích hoạt chạy Recipe thật trên Context Pack đó. Hiển thị thanh tiến trình loading và cập nhật trạng thái polling.
     - Hiển thị **Trace Metadata** chi tiết ngay sau khi AI hoàn tất (Run ID, Recipe ID, Provider Mode, Context Pack ID, Số lượng chứng cứ đầu vào).
     - Cho phép chọn định dạng (Markdown, JSON, Obsidian) và nhấn **Export** để xuất bản dữ liệu an toàn cục bộ.

---

## 5. Đánh giá kiểm thử (Verification)

Tính năng Evidence Workspace v1 được bảo vệ bằng các lớp kiểm thử tự động:

- **Tệp unit tests mới:** [test_notebooks.py](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/tests/api/test_notebooks.py)
- **Nội dung kiểm thử:**
  - `test_get_notebooks()`: Kiểm thử danh sách sổ tay có số lượng nguồn/ghi chú đính kèm chính xác.
  - `test_get_notebook_detail_success()` & `test_get_notebook_detail_not_found()`: Kiểm thử xem chi tiết sổ tay và xử lý lỗi HTTP 404 cho định dạng không tồn tại.
  - `test_get_notebook_sources()` & `test_get_notebook_notes()`: Đảm bảo lấy danh sách nguồn và ghi chú thật đúng liên kết đồ thị.
  - `test_get_source_detail_success()` & `test_get_note_detail_success()`: Đảm bảo tải trễ lấy nội dung văn bản đầy đủ chính xác.
- **Chạy kiểm thử:**
  ```bash
  uv run pytest tests/api/test_notebooks.py -v
  ```
  *Kết quả: Toàn bộ 7/7 bài kiểm thử đều vượt qua (PASSED) với thời gian thực thi tối ưu.*

---

## 6. Chính sách Bảo mật áp dụng (Security & Privacy Safeguards)

- **Local-only execution:** Không sử dụng các mô hình đám mây nếu chưa có cấu hình opt-in rõ ràng (mặc định `allow_external_providers = False`).
- **Chốt chặn Privacy Gate:** Toàn bộ văn bản gộp trong Context Pack bắt buộc đi qua hàm kiểm duyệt nhạy cảm regex để ngăn chặn rò rỉ khóa bí mật và Unix/Windows local path ra môi trường mạng.
- **Lọc sạch dữ liệu xuất bản:** Tệp xuất bản (`Export`) luôn được quét rà soát và lọc bỏ siêu dữ liệu AI nhạy cảm nếu cờ `include_ai_trace` được cấu hình là `False`.
- **An toàn chống Spinner vô hạn:** Khi API backend xảy ra lỗi hoặc bị chặn bởi chính sách bảo mật, giao diện frontend hiển thị thông báo lỗi trực quan từ backend, không gây đơ giao diện hoặc chạy vòng lặp tải vô hạn.
