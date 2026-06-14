# Đánh giá hệ thống

Chương này định nghĩa kế hoạch đánh giá thực nghiệm cho **My Notebook**. Không ghi kết quả benchmark nếu chưa chạy đo lường có log hoặc output tái lập. Mọi con số trong chương này là **chỉ số cần đo**, không phải kết quả đã đạt được.

## 1. Mục tiêu đánh giá

Đánh giá tập trung vào bốn câu hỏi:

1. Hệ thống có trả lời đúng dựa trên tài liệu cá nhân không?
2. Hệ thống có giảm ảo giác và biết từ chối khi tài liệu không đủ thông tin không?
3. Citation có trỏ đúng nguồn, trang hoặc timestamp không?
4. Hiệu năng local có đủ dùng trên cấu hình máy mục tiêu không?

## 2. Bộ dữ liệu vàng

### 2.1. Quy mô

Tạo bộ **30-50 câu hỏi vàng** từ chính dữ liệu người dùng kiểm soát:

- ghi chú cá nhân;
- tài liệu PDF/sách;
- bài viết web đã clip;
- transcript video/YouTube nếu có;
- ghi chú sinh bởi recipe/digest.

Mỗi câu hỏi phải có đáp án chuẩn và nguồn chứng minh.

### 2.2. Cấu trúc một test case

```json
{
  "id": "qa_001",
  "question": "Tài liệu A định nghĩa local-first như thế nào?",
  "expected_answer_points": [
    "Dữ liệu được lưu cục bộ",
    "AI mặc định chạy qua Ollama",
    "Provider cloud bị chặn nếu chưa opt-in"
  ],
  "required_sources": ["source:abc"],
  "required_pages": [3],
  "required_timestamps": null,
  "negative_claims": [
    "Không được nói rằng hệ thống luôn dùng cloud model"
  ],
  "scenario": "citation_accuracy"
}
```

### 2.3. Nhóm câu hỏi

| Nhóm | Số lượng gợi ý | Mục tiêu |
| --- | ---: | --- |
| Câu hỏi sự kiện trực tiếp | 10-15 | Kiểm tra retrieval và trích dẫn nguồn rõ ràng. |
| Câu hỏi tổng hợp nhiều nguồn | 8-12 | Kiểm tra khả năng kết hợp chứng cứ từ nhiều tài liệu. |
| Câu hỏi thiếu thông tin | 5-8 | Kiểm tra hệ thống có biết nói không đủ dữ liệu không. |
| Câu hỏi gây nhiễu/đánh lừa | 5-8 | Kiểm tra kháng ảo giác và không bịa citation. |
| Câu hỏi video/audio có timestamp | 3-7 | Kiểm tra mapping transcript -> chunk -> timestamp. |

## 3. Kịch bản đánh giá

### 3.1. Hallucination resistance

Mục tiêu: đo tỷ lệ câu trả lời chứa claim không có trong context.

Cách làm:

1. Chọn các câu hỏi mà tài liệu không chứa đáp án.
2. Yêu cầu hệ thống trả lời chỉ dựa trên tài liệu.
3. Chấm xem model có từ chối đúng hay tự bịa.

Chỉ số:

- `unsupported_claim_rate`;
- `correct_refusal_rate`;
- `over-answer_rate`.

### 3.2. Citation accuracy

Mục tiêu: kiểm tra citation có trỏ đúng nguồn chứng minh không.

Cách làm:

1. Với mỗi câu hỏi, xác định `required_sources`.
2. Chạy Ask/Chat.
3. Parse citation từ answer.
4. So sánh citation với ground truth.

Chỉ số:

- `citation_precision = citation đúng / tổng citation được sinh`;
- `citation_recall = nguồn bắt buộc được trích / tổng nguồn bắt buộc`;
- `invalid_citation_rate = citation không nằm trong context / tổng citation`;
- `page_or_timestamp_accuracy` nếu có metadata vị trí.

### 3.3. Retrieval quality

Mục tiêu: đo retrieval có lấy đúng chunk trước khi gọi LLM không.

Cách làm:

1. Tạo query embedding cho từng câu hỏi.
2. Gọi vector search/text search/hybrid nếu đã triển khai.
3. Kiểm tra chunk đúng có nằm trong top K không.

Chỉ số:

- Hit Rate@1, Hit Rate@5, Hit Rate@10;
- Mean Reciprocal Rank (MRR);
- vector search latency p50/p95;
- fallback rate khi retrieval lỗi hoặc rỗng.

### 3.4. Practical performance

Mục tiêu: đo hệ thống có đủ mượt trên máy local không.

Nhóm chỉ số cần đo:

| Nhóm | Chỉ số |
| --- | --- |
| Ingestion | giây/trang PDF, giây/MB text, tỷ lệ extraction thành công. |
| Embedding | ms/chunk, chunks/phút, lỗi dimension mismatch. |
| Retrieval | vector search ms, text search ms, top K latency. |
| Generation | tokens/second, time-to-first-token nếu có streaming, tổng thời gian answer. |
| Recipe | thời gian tạo context pack, thời gian run recipe, timeout rate. |
| Tài nguyên | RAM peak, VRAM peak, CPU utilization, số lần OOM/timeout. |

