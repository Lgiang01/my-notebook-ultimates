# Danh sách tác vụ triển khai Giai đoạn P2: Daily Digest & Web Clipper

## Giai đoạn 1: Database & Backend Services [BackendDeveloper]
- [x] Tạo file migration `017_add_digest_logs.surrealql` định nghĩa bảng `digest_log`
- [x] Xây dựng `api/clipper_service.py` & `api/routers/clipper.py` (API `POST /api/clipper/ingest`)
- [x] Xây dựng `api/digest_service.py` & `api/routers/digest.py` (API `POST /api/digest/generate` và `GET /api/digest/latest`)
- [x] Cập nhật `api/main.py` để đăng ký các router mới và cấu hình CORS middleware
- [x] Tích hợp chốt chặn `check_privacy_gate` quét dữ liệu ngữ cảnh trong `api/digest_service.py`
- [x] Thêm xử lý lỗi `SecurityError` (ném ra khi bị chặn bảo mật) trong `api/digest_service.py`
- [x] Viết hàm `get_daily_summary` lấy thống kê hoạt động thật trong 24 giờ qua trong `api/digest_service.py`
- [x] Cập nhật error handling trong `api/routers/digest.py` (bắt `ValueError`, `SecurityError`, `ConfigurationError`)
- [x] Thêm router GET `/summary` trong `api/routers/digest.py`

## Giai đoạn 2: AI Engineering & Prompts [AIDeveloper]
- [x] Tạo thư mục `prompts/digest/` và các file `system.txt`, `human.txt`
- [x] Tích hợp chốt chặn Privacy Gate (hàm `redact_text_for_privacy`) vào luồng tạo Daily Digest

## Giai đoạn 3: Frontend Cockpit UI [FrontendDeveloper]
- [x] Tích hợp Widget "Morning Digest / Bản tin Sáng" trên trang chủ `/` (render digest note, hiển thị trạng thái và nút tạo mới)
- [x] Thiết lập giao diện cấu hình Web Clipper trong Settings `/settings` (hiển thị code Bookmarklet JavaScript và hướng dẫn kéo thả)
- [x] Sửa `fetchLatestDigest` trong `frontend/src/lib/api/digest.ts` để bỏ mock fallback
- [x] Sửa `generateNewDigest` trong `frontend/src/lib/api/digest.ts` để bỏ mock fallback và xử lý lỗi kết nối/mã lỗi API thật
- [x] Sửa `fetchDailySummary` trong `frontend/src/lib/api/digest.ts` để gọi API `/api/digest/summary` thật từ backend
- [x] Cập nhật UI dashboard `frontend/src/app/page.tsx` để xử lý chi tiết các trạng thái (chưa có digest, lỗi backend, lỗi bảo mật, đang tạo...)
- [x] Loại bỏ trễ 2s giả lập trên client-side trong `handleGenerateDigest` ở `frontend/src/app/page.tsx`

## Giai đoạn 4: Code Review & Testing [UnifiedReviewer]
- [x] Viết bộ test suite `tests/api/test_p2_features.py` để tự động hóa kiểm thử API Clipper và Digest
- [x] Review mã nguồn, kiểm tra import và sự thống nhất giữa backend/frontend/ai
- [x] Đảm bảo toàn bộ test suite chạy thành công (`pytest`)
- [x] Cập nhật/Bổ sung unit tests trong `tests/api/test_p2_features.py` kiểm thử các trường hợp digest mới và daily summary
- [x] Chạy targeted backend tests qua pytest
- [x] Kiểm tra build frontend (`cd frontend && npm run build`)

## Giai đoạn 5: Giám sát & Bàn giao [Antigravity]
- [x] Giám sát tiến độ của các subagent, giải quyết xung đột mã nguồn
- [x] Hướng dẫn kiểm thử thủ công và hoàn thiện tài liệu `walkthrough.md`
- [x] Cập nhật tài liệu luận văn tốt nghiệp trong `docs/thesis/` (`data-pipeline.md`, `model-workflow.md`, `privacy-security.md`)
- [x] Tạo mới tài liệu module `docs/thesis/modules/daily-digest.md`
- [x] Tạo walkthrough.md tổng kết các thay đổi
