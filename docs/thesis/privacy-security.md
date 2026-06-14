# Chính Sách Bảo Mật Và Các Biện Pháp Kiểm Soát An Toàn Thông Tin (Privacy & Security)

Tài liệu này trình bày chi tiết các cơ chế chốt chặn bảo mật dữ liệu, kiểm soát truy cập và che mờ thông tin nhạy cảm đã được triển khai thực tế trong mã nguồn của dự án **My Notebook**.

---

## 1. Triết lý Local-First và Khóa Cứng Nhà Cung Cấp Ngoài

Nhằm ngăn chặn triệt để nguy cơ dữ liệu cá nhân bị rò rỉ lên các dịch vụ đám mây công cộng hoặc Cloud AI của bên thứ ba ngoài ý muốn, My Notebook áp dụng mô hình bảo vệ biên nghiêm ngặt:

### 1.1. Khóa cứng cấu hình `allow_external_providers`
Trong file cấu hình hệ thống `my_notebook/config.py` (dòng 89), thuộc tính `allow_external_providers` được gán cứng giá trị `False`:
```python
@dataclass(frozen=True)
class Settings:
    ...
    allow_external_providers: bool
    ...
    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> "Settings":
        ...
        return cls(
            ...
            allow_external_providers=False,
            ...
        )
```
Việc cấu hình tĩnh giá trị `False` ngăn cản hoàn toàn việc tải và sử dụng các khóa API ngoại vi (chẳng hạn như OpenAI, Anthropic, Google Gemini) từ môi trường chạy, ép buộc toàn bộ hệ thống phải sử dụng các mô hình ngôn ngữ chạy cục bộ qua Ollama hoặc hạ tầng mạng nội bộ an toàn.

### 1.2. Ràng buộc bảo mật mạng nội bộ
- **Địa chỉ mặc định:** Hệ thống mặc định lắng nghe tại địa chỉ cục bộ `127.0.0.1` (`API_HOST`).
- **Cơ chế cưỡng chế mật khẩu:** Phương thức `security_errors()` trong lớp `Settings` kiểm tra nếu ứng dụng được cấu hình chạy trên giao diện mạng công cộng hoặc LAN (không thuộc tập hợp `LOCAL_HOSTS`), hệ thống yêu cầu bắt buộc phải định nghĩa biến môi trường `MY_NOTEBOOK_PASSWORD`. Nếu thiếu mật khẩu, ứng dụng FastAPI sẽ từ chối khởi động trong quá trình chạy lifespan (trong `api/main.py`) nhằm loại bỏ lỗ hổng phơi nhiễm API công khai không xác thực.

---

## 2. Xác Thực Clipper Token và Cấu Hình CORS Middleware An Toàn

Hệ thống cung cấp một API thu thập dữ liệu nhanh từ trình duyệt (Web Clipper), đòi hỏi cơ chế xác thực riêng biệt và cấu hình chia sẻ tài nguyên nguồn gốc chéo (CORS) an toàn để tránh bị khai thác.

### 2.1. Xác thực Clipper Token chống tấn công Timing Attack
- **Cơ chế sinh Token:** Khi hệ thống khởi chạy, nếu biến môi trường `MY_NOTEBOOK_CLIPPER_TOKEN` chưa được thiết lập, hàm khởi tạo cấu hình sẽ tự động sinh ngẫu nhiên một mã xác thực dài 32 ký tự dạng hệ thập lục phân thông qua mô-đun an toàn bảo mật của Python: `secrets.token_hex(32)`.
- **Bảo vệ Endpoint Clipper:** Trong file `api/auth.py`, endpoint `/api/clipper/ingest` được bảo vệ bằng cách chấp nhận hoặc mật khẩu quản trị chính hoặc Clipper Token riêng biệt.
- **So sánh thời gian không đổi (Constant-Time Comparison):** Để ngăn chặn kiểu tấn công phân tích thời gian phản hồi (Timing Attack), mã nguồn sử dụng hàm `compare_digest` từ thư viện mã hóa `hmac`:
```python
if request.url.path == "/api/clipper/ingest":
    if not (
        compare_digest(credentials, self.settings.password)
        or compare_digest(credentials, self.settings.clipper_token)
    ):
        return JSONResponse(
            status_code=401,
            content={"detail": "Invalid password or clipper token"},
            headers={"WWW-Authenticate": "Bearer"},
        )
```

