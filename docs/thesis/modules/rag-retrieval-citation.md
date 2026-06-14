# Phân hệ RAG, truy xuất ngữ cảnh và trích dẫn

Tài liệu này đặc tả phân hệ **RAG (Retrieval-Augmented Generation)** của My Notebook theo hiện trạng codebase. Mục tiêu là mô tả đúng những gì đã triển khai, đồng thời chỉ ra các phần cần bổ sung để tăng độ tin cậy citation và khả năng chống ảo giác.

## 1. Vai trò của phân hệ RAG

RAG là lớp nối giữa kho tri thức cá nhân và mô hình AI local:

1. nhận câu hỏi của người dùng;
2. chọn hoặc truy xuất ngữ cảnh liên quan;
3. đưa ngữ cảnh vào prompt;
4. yêu cầu LLM trả lời dựa trên chứng cứ;
5. trích xuất citation để người dùng quay lại nguồn.

Trong My Notebook, RAG phục vụ hai bề mặt chính:

- hỏi đáp trong notebook (`api/routers/notebooks.py`);
- Ask Graph trong `my_notebook/graphs/ask.py`.

## 2. Luồng RAG hiện tại

```mermaid
flowchart TD
    A[Câu hỏi người dùng] --> B{Có chọn source/note?}
    B -->|Có| C[Dùng trực tiếp nội dung được chọn]
    B -->|Không| D[Thử vector_search]
    D --> E{Có kết quả?}
    E -->|Có| F[Dùng kết quả retrieval]
    E -->|Không| G[Fallback dữ liệu notebook]
    C --> H[Render prompt]
    F --> H
    G --> H
    H --> I[LLM local qua Ollama/model adapter]
    I --> J[Answer text]
    J --> K[Regex extraction citation tags]
    K --> L[Frontend hiển thị answer/citation]
```

### 2.1. Ưu tiên ngữ cảnh được chọn thủ công

Nếu người dùng tick chọn nguồn hoặc ghi chú, backend ưu tiên dùng các nội dung này. Đây là lựa chọn phù hợp với UX NotebookLM: người dùng thường muốn hỏi trên một tập chứng cứ cụ thể, không phải toàn bộ kho tri thức.

Ưu điểm:

- giảm nhiễu retrieval;
- dễ giải thích câu trả lời;
- tiết kiệm token;
- citation có ý nghĩa rõ hơn.

### 2.2. Vector search khi không chọn ngữ cảnh

Nếu người dùng không chọn nguồn/ghi chú, backend gọi `vector_search(payload.message, 10, True, True)` để tìm các nguồn/insight/note liên quan. Function SurrealDB `fn::vector_search` tính cosine similarity trên embedding đã lưu.

Điều kiện để nhánh này hoạt động tốt:

- nguồn đã được embedding;
- query embedding sinh được từ model local;
- dimension embedding query và chunk khớp nhau;
- bảng `source_embedding` có dữ liệu;
- lỗi retrieval được bắt và có fallback rõ ràng.

### 2.3. Fallback khi retrieval chưa sẵn sàng

Trong bản hiện tại, nếu vector search lỗi hoặc không trả về kết quả, API có fallback dùng dữ liệu notebook. Đây là lựa chọn thực dụng cho sản phẩm local đang phát triển, vì người dùng vẫn nhận được phản hồi thay vì lỗi trắng. Tuy nhiên, fallback này có thể làm context lớn hơn và citation kém chính xác hơn nếu notebook có nhiều tài liệu.

## 3. Tìm kiếm lai: hiện trạng và lộ trình

Migration đã có cả `fn::vector_search` và `fn::text_search`. Full-text search dùng index BM25, còn vector search dùng cosine similarity trên embedding.

Điểm cần phân biệt:

| Cơ chế | Trạng thái |
| --- | --- |
| Vector search | Đã có function và code gọi trong ask/chat. |
| Text search/BM25 | Đã có function và index ở migration. |
| Hybrid retrieval tự động trong một pipeline thống nhất | Chưa nên mô tả là hoàn thiện. |
| Reciprocal Rank Fusion (RRF) | Nên ghi là hướng nâng cấp, không phải hiện trạng đã triển khai đầy đủ. |

### 3.1. Vì sao cần hybrid retrieval

Vector search mạnh với câu hỏi ngữ nghĩa, nhưng có thể bỏ lỡ:

- mã lỗi;
- tên biến/hàm;
- số hiệu tài liệu;
- thuật ngữ hiếm;
- cụm từ nguyên văn.

Text search mạnh với keyword chính xác nhưng kém khi người dùng hỏi bằng cách diễn đạt khác. Hybrid retrieval kết hợp hai đường này sẽ phù hợp hơn cho tài liệu cá nhân.

### 3.2. Thiết kế RRF đề xuất

Khi bổ sung hybrid retrieval, có thể dùng RRF:

$$\text{RRF}(d) = \sum_{m \in M} \frac{1}{k + r_m(d)}$$

Trong đó `m` là từng phương pháp retrieval, `r_m(d)` là thứ hạng của tài liệu `d` trong danh sách của phương pháp đó, và `k` là hằng số làm mượt.

RRF nên được triển khai ở backend hoặc SurrealQL helper, sau đó ghi metric để so sánh với vector-only.

## 4. Quản lý context và token budget

