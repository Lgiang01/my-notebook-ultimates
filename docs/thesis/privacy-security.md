# Quyền riêng tư và an toàn thông tin

Tài liệu này mô tả các lớp bảo vệ quyền riêng tư trong My Notebook. Vì hệ thống hướng tới dữ liệu cá nhân chạy cục bộ, mục tiêu bảo mật không chỉ là chống tấn công từ bên ngoài mà còn là giảm khả năng vô tình đưa dữ liệu nhạy cảm vào model, log hoặc file export.

## 1. Mô hình đe dọa

Các rủi ro chính:

1. Người khác trong cùng máy/mạng truy cập API local.
2. Web Clipper hoặc frontend gửi request không hợp lệ.
3. Dữ liệu có API key, password, token hoặc PII bị đưa vào prompt.
4. Người dùng vô tình cấu hình model/provider trỏ ra cloud.
5. File export chứa metadata AI trace hoặc secret.
6. Credential lưu trong database bị đọc trực tiếp.
7. Log lỗi chứa dữ liệu nhạy cảm.

Thiết kế bảo mật của dự án tập trung vào các biên: xác thực request, gate provider, privacy scan, encryption và safe export.

### 1.1. Xử lý lỗi Podcast và log

Podcast không ghi nguyên prompt, output mô hình, object model hoặc nội dung exception vào trạng thái episode. Khi sinh outline/transcript lỗi, `api/podcast_service.py` chỉ ghi ID, stage và loại exception ở server; record episode nhận thông báo allowlist theo stage cho UI. Đây là ranh giới cần thiết vì object provider hoặc lỗi SDK có thể chứa credential. Nếu API key từng xuất hiện trong terminal hay log, cần revoke/rotate tại provider và cập nhật `.env`; không coi việc che log về sau là thay thế cho rotation.

Gemini TTS là external provider: trước khi gửi transcript, service chạy `scan_text_for_privacy()` và từ chối dữ liệu có secret. Service gọi `provision_provider_keys("google")`, nên `ALLOW_EXTERNAL_PROVIDERS=true` vẫn là điều kiện bắt buộc; API key chỉ tồn tại ở backend. Tệp WAV sinh ra lưu cục bộ trong `data/podcasts/`, còn API chỉ trả filename thay vì đường dẫn local đầy đủ.

## 2. Xác thực và chống timing attack

Backend dùng token/password middleware để bảo vệ request. Với secret comparison, hệ thống sử dụng `hmac.compare_digest` thay vì toán tử so sánh chuỗi thông thường.

### 2.1. Vì sao không dùng so sánh chuỗi thường

So sánh chuỗi thường có thể dừng sớm ở ký tự đầu tiên khác nhau. Nếu kẻ tấn công gửi rất nhiều request và đo thời gian phản hồi, họ có thể suy đoán dần token hợp lệ.

### 2.2. `compare_digest`

`compare_digest` giảm rủi ro timing attack bằng cách tránh early-exit phụ thuộc vào nội dung chuỗi. Cách diễn đạt chính xác hơn là: thời gian so sánh không rò rỉ vị trí ký tự sai trong nội dung khi so sánh các chuỗi có độ dài phù hợp. Không nên mô tả đơn giản là phép toán `O(1)` tuyệt đối, vì chi phí vẫn phụ thuộc độ dài dữ liệu.

## 3. Privacy scanner

`privacy_scan.py` dùng các mẫu regex để phát hiện thông tin nhạy cảm như API key, credential, token, đường dẫn local hoặc dữ liệu định danh. Scanner phục vụ nhiều đường chạy:

- kiểm tra context trước khi gọi AI;
- kiểm tra export;
- redact lỗi/log ở một số service;
- hỗ trợ UI báo rủi ro privacy.

### 3.1. Regex và hiệu năng

Regex được dùng vì dễ mở rộng và giải thích. Tuy nhiên, không nên khẳng định toàn bộ regex Python luôn được tối ưu thành DFA và miễn nhiễm ReDoS. Điều đúng hơn là:

- chọn pattern đơn giản, có biên rõ;
- tránh nested quantifier nguy hiểm;
- biên dịch trước pattern nếu dùng lặp lại;
- giới hạn kích thước input khi cần;
- benchmark scanner trên tài liệu dài.

### 3.2. Hạn chế

Scanner có thể bỏ sót secret định dạng lạ hoặc báo động giả. Do đó privacy scan là một lớp phòng thủ, không phải bằng chứng tuyệt đối rằng dữ liệu an toàn.

## 4. Provider gate và kiểm soát External Provider (Google Gemini)

Cấu hình `ALLOW_EXTERNAL_PROVIDERS=false` trong `.env` là chốt chặn quan trọng nhất của triết lý Local-first. Đường provider external đã triển khai trong phạm vi này là Google Gemini và bị chặn mặc định.