### 3.5. Privacy and security behavior

Mục tiêu: kiểm tra privacy gate có chặn đúng và export có làm sạch dữ liệu.

Test case nên bao gồm:

- API key giả giống thật;
- token thật đã được vô hiệu hóa nếu cần kiểm thử;
- password/path/email/phone;
- note bình thường không chứa secret;
- export có/không có AI trace.

Chỉ số:

- true positive/false positive của privacy scan;
- redaction correctness;
- số lỗi export bị chặn đúng;
- không ghi secret thô vào log.

## 4. Thiết lập môi trường đo

Mỗi lần benchmark cần ghi:

- hệ điều hành;
- CPU;
- RAM;
- GPU/VRAM nếu có;
- phiên bản Ollama;
- model LLM;
- model embedding;
- kích thước dataset;
- số lượng source/note/chunk;
- cấu hình token budget;
- commit hash của code.

Mẫu bảng:

| Trường | Giá trị |
| --- | --- |
| OS | TODO |
| CPU | TODO |
| RAM | TODO |
| GPU/VRAM | TODO |
| Ollama version | TODO |
| Chat model | TODO |
| Embedding model | TODO |
| Dataset size | TODO |
| Commit | TODO |

## 5. Quy trình chạy đánh giá

### 5.1. Chuẩn bị dữ liệu

1. Tạo notebook đánh giá riêng.
2. Import 5-10 nguồn có kiểm soát.
3. Chạy ingestion và embedding.
4. Ghi lại số source, note, chunk.
5. Tạo file golden dataset 30-50 câu hỏi.

### 5.2. Chạy RAG eval

1. Chạy từng câu hỏi qua API ask/chat.
2. Lưu answer, citations, latency và retrieval results nếu có.
3. Chấm tự động những phần có thể đo bằng ID.
4. Chấm thủ công faithfulness và answer completeness.

### 5.3. Chạy performance eval

1. Đo ingestion theo từng loại nguồn.
2. Đo embedding throughput.
3. Đo retrieval latency với top K khác nhau.
4. Đo generation tokens/second theo model.
5. Đo recipe run với context pack nhỏ/vừa/lớn.

### 5.4. Chạy stress eval nhẹ

Không cần stress test như hệ thống cloud, nhưng cần kiểm tra local bottleneck:

- 2 request ask liên tiếp;
- ask trong lúc embedding;
- recipe trong lúc digest;
- notebook có nhiều nguồn dài;
- model lớn gần giới hạn VRAM.

Mục tiêu là phát hiện OOM, timeout hoặc UI polling kéo dài bất thường.

## 6. Bảng kết quả cần điền

### 6.1. Chất lượng RAG

| Metric | Kết quả | Ghi chú |
| --- | ---: | --- |
| Hit Rate@5 | TODO | Chưa đo |
| MRR | TODO | Chưa đo |
| Citation precision | TODO | Chưa đo |
| Citation recall | TODO | Chưa đo |
| Invalid citation rate | TODO | Chưa đo |
| Correct refusal rate | TODO | Chưa đo |

### 6.2. Hiệu năng local

| Metric | Kết quả | Ghi chú |
| --- | ---: | --- |
| Ingestion sec/page | TODO | Chưa đo |
| Embedding ms/chunk | TODO | Chưa đo |
| Vector search p50/p95 | TODO | Chưa đo |
| Generation tokens/sec | TODO | Chưa đo |
| Recipe run p50/p95 | TODO | Chưa đo |
| RAM/VRAM peak | TODO | Chưa đo |

### 6.3. Privacy

| Metric | Kết quả | Ghi chú |
| --- | ---: | --- |
| Secret detection recall | TODO | Chưa đo |
| False positive rate | TODO | Chưa đo |
| Export redaction correctness | TODO | Chưa đo |
| Provider gate bypass attempts blocked | TODO | Chưa đo |

## 7. Tiêu chí đạt cho bản công bố

Một bản phát hành cho user non-tech nên đạt tối thiểu:

- không có secret mẫu trong repo hoặc `.env` phát hành;
- ingestion tài liệu phổ biến chạy ổn định;
- ask/chat không lỗi trắng khi thiếu embedding;
- citation invalid được lọc hoặc cảnh báo;
- recipe run có timeout, retry/cancel hoặc trạng thái thất bại rõ ràng;
- installer/launcher giảm số lệnh người dùng phải chạy;
- tài liệu vận hành nêu rõ cấu hình phần cứng tối thiểu;
- có ít nhất một bộ golden dataset nhỏ để kiểm tra regression.

## 8. Kết luận

Chương đánh giá không nên chỉ liệt kê test unit. Với một hệ thống kiểu NotebookLM offline, phần quan trọng là đo chất lượng truy xuất, độ trung thực câu trả lời, độ chính xác citation và hiệu năng local trên phần cứng thật. Bộ golden dataset 30-50 câu hỏi là bước tối thiểu để biến đánh giá từ cảm tính thành có thể lặp lại.