`ContextBuilder` giúp gom nhiều nguồn/ghi chú thành context và cắt bớt theo token budget. Cơ chế này quan trọng vì local LLM có giới hạn tài nguyên rõ hơn cloud LLM.

Chính sách nên áp dụng:

- ưu tiên nguồn người dùng chọn trực tiếp;
- giới hạn số retrieval result;
- tránh đưa toàn bộ notebook vào prompt nếu retrieval đã đủ;
- cắt context theo token, không theo số dòng;
- ghi rõ trong UI khi câu trả lời chỉ dùng một phần tài liệu.

## 5. Trích dẫn: hiện trạng và yêu cầu hardening

### 5.1. Hiện trạng

Prompt yêu cầu LLM chèn citation tag như:

- `[source:...]`
- `[note:...]`

Backend/frontend có logic trích xuất các tag này để hiển thị citation cho người dùng. Cách này giúp UX có nguồn dẫn, nhưng vẫn phụ thuộc vào việc model tuân thủ prompt.

### 5.2. Rủi ro

Local LLM có thể:

- quên citation;
- gắn citation sai đoạn;
- bịa ID không nằm trong context;
- đổi định dạng citation;
- trích dẫn một source có thật nhưng không chứng minh cho câu vừa nói.

Vì vậy, prompt citation không đủ để gọi là citation integrity tuyệt đối.

### 5.3. Hậu kiểm citation cần bổ sung

Bản vận hành nên thêm validator:

1. Tạo `allowed_context_ids` từ source/note/chunk được đưa vào prompt.
2. Parse citation tags từ câu trả lời.
3. Loại citation không nằm trong `allowed_context_ids`.
4. Nếu câu trả lời có claim quan trọng nhưng không có citation, gắn cảnh báo “chưa có dẫn chứng”.
5. Trả về danh sách citation đã xác minh cho frontend, thay vì để frontend tin hoàn toàn vào output LLM.

Pseudo-flow:

```python
allowed_ids = {"source:abc", "note:def"}
answer = llm_response
citations = extract_citation_tags(answer)
valid = [cid for cid in citations if cid in allowed_ids]
```

## 6. Citation cho sách, video và YouTube

### 6.1. Sách/PDF

Với sách hoặc PDF, citation chỉ có `source:id` là chưa đủ. Người dùng cần biết trang hoặc chương. Chunk metadata nên lưu:

- `page_number`;
- `chapter_title`;
- `char_start`, `char_end`;
- `chunk_index`.

Frontend có thể hiển thị: `Tên sách, trang 18`.

### 6.2. Video/YouTube/audio

Với video, citation cần timestamp. Nếu transcript được chunk lại theo token, mỗi chunk nên giữ khoảng thời gian bao phủ hoặc danh sách segment gốc.

Ví dụ citation mong muốn:

```text
[source:youtube_01 @ 02:05-02:23]
```

Hoặc nếu chỉ biết chunk:

```text
[source:youtube_01#chunk_8]
```

Sau đó backend/frontend map `chunk_8` về `start_time_ms` và `end_time_ms` để mở đúng đoạn.

### 6.3. Mapping chunk dài về timestamp

Nếu một chunk gồm nhiều segment transcript, có hai cách:

| Cách | Ưu điểm | Hạn chế |
| --- | --- | --- |
| Dùng timestamp bao phủ toàn chunk | Dễ triển khai, luôn có vị trí phát lại. | Có thể mở đoạn hơi dài. |
| Lưu segment refs và chọn segment liên quan nhất | Citation chính xác hơn. | Cần thêm logic chấm điểm trong chunk. |

Bản đầu nên dùng timestamp bao phủ toàn chunk, sau đó nâng cấp sang segment-level citation nếu cần.

## 7. Chống ảo giác

RAG giảm ảo giác nhưng không loại bỏ hoàn toàn. Để tăng độ tin cậy, cần đánh giá riêng:

- tỷ lệ câu trả lời có claim không được context hỗ trợ;
- tỷ lệ câu trả lời nói “không tìm thấy trong tài liệu” khi context thiếu;
- tỷ lệ citation đúng nguồn;
- tỷ lệ model trả lời ngoài phạm vi notebook.

Prompt nên yêu cầu model:

- chỉ trả lời từ context;
- nói rõ khi không đủ dữ liệu;
- không tự suy diễn từ kiến thức chung nếu câu hỏi yêu cầu căn cứ tài liệu.

## 8. Chỉ số đánh giá

| Nhóm | Chỉ số |
| --- | --- |
| Retrieval | Hit Rate@K, MRR, latency, tỷ lệ fallback. |
| Citation | Citation precision, citation recall, invalid citation rate. |
| Generation | Faithfulness, answer relevance, refusal correctness khi thiếu dữ liệu. |
| Vận hành | tokens/second, thời gian phản hồi p50/p95, số lỗi OOM/timeout. |

## 9. Kết luận

Phân hệ RAG hiện đã có đường chạy thực tế: context được chọn thủ công, vector search, prompt local LLM và citation tag. Để đạt mức tin cậy của một sản phẩm công bố rộng, cần bổ sung hybrid retrieval có đo lường, hậu kiểm citation bắt buộc, metadata trang/timestamp cho nguồn đa phương tiện và bộ đánh giá 30-50 câu hỏi có đáp án chuẩn.