### 2.2. CORS Middleware an toàn tuyệt đối với Wildcard
Khi tích hợp CORS Middleware để cho phép ứng dụng frontend truy cập API, nếu danh sách nguồn gốc cho phép (`CORS_ORIGINS`) chứa ký tự đại diện `*` (Wildcard), mã nguồn FastAPI trong `api/main.py` sẽ thực thi chốt chặn tự động chuyển thuộc tính `allow_credentials` thành `False`:
```python
allow_credentials = True
if "*" in active_settings.cors_origins:
    allow_credentials = False

app.add_middleware(
    CORSMiddleware,
    allow_origins=active_settings.cors_origins,
    allow_credentials=allow_credentials,
    allow_methods=["*"],
    allow_headers=["*"],
)
```
Quy định này ngăn cấm trình duyệt tự động đính kèm Cookie hoặc Token ủy quyền trong các yêu cầu chéo nguồn gốc khi cấu hình hệ thống ở trạng thái mở rộng, phòng ngừa triệt để các cuộc tấn công giả mạo yêu cầu chéo trang (CSRF).

---

## 3. Bộ Quét và Che Mờ Thông Tin Nhạy Cảm (Privacy Gate Scanner)

Hệ thống tích hợp sẵn mô-đun quét thông tin nhạy cảm tĩnh tại `my_notebook/utils/privacy_scan.py` trước khi bất kỳ khối văn bản nào được chuyển làm dữ liệu đầu vào (Context) cho mô hình AI hoặc xuất bản ra tệp tin.

### 3.1. Nhận diện 12 loại chữ ký nhạy cảm (Secrets) bằng biểu thức chính quy (Regex)
Hệ thống sử dụng danh sách mẫu regex biên dịch trước (pre-compiled) để quét và phát hiện các mẫu khóa bí mật phổ biến bao gồm:

