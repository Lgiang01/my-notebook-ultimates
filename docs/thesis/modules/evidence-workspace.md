# Phân hệ không gian làm việc chứng cứ

**Evidence Workspace** là giao diện làm việc chính của từng notebook. Phân hệ này kết nối các nguồn tài liệu, ghi chú, context pack, recipe, AI chat và export thành một workflow local-first có thể kiểm tra được.

## 1. Mục tiêu

Workspace giải quyết ba nhu cầu:

1. **Xem và chọn chứng cứ:** người dùng duyệt source/note thật từ SurrealDB và chọn tập bằng chứng muốn dùng.
2. **Chạy AI trên tập đã chọn:** tạo context pack, chạy recipe hoặc hỏi đáp trên nguồn/ghi chú.
3. **Truy vết và xuất dữ liệu:** hiển thị trace metadata và export dữ liệu sau khi qua privacy/safe export.

```text
Sources / Notes -> Evidence selection -> Context Pack -> Recipe/Ask -> Note/Answer -> Trace -> Export
```

## 2. Luồng dữ liệu

1. Người dùng mở route notebook trên frontend.
2. Frontend gọi API để lấy metadata notebook, danh sách source và note.
3. Nội dung lớn như `source.full_text` hoặc `note.content` không nhất thiết được tải ngay trong danh sách; frontend tải chi tiết khi người dùng mở item.
4. Người dùng chọn nhiều source/note để tạo context pack.
5. Backend lưu context pack và cấu hình provider mode.
6. Người dùng chạy recipe hoặc hỏi đáp.
7. Backend chạy workflow AI local, lưu output note hoặc trả answer.
8. Frontend hiển thị kết quả, citation nếu có và trace metadata.

## 3. Thành phần backend

### 3.1. Notebook router

`api/routers/notebooks.py` cung cấp các endpoint cho:

- danh sách notebook;
- chi tiết notebook;
- danh sách source/note theo notebook;
- tải chi tiết source/note;
- hỏi đáp/chat trong notebook.

Các endpoint chi tiết giúp frontend áp dụng lazy loading, tránh tải toàn bộ nội dung lớn ngay khi mở trang.

### 3.2. Context Pack

Context pack lưu tập chứng cứ được người dùng chọn. Đây là ranh giới dữ liệu quan trọng vì recipe hoặc personal agent không nên tự ý dùng toàn bộ notebook nếu người dùng chỉ muốn xử lý một phần.

### 3.3. Recipe Run

Recipe run là bản ghi trạng thái tác vụ AI. Khi workflow hoàn tất, output được lưu thành note, đồng thời trace metadata giúp người dùng biết kết quả được sinh từ recipe, context pack và provider nào.

### 3.4. Export và Privacy

Export service và privacy service đảm nhận việc quét/làm sạch dữ liệu trước khi xuất ra file. Đây là bước cần thiết vì note sinh bởi AI có thể chứa lại dữ liệu nhạy cảm từ nguồn gốc.

## 4. Giao diện ba cột

`Workspace3Cols.tsx` tổ chức màn hình theo ba vùng:

| Vùng | Vai trò |
| --- | --- |
| Cột trái | Danh sách source/note, checkbox chọn chứng cứ. |
| Cột giữa | Xem chi tiết source hoặc chỉnh/sửa note. |
| Cột phải | AI Copilot, Studio, recipe run, trace và export. |

Thiết kế này phù hợp với tác vụ tri thức vì người dùng luôn nhìn được: nguồn dữ liệu, nội dung chi tiết và hành động AI trên cùng một màn hình.

## 5. Lazy loading

Lazy loading giúp giảm tải:

- không truyền `full_text` dài trong danh sách ban đầu;
- chỉ tải nội dung khi người dùng mở item;
- giảm độ trễ khi notebook có nhiều nguồn;
- giảm nguy cơ hiển thị hoặc log quá nhiều dữ liệu nhạy cảm.

