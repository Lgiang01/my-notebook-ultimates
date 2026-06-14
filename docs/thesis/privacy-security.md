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

## 4. Provider gate và local-only execution

Cấu hình `allow_external_providers = False` là chốt chặn quan trọng. Model manager chỉ nên cho phép provider local như Ollama hoặc endpoint OpenAI-compatible nội bộ đã kiểm soát.

Rủi ro cần ghi rõ:

- `openai_compatible` có thể an toàn hoặc không tùy endpoint;
- nếu người dùng trỏ endpoint ra dịch vụ cloud, dữ liệu có thể rời máy;
- UI/installer nên cảnh báo rõ khi provider không phải localhost/LAN tin cậy.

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
