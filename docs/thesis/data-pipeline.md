# Đường truyền dữ liệu

Tài liệu này mô tả đường truyền dữ liệu của **My Notebook** từ lúc người dùng nạp nội dung đến khi nội dung đó có thể được tìm kiếm, hỏi đáp, đưa vào recipe hoặc export. Nội dung phân biệt rõ giữa **hiện trạng triển khai** và **thiết kế cần bổ sung** cho các nguồn đa phương tiện.

## 1. Luồng tổng quan

```mermaid
flowchart TD
    A[File / Text / URL / Web Clipper] --> B[API hoặc Inbox Service]
    B --> C[Source / Inbox item]
    C --> D[source_graph]
    D --> E[content-core extraction]
    E --> F[Lưu source.full_text]
    F --> G[Embedding job]
    G --> H[Ollama embedding model]
    H --> I[(SurrealDB: source_embedding)]
    I --> J[fn::vector_search]
    F --> K[fn::text_search / BM25 indexes]
    J --> L[Ask, Chat, Recipe context]
    K --> L
    L --> M[LLM local]
    M --> N[Answer / Note / Digest / Export]
```

## 2. Hiện trạng ingestion

### 2.1. Nạp dữ liệu

Dữ liệu có thể đi vào hệ thống qua:

- giao diện frontend;
- Web Clipper/bookmarklet;
- API inbox/notebook;
- các workflow studio như digest, recipe hoặc podcast.

Ở tầng backend, dữ liệu được biểu diễn chủ yếu bằng `Source` và `Note`. Với tài liệu nguồn, hệ thống lưu thông tin như tiêu đề, URL/file path nếu có, nội dung trích xuất và trạng thái xử lý.

### 2.2. Trích xuất nội dung

Workflow `source_graph` gọi thư viện `content-core` để trích xuất văn bản. Kết quả được lưu vào `source.full_text`. Với nguồn URL/YouTube hoặc định dạng đặc biệt, khả năng trích xuất phụ thuộc vào adapter của `content-core` và cấu hình môi trường hiện tại.

Điểm cần ghi nhận trong luận văn: codebase đã có đường chạy ingestion và extraction, nhưng chưa nên mô tả là đã hỗ trợ hoàn chỉnh mọi loại PDF, sách scan, video, audio hoặc YouTube offline. Các nguồn đa phương tiện cần được đánh giá riêng bằng dữ liệu thật.

## 3. Chunking và embedding

### 3.1. Schema hiện tại

SurrealDB có bảng `source_embedding` với các trường chính:

- `source`: liên kết về bản ghi `source`;
- `order`: thứ tự chunk;
- `content`: nội dung chunk;
- `embedding`: vector số thực.

Các migration cũng định nghĩa index tìm kiếm toàn văn bản cho `source.full_text`, `source_embedding.content`, `source_insight.content`, `note.content` và các function `fn::text_search`, `fn::vector_search`.

### 3.2. Hạn chế của chunking theo từ/ký tự

Nếu chunking chỉ dựa vào số từ hoặc số ký tự, hệ thống dễ gặp ba lỗi:

1. **Vượt giới hạn embedding model:** một đoạn nhiều ký tự đặc biệt hoặc ngôn ngữ có tokenization phức tạp có thể vượt token limit dù số từ không lớn.
2. **Cắt sai ranh giới ngữ nghĩa:** ngắt giữa bảng, công thức, heading hoặc đoạn hội thoại làm giảm chất lượng retrieval.
3. **Tốn tài nguyên local:** chunk quá dài làm embedding chậm và tăng nguy cơ context gửi sang LLM vượt RAM/VRAM.

Vì vậy, hướng thiết kế đúng cho bản vận hành là **token-aware chunking**: đo kích thước chunk bằng tokenizer tương thích với model embedding đang dùng, không chỉ bằng word count/char count.

### 3.3. Đề xuất token-aware chunking

Pipeline chunking nên có các tham số:

| Tham số | Ý nghĩa |
| --- | --- |
| `embedding_model_id` | Model embedding đang dùng, ví dụ `nomic-embed-text` qua Ollama. |
| `max_chunk_tokens` | Số token tối đa theo tokenizer của embedding model. |
| `chunk_overlap_tokens` | Phần token overlap giữa hai chunk để tránh mất ngữ cảnh ở ranh giới. |
| `semantic_boundary` | Ưu tiên cắt theo heading, paragraph, sentence hoặc transcript segment. |
| `source_position` | Vị trí trong nguồn: trang, đoạn, offset ký tự hoặc timestamp. |

Ví dụ metadata mong muốn cho mỗi chunk:

```json
{
  "source": "source:abc",
  "order": 12,
  "content": "Nội dung đoạn...",
  "token_count": 384,
  "page_number": 18,
  "char_start": 10420,
  "char_end": 12890,
  "start_time_ms": null,
  "end_time_ms": null
}
```