Điểm cần đảm bảo khi vận hành là xử lý race condition: nếu người dùng click nhiều item liên tiếp, UI phải hiển thị đúng item được chọn sau cùng.

## 6. Polling và WebSocket

### 6.1. Hiện trạng

Frontend kiểm tra trạng thái recipe run bằng **HTTP polling** định kỳ khoảng 1 giây, tối đa một số lần nhất định. Cách này xuất hiện trong workspace/studio khi chạy recipe hoặc tác vụ nền.

### 6.2. Vì sao polling 1 giây chấp nhận được trên localhost

Trong bối cảnh My Notebook là ứng dụng cá nhân chạy cục bộ, polling có nhiều lợi ích:

- request đi qua localhost nên độ trễ mạng gần như không đáng kể;
- số lượng người dùng đồng thời thường là một;
- trạng thái recipe không cần realtime từng mili-giây;
- dễ debug bằng DevTools và log backend;
- không phải duy trì connection lifecycle phức tạp;
- ít rủi ro hơn khi đóng/mở tab hoặc backend restart.

Với recipe chạy vài giây đến vài chục giây, polling 1 giây cho trải nghiệm đủ mượt mà mà không làm kiến trúc phức tạp.

### 6.3. Khi nào cần WebSocket hoặc Server-Sent Events

WebSocket/SSE nên được cân nhắc khi:

- có nhiều user đồng thời;
- muốn stream token trực tiếp từ LLM;
- job có nhiều progress event nhỏ;
- cần hủy/chỉnh job realtime;
- triển khai qua mạng nội bộ hoặc server dùng chung;
- polling tạo tải đáng kể lên backend.

### 6.4. Đánh đổi

| Tiêu chí | Polling HTTP | WebSocket/SSE |
| --- | --- | --- |
| Độ phức tạp | Thấp | Cao hơn |
| Debug | Dễ | Khó hơn |
| Phù hợp localhost cá nhân | Rất phù hợp | Có thể dư thừa |
| Realtime progress | Vừa đủ | Tốt |
| Streaming token | Không tối ưu | Phù hợp |
| Khôi phục sau restart | Đơn giản nếu trạng thái nằm trong DB | Cần quản lý reconnect |

Kết luận: polling 1 giây là lựa chọn hợp lý cho bản local-first hiện tại. WebSocket/SSE là hướng nâng cấp khi có streaming hoặc multi-user.

## 7. Trace metadata

Trace metadata giúp người dùng kiểm tra đầu ra AI:

- recipe nào đã chạy;
- context pack nào được dùng;
- provider mode là gì;
- input source/note gồm những ID nào;
- output note nào được tạo.

Đây là điểm quan trọng để biến AI từ “hộp đen” thành công cụ làm việc có thể kiểm toán.

## 8. Bảo mật trong workspace

Các biện pháp chính:

- dùng provider local mặc định;
- kiểm tra privacy trước khi chạy recipe;
- không tải full content khi chưa cần;
- hiển thị lỗi an toàn thay vì lỗi hệ thống thô;
- export đi qua bước scrub/redaction;
- trace nên lưu metadata vừa đủ, tránh sao chép toàn bộ nội dung nhạy cảm.

## 9. Hạng mục cần bổ sung

Trước khi công bố rộng:

- trạng thái job bền vững hơn để khôi phục sau backend restart;
- cancel/retry recipe run từ UI;
- resource queue để tránh nhiều tác vụ AI chạy cùng lúc;
- citation validation trước khi hiển thị badge;
- progress chi tiết hơn cho ingest/embedding dài;
- cân nhắc streaming nếu muốn hiển thị câu trả lời token-by-token.

## 10. Kết luận

Evidence Workspace là lớp UX gắn các module rời thành workflow dùng được: chọn chứng cứ, chạy AI, xem kết quả, kiểm tra trace và export. Với ứng dụng local cá nhân, polling 1 giây là đánh đổi hợp lý. Các nâng cấp realtime nên được triển khai sau khi đã có hàng đợi tài nguyên và trạng thái job ổn định.