### 4.1. Phân loại Provider Mode (`safety.py` và `key_provider.py`)

Hệ thống phân loại các AI Provider thành 3 nhóm thông qua `classify_provider_mode()` trong `my_notebook/ai/safety.py`:
- `local`: `ollama`, `local` (Chạy hoàn toàn trên máy cá nhân).
- `private-lan`: `lm_studio`, `openai_compatible` (Endpoint nội bộ hoặc mạng LAN).
- `external`: `google` (Google Gemini API), cùng các provider cloud khác khi chúng xuất hiện trong model registry.

Trong `my_notebook/ai/key_provider.py`, tập hợp `_EXTERNAL_PROVIDERS = frozenset({"google"})` quy định danh sách các provider bên ngoài.

### 4.2. Cơ chế Provider Gate hai lớp

Khi ứng dụng yêu cầu sử dụng mô hình hoặc API key từ provider external (như Google Gemini):
1. **Lớp Key Provider (`key_provider.py`)**: `get_api_key("google")` kiểm tra `allow_external_providers`. Nếu `False`, ném lỗi `ConfigurationError("Provider 'google' requires ALLOW_EXTERNAL_PROVIDERS=true in .env.")`.
2. **Lớp Model Manager (`models.py`)**: `ModelManager.get_model()` kiểm tra provider của mô hình. Nếu không thuộc nhóm local (`ollama`, `openai_compatible`) và `allow_external_providers` là `False`, hệ thống lập tức từ chối khởi tạo mô hình và trả về thông báo lỗi rõ ràng: `Cloud AI provider 'Google Gemini' is disabled by local privacy policy. Set ALLOW_EXTERNAL_PROVIDERS=true in .env to enable.`

### 4.3. Rủi ro và Lớp bảo vệ Privacy Gate kép khi dùng External Provider

- **Rủi ro Dữ liệu**: Khi bật `ALLOW_EXTERNAL_PROVIDERS=true` để dùng Google Gemini API, dữ liệu ngữ cảnh (context pack, prompt) sẽ rời khỏi máy local và gửi qua kết nối HTTPS tới máy chủ API của Google.
- **Privacy Gate Scan bắt buộc (`safety.py`)**: Ngay cả khi người dùng chủ động bật `ALLOW_EXTERNAL_PROVIDERS=true`, mọi nội dung văn bản trước khi gửi tới API bên ngoài đều phải đi qua `enforce_model_call_policy()`. Hàm này thực hiện `scan_text_for_privacy(text)` để quét các mẫu regex thông tin nhạy cảm (API keys, passwords, bearer tokens, private credentials).
- **Cơ chế Block tự động**: Nếu phát hiện thông tin nhạy cảm (`not scan["safe"]`), Privacy Gate chặn không cho gửi tới Google Gemini API với lý do `Privacy Gate blocked secrets from being sent to an external provider.` và trả trạng thái `REJECT_REVIEW_REQUIRED`.

### 4.4. Lưu trữ Credential an toàn và Kết nối Tunnel GPU

- **Mã hóa Fernet**: API Key như `GOOGLE_API_KEY` nếu lưu vào cơ sở dữ liệu SurrealDB (bảng `credential`) sẽ được mã hóa bằng thuật toán Fernet (`my_notebook/utils/encryption.py`), ngăn ngừa rò rỉ secret dưới dạng plaintext. Hệ thống fallback đọc `GOOGLE_API_KEY` hoặc `GEMINI_API_KEY` từ môi trường.
- **Giao diện Cấu hình (`frontend/src/app/(dashboard)/settings/page.tsx`)**: Frontend chỉ hiển thị trạng thái backend và hướng dẫn cấu hình `.env`; không nhận API key hoặc gọi Google trực tiếp từ trình duyệt. Điều này giữ credential và discovery trong biên backend có provider gate.
- **Kết nối Ngrok / Colab GPU (`COLAB_NGROK_URL`)**: Biến này chỉ được OCR service dùng cho endpoint Colab. Frontend gửi file về local API `/api/ocr/extract`; backend yêu cầu `ALLOW_EXTERNAL_PROVIDERS=true` trước khi chuyển tiếp file. Nó không phải endpoint Gemini hoặc cấu hình LLM OpenAI-compatible.

## 5. Mã hóa credential bằng Fernet

`my_notebook/utils/encryption.py` dùng Fernet để mã hóa dữ liệu nhạy cảm lưu trong database. Fernet cung cấp authenticated encryption dựa trên AES-CBC và HMAC-SHA256 theo thư viện `cryptography`.

### 5.1. Dẫn xuất khóa

Người dùng cấu hình `MY_NOTEBOOK_ENCRYPTION_KEY`. Code dẫn xuất khóa Fernet bằng SHA-256 rồi base64 URL-safe:

```text
fernet_key = base64_urlsafe(SHA-256(MY_NOTEBOOK_ENCRYPTION_KEY))
```

Nếu biến môi trường không tồn tại hoặc dùng giá trị placeholder yếu, hệ thống từ chối mã hóa/lưu credential.

### 5.2. Vai trò của IV ngẫu nhiên

Fernet tạo token mới mỗi lần mã hóa. Trong quá trình mã hóa AES-CBC, thư viện dùng **IV ngẫu nhiên** cho từng lần encrypt. Điều này có nghĩa:

```text
encrypt("secret-value") != encrypt("secret-value")
```

ngay cả khi plaintext và khóa giống nhau.

Lợi ích bảo mật:

- kẻ tấn công không thể nhìn database và biết hai credential có cùng plaintext chỉ vì ciphertext giống nhau;
- giảm rủi ro phân tích tần suất;
- hạn chế known-plaintext pattern trong các giá trị lặp;
- HMAC giúp phát hiện token bị sửa đổi.

Điểm cần lưu ý: IV không cần giữ bí mật, nhưng phải không lặp theo cách có thể dự đoán. Thư viện Fernet xử lý chi tiết này thay cho ứng dụng.

### 5.3. Rotation và backup

Vì khóa mã hóa nằm trong biến môi trường, vận hành cần có quy trình:

- backup `MY_NOTEBOOK_ENCRYPTION_KEY` an toàn;
- không commit `.env`;
- nếu lộ khóa, rotate và mã hóa lại credential;
- nếu mất khóa, credential đã mã hóa có thể không giải mã được.

## 6. Safe export

Export là đường dữ liệu dễ rò rỉ vì người dùng có thể chia sẻ file ra ngoài. Vì vậy export cần:

- scrub secret;
- tùy chọn loại bỏ AI trace;
- loại metadata nhạy cảm;
- báo lỗi rõ nếu dữ liệu chứa secret và policy không cho xuất;
- ghi log tối thiểu, không ghi nguyên văn dữ liệu nhạy cảm.

Exporter hydrate lại body đầy đủ của Note/Source chỉ trong backend trước khi scan. Nếu một record không còn truy cập được, nó bị bỏ qua, log chỉ có ID và loại lỗi, và số lượng được trả trong summary; không âm thầm biến một export thành metadata rỗng. Trace recipe/source chỉ được thêm khi `include_ai_trace=true`.

## 7. Bảo mật cho nguồn đa phương tiện

Khi bổ sung sách/video/audio, cần mở rộng privacy policy:

- transcript video/audio có thể chứa thông tin nhạy cảm như số điện thoại, địa chỉ, tài khoản;
- timestamp citation không nên lộ đường dẫn file local nếu export ra ngoài;
- OCR từ tài liệu scan có thể nhận diện sai, làm scanner bỏ sót;
- file media gốc cần chính sách lưu trữ/xóa rõ ràng.

## 8. Đánh đổi bảo mật và năng lực mô hình

| Lựa chọn | Lợi ích | Đánh đổi |
| --- | --- | --- |
| Local LLM | Dữ liệu không rời máy, không tốn phí token cloud. | Model nhỏ hơn, dễ sai schema/citation, chậm trên máy yếu. |
| External Cloud LLM (Google Gemini) | Tốc độ suy luận cao, window context lớn, chất lượng output cao. | Dữ liệu rời khỏi máy local; bắt buộc bật `ALLOW_EXTERNAL_PROVIDERS=true` và vượt qua Privacy Gate scan. |
| Privacy scan trước prompt | Giảm nguy cơ lộ secret vào model/log. | Có false positive/false negative. |
| Mã hóa credential | DB leak không đọc được credential trực tiếp. | Phải quản lý khóa cẩn thận. |
| Safe export | Giảm rủi ro chia sẻ nhầm dữ liệu nhạy cảm. | Có thể làm export chậm hơn hoặc chặn file người dùng muốn xuất. |

## 9. Hạng mục cần bổ sung

Trước khi công bố rộng:

- checklist rotate secrets khi `.env` từng bị chia sẻ;
- rate limit cho endpoint local nếu mở ra LAN;
- kiểm tra endpoint `openai_compatible` có phải local hay không;
- cơ chế audit log đã redacted;
- test privacy scanner trên bộ dữ liệu có secret thật/giả;
- cảnh báo rõ khi export có trace metadata.

## 10. Kết luận

My Notebook đã có nhiều lớp bảo vệ phù hợp với triết lý local-first: xác thực token, so sánh secret an toàn, provider gate, privacy scanner, mã hóa Fernet và safe export. Phần cần hoàn thiện là quy trình vận hành bảo mật: quản lý khóa, rotate secrets, benchmark scanner, kiểm soát endpoint model và chính sách export cho dữ liệu đa phương tiện.