Schema hiện tại chưa lưu đủ các trường vị trí này cho mọi nguồn, nên đây là hạng mục cần bổ sung nếu muốn citation quay lại đúng trang hoặc đúng timestamp.

## 4. Tìm kiếm vector và toàn văn bản

### 4.1. Vector search hiện tại

Function `fn::vector_search` tính độ tương đồng cosine giữa embedding của câu hỏi và embedding đã lưu trong `source_embedding`, `source_insight`, `note`. Đây là nền tảng cho truy xuất ngữ nghĩa.

Điểm cần kiểm chứng khi vận hành:

- model embedding đã được kéo về Ollama;
- dimension của query embedding khớp với embedding đã lưu;
- worker embedding đã chạy sau ingestion;
- số lượng chunk đủ nhỏ để truy vấn không gây trễ trên máy yếu;
- fallback rõ ràng khi chưa có embedding.

### 4.2. Text search hiện tại

Migration định nghĩa full-text search index dùng BM25 cho tiêu đề, nội dung nguồn, chunk, insight và note. Đây là đường bổ sung quan trọng cho các truy vấn chứa thuật ngữ chính xác như tên riêng, mã lỗi, số hiệu văn bản hoặc từ viết tắt.

### 4.3. Chưa nên khẳng định HNSW đã vận hành

Tài liệu trước đây mô tả HNSW như một cơ chế đã triển khai. Trong code hiện tại, migration chủ yếu thể hiện function cosine search và full-text index; chưa có bằng chứng đủ rõ để khẳng định hệ thống đang dùng HNSW production cho vector ANN. Vì vậy, HNSW nên được ghi là **hướng tối ưu sau**, không phải hiện trạng.

## 5. Hỗ trợ nguồn đa phương tiện

### 5.1. Sách và PDF dài

Với sách hoặc PDF dài, pipeline cần giữ metadata theo trang/chương để citation có giá trị thực tế. Nếu chỉ lưu `source.full_text` và chunk text, người dùng biết thông tin đến từ source nào nhưng khó quay lại đúng trang.

Metadata nên bổ sung:

- `page_number`;
- `chapter_title`;
- `section_heading`;
- `char_start`, `char_end`;
- `extraction_confidence` nếu tài liệu OCR/scan.

### 5.2. Video và YouTube

Với video/YouTube, đơn vị citation hữu ích nhất là timestamp. Pipeline nên lưu transcript theo segment:

```json
{
  "source": "source:youtube_01",
  "order": 8,
  "content": "Người nói giải thích kiến trúc local-first...",
  "start_time_ms": 125000,
  "end_time_ms": 143500,
  "speaker": "speaker_1",
  "media_url": "https://youtube.com/..."
}
```

Khi hỏi đáp, citation có thể hiển thị dạng `[source:youtube_01 @ 02:05-02:23]`, cho phép frontend mở đúng đoạn video hoặc transcript.

### 5.3. Audio và podcast

Với audio nội bộ, pipeline cần Speech-to-Text offline nếu muốn giữ đúng triết lý local-first. Khi STT tạo transcript, chunking không nên cắt ngang câu nói nếu segment gốc đã có timestamp. Cách tốt hơn là gom nhiều transcript segment thành chunk theo token budget, nhưng vẫn giữ danh sách timestamp con để map citation ngược.

Ví dụ:

```json
{
  "chunk_id": "source_embedding:xyz",
  "segment_refs": [
    {"start_time_ms": 10000, "end_time_ms": 18000},
    {"start_time_ms": 18000, "end_time_ms": 26000}
  ]
}
```

Cách này giải quyết câu hỏi “chunk dài thì timestamp trỏ về đâu”: citation có thể trỏ về khoảng thời gian bao phủ toàn chunk, hoặc chính xác hơn là segment con có nội dung liên quan nhất.

## 6. Đánh giá chất lượng pipeline

Trước khi công bố sản phẩm, cần đo pipeline bằng dữ liệu thật:

| Nhóm chỉ số | Ví dụ đo |
| --- | --- |
| Ingestion | giây/trang PDF, giây/phút audio, tỷ lệ nguồn trích xuất thành công. |
| Chunking | token trung bình/chunk, số chunk/source, tỷ lệ chunk vượt giới hạn. |
| Embedding | ms/chunk, chunks/phút, lỗi dimension mismatch. |
| Retrieval | vector search latency, text search latency, Hit Rate@K, MRR. |
| Citation | tỷ lệ citation trỏ đúng source/trang/timestamp. |

## 7. Kết luận

Đường truyền dữ liệu hiện tại đã có nền tảng để nạp, lưu, embedding và truy xuất tài liệu cá nhân. Phần cần viết lại trong luận văn là không mô tả pipeline như đã hoàn thiện toàn bộ multimodal, mà trình bày đúng hiện trạng: văn bản và nguồn web là đường chính; video/audio/sách dài cần bổ sung timestamp/page metadata, token-aware chunking và benchmark trước khi công bố là tính năng ổn định.