| STT | Loại chữ ký nhạy cảm | Mẫu Regex nhận dạng | Mức độ nghiêm trọng |
|:---:|:---|:---|:---:|
| 1 | OpenAI API Key | `sk-[a-zA-Z0-9]{48}` | Cao (High) |
| 2 | Google API Key | `AIzaSy[a-zA-Z0-9-_]{33}` | Cao (High) |
| 3 | Anthropic API Key | `sk-ant-[a-zA-Z0-9-_]{80,120}` | Cao (High) |
| 4 | GitHub PAT | `\bgh[pousr]_[a-zA-Z0-9]{36,255}\b` | Cao (High) |
| 5 | AWS Access Key ID | `\b(?:AKIA\|ASCA\|ASIA...)[A-Z0-9]{16}\b` | Cao (High) |
| 6 | AWS Secret Access Key | `\b[A-Za-z0-9/+=]{40}\b` | Cao (High) |
| 7 | JWT Token | Chuỗi token JSON Web dạng `eyJ...` | Cao (High) |
| 8 | PEM Private Key | Cấu trúc khối mã khóa riêng PEM đầy đủ | Cao (High) |
| 9 | Generic Token/Key | Mẫu gán `token=[a-zA-Z0-9-_]{16,64}` | Cao (High) |
| 10 | Private Key Block | Tiêu đề khối khóa riêng tư `-----BEGIN ... KEY-----` | Cao (High) |
| 11 | Unix Local Path | Đường dẫn hệ điều hành Unix `/home/`, `/usr/`... | Trung bình (Medium) |
| 12 | Windows Local Path | Đường dẫn Windows như `C:\Users\`, `D:\Program Files`... | Trung bình (Medium) |

### 3.2. Quét phép gán thông tin mật (Credential Assignment)
Bên cạnh 12 loại chữ ký trên, hệ thống sử dụng regex gán biến `COMPILED_ASSIGNMENT_SCAN_REGEX` để dò các dòng lệnh chứa từ khóa như `password`, `passwd`, `api_key`, `secret`, `auth_token` đi liền sau là các dấu gán (`:` hoặc `=`) và giá trị đi kèm, giúp ngăn chặn lập trình viên hoặc người dùng lưu trữ mật khẩu tĩnh trong tài liệu nguồn.

### 3.3. Cơ chế che mờ (Redaction)
Khi chạy qua `redact_text_for_privacy(text)`, các chuỗi ký tự khớp mẫu sẽ tự động được thay bằng định dạng chuỗi chuẩn hóa như `[REDACTED_OPENAI_API_KEY]`, `[REDACTED_AWS_SECRET_ACCESS_KEY]`, hoặc `[REDACTED_CREDENTIAL]`.
Cơ chế này được gọi tự động ở tầng Agent Graph (`ask.py`, `chat.py`, `source_chat.py`) để làm sạch toàn bộ ngữ cảnh truyền vào mô hình LLM.

### 3.4. Áp dụng Privacy Gate cho Daily Digest và AI Recipe (Context Pack)
* **Trạng thái:** *Đã triển khai hoàn thiện*.
* Trước khi văn bản ngữ cảnh (bao gồm toàn bộ nội dung của các tài liệu nguồn và ghi chú trong Daily Digest hoặc Context Pack) được định dạng thành prompt gửi tới LLM, hệ thống bắt buộc phải chạy qua hàm kiểm duyệt `check_privacy_gate()`.
* Chốt chặn này đảm bảo:
  1. Nếu phát hiện bất kỳ secret/credential nhạy cảm nào trong context, request sẽ bị chặn đứng (Block) và ném ngoại lệ `SecurityError` thay vì chỉ che mờ (redact) đơn thuần.
  2. Ngăn cản việc chuyển dữ liệu sang chế độ `external` nếu chưa được cấp phép (hoặc nếu `allow_external_providers = False`).
  3. Ghi lại báo cáo `PrivacyReport` chi tiết lưu trữ lịch sử kiểm duyệt bảo mật và gán với `action_id` (ví dụ: `recipe_run_id` hoặc `digest_id`).


---

## 4. Cơ chế Xuất Dữ liệu An toàn (Safe Export)

Khi người dùng thực hiện trích xuất nội dung notebook hoặc gói ngữ cảnh (Context Pack) sang định dạng Markdown, JSON, hoặc tệp nén ZIP, hệ thống cưỡng chế các biện pháp an toàn sau:

### 4.1. Tự động kiểm duyệt ở Backend (`api/export_service.py`)
Trong hàm `perform_export`, biến tham số `scan_before_export` mặc định luôn bật (`True`).
```python
async def perform_export(
    ...,
    scan_before_export: bool = True,
) -> Dict[str, Any]:
    ...
    # Quét bảo mật cho từng ghi chú
    for note in notes:
        content = note.content or ""
        if scan_before_export:
            scan_res = scan_text_for_privacy(content)
            if not scan_res["safe"]:
                warnings.extend(scan_res["warnings"])
                content = redact_text_for_privacy(content)
