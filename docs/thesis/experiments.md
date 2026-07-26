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

## 3. Các Chỉ số Đánh giá Thực nghiệm (Evaluation Metrics)

Để đảm bảo tính khoa học và toàn diện của báo cáo khóa luận, quá trình đánh giá được chia thành các nhóm chỉ số định lượng cụ thể. Bảng dưới đây định nghĩa các metric sẽ được đo lường:

| Nhóm đánh giá | Chỉ số cần đo lường | Mục tiêu / Giải thích |
| --- | --- | --- |
| **Ingestion (Nạp liệu)** | Số file xử lý thành công; Thời gian extract; Tỷ lệ lỗi OCR/Parser | Đánh giá độ ổn định của pipeline đọc file và cào dữ liệu thô. |
| **Chunking (Cắt khúc)** | Số chunk/file; Token trung bình/chunk; Mức độ Overlap | Đo lường tính tối ưu của thuật toán Token-aware chunking. |
| **Retrieval (Truy xuất)** | Hit@K, MRR (Mean Reciprocal Rank), Precision@K | Đánh giá khả năng tìm đúng chunk chứa thông tin trả lời. |
| **RAG Answer (Trả lời)** | Faithfulness (Độ trung thực); Answer Relevance (Độ liên quan); Hallucination Rate (Tỷ lệ ảo giác) | Đo lường chất lượng câu trả lời của LLM so với chứng cứ và câu hỏi. |
| **Citation (Trích dẫn)** | Citation presence rate; Invalid citation rate | Đánh giá việc LLM có gắn thẻ nguồn không, và tỷ lệ thẻ bịa đặt/không khớp. |
| **Local Performance** | Latency p50/p95; Tokens/sec; RAM/VRAM sử dụng | Đo lường độ trễ và khả năng chịu tải trên cấu hình máy cá nhân. |
| **Workflow (Điều phối)** | Completion rate; Timeout rate; Schema parse success | Đánh giá độ ổn định của LangGraph và khả năng parse JSON của model. |
| **Privacy (Bảo mật)** | Số secret bị phát hiện; False positive / False negative | Đánh giá độ chính xác của lớp Privacy Gate trong việc chặn rò rỉ dữ liệu. |

### 3.1. Phân tích Rủi ro Fallback Retrieval

Khi đánh giá nhóm **Retrieval** và **RAG Answer**, hệ thống cần đặc biệt chú ý đến cơ chế **Fallback Retrieval**. Khi truy vấn vector trả về kết quả rỗng (do lỗi model hoặc không khớp ngưỡng), hệ thống có thể lùi về lấy các ghi chú/tài liệu gần nhất.
- **Lợi ích:** Giúp UX không bị "lỗi trắng", workflow tiếp tục chạy.
- **Rủi ro:** Làm tăng tỷ lệ *Hallucination* (do ngữ cảnh không liên quan bị nhồi vào prompt) và làm giảm *Citation precision*.
- **Hành động đo lường:** Cần log rõ tham số `retrieval_mode = vector | selected | fallback` để phân lập kết quả. Hệ thống cần hiển thị cảnh báo "retrieval fallback mode" trên UI để người dùng nhận biết chất lượng câu trả lời có thể bị giảm.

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