```
Nếu phát hiện dấu hiệu vi phạm bảo mật, hệ thống sẽ tự động chuyển trạng thái xuất thành `WARNING`, ghi nhận cảnh báo chi tiết vào báo cáo xuất bản và áp dụng hàm che mờ nội dung nhạy cảm trước khi ghi dữ liệu ra đĩa cứng.

### 4.2. Khóa cứng hộp kiểm trên giao diện Frontend (`ExportScanner.tsx`)
Tại ứng dụng Next.js, ở khối lựa chọn bảo mật khi xuất dữ liệu, hộp kiểm `cleanMetadata` (Scrub Metadata - Lọc bỏ dữ liệu nhạy cảm) được thiết lập cố định ở trạng thái kích hoạt (`checked={true}`) và đặt thuộc tính `readOnly` đi kèm lớp `cursor-not-allowed` để ngăn chặn bất kỳ nỗ lực vô hiệu hóa tính năng này của người dùng thông thường:
```tsx
<input
  type="checkbox"
  id="cleanMetadata"
  checked={true}
  readOnly
  className="mt-0.5 rounded text-accent focus:ring-accent h-4 w-4 cursor-not-allowed opacity-70"
/>
```

---

## 5. Mã hóa Dữ liệu Lưu trữ ở Cấp độ Trường (Field-level Storage Encryption)

Để bảo mật thông tin các tài khoản liên kết (Credentials) được lưu dưới cơ sở dữ liệu SurrealDB, hệ thống cung cấp công cụ mã hóa đối xứng tại `my_notebook/utils/encryption.py`:
- **Thuật toán áp dụng:** Giải thuật **Fernet** thuộc thư viện `cryptography`, sử dụng tiêu chuẩn mật mã **AES-128-CBC** kết hợp với mã xác thực tin nhắn **HMAC-SHA256**.
- **Sinh khóa dẫn xuất (Key Derivation):** Khóa Fernet 32-byte được sinh bằng cách băm chuỗi khóa người dùng cung cấp (`MY_NOTEBOOK_ENCRYPTION_KEY`) qua hàm băm bảo mật **SHA-256** và mã hóa Base64 URL-safe.
- **Chặn sử dụng khóa mặc định:** Nếu khóa mã hóa được cấu hình giống với danh sách khóa giữ chỗ yếu (`PLACEHOLDER_SECRETS` như `change-me`, `changeme`), hệ thống sẽ lập tức ném ra lỗi ngoại lệ `ValueError` và chặn việc ghi nhận thông tin credentials để bảo vệ người dùng khỏi việc dùng khóa yếu.

---

## 6. Trạng thái Triển khai Bảo mật thực tế

| Biện pháp kiểm soát | Trạng thái triển khai | Tệp tin mã nguồn kiểm chứng |
|:---|:---:|:---|
| Khóa cứng `allow_external_providers = False` | **Đã triển khai** | [config.py](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/config.py) |
| Ràng buộc an toàn IP Host & Password | **Đã triển khai** | [config.py](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/config.py) |
| Xác thực Clipper với `compare_digest` | **Đã triển khai** | [auth.py](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/api/auth.py) |
| Chặn Credentials trên CORS Wildcard | **Đã triển khai** | [main.py](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/api/main.py) |
| Bộ quét & Che mờ 12 loại Secrets nhạy cảm | **Đã triển khai** | [privacy_scan.py](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/utils/privacy_scan.py) |
| Tự động che mờ trước khi gửi dữ liệu lên LLM | **Đã triển khai** | [ask.py](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/graphs/ask.py), [chat.py](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/graphs/chat.py) |
| Khóa cứng Scrub Metadata khi xuất dữ liệu (UI) | **Đã triển khai** | [ExportScanner.tsx](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/frontend/src/components/ExportScanner.tsx) |
| Quét rà soát nhạy cảm ở dịch vụ xuất dữ liệu | **Đã triển khai** | [export_service.py](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/api/export_service.py) |
| Mã hóa thực thể cơ sở dữ liệu với Fernet | **Đã triển khai** | [encryption.py](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/utils/encryption.py) |
| Chốt chặn bảo mật (Privacy Gate) cho Daily Digest | **Đã triển khai** | [digest_service.py](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/api/digest_service.py) |
| Chốt chặn bảo mật (Privacy Gate) cho Context Pack & Recipe | **Đã triển khai** | [recipe_service.py](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/api/recipe_service.py) |


