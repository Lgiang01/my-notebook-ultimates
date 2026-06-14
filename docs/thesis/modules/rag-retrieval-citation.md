# Phân hệ RAG, Truy xuất Ngữ cảnh và Trích dẫn (RAG Retrieval & Citation Module)

Tài liệu này đặc tả phân hệ **RAG (Retrieval-Augmented Generation)** của dự án **My Notebook**. Phân hệ này giúp trợ lý AI trả lời câu hỏi dựa trên tài liệu nguồn, ghi chú, insight và kết quả tìm kiếm vector được lưu trong SurrealDB, đồng thời giữ nguyên triết lý **local-first** và **private-by-default**.

---

## 1. Mục tiêu (Objective)

- Cho phép người dùng hỏi đáp trên tri thức cá nhân mà không cần gửi dữ liệu riêng tư ra ngoài mặc định.
- Kết hợp dữ liệu đã chọn thủ công với truy xuất tự động qua vector search.
- Duy trì trích dẫn nguồn bằng ID thật của bản ghi (`source:*`, `note:*`, `insight:*`) để câu trả lời có thể kiểm chứng.
- Kiểm soát kích thước ngữ cảnh bằng token budget và ưu tiên loại dữ liệu.
- Tách prompt khỏi mã nguồn Python để dễ kiểm thử, chỉnh sửa và diễn giải trong luận văn.

---

## 2. Các tệp tin liên quan (Related Files)

- **API Notebook RAG:** [notebooks.py](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/api/routers/notebooks.py) - triển khai `POST /api/notebooks/{notebook_id}/chat` và `POST /api/notebooks/{notebook_id}/ask`.
- **Ask Graph:** [ask.py](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/graphs/ask.py) - đồ thị LangGraph tách câu hỏi thành nhiều truy vấn, truy xuất vector và tổng hợp câu trả lời.
- **Chat Graph:** [chat.py](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/graphs/chat.py) - hội thoại theo notebook với SQLite checkpointer.
- **Source Chat Graph:** [source_chat.py](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/graphs/source_chat.py) - hỏi đáp theo một tài liệu nguồn và các insight liên quan.
- **Context Builder:** [context_builder.py](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/utils/context_builder.py) - gom nguồn, ghi chú, insight, loại trùng, ưu tiên và cắt theo token budget.
- **Domain Search:** [notebook.py](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/domain/notebook.py) - cung cấp `text_search()` và `vector_search()`.
- **Vector Search Migrations:** [005_vector_search_opt.surrealql](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/database/migrations/005_vector_search_opt.surrealql), [010_vector_search_opt_2.surrealql](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/database/migrations/010_vector_search_opt_2.surrealql), [011_add_source_indexes.surrealql](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/database/migrations/011_add_source_indexes.surrealql).
- **Prompt Templates:** `prompts/ask/entry.jinja`, `prompts/ask/query_process.jinja`, `prompts/ask/final_answer.jinja`, `prompts/chat/system.jinja`, `prompts/source_chat/system.jinja`.

---

## 3. Dữ liệu Đầu vào (Input)

- Câu hỏi của người dùng (`message` hoặc `question`).
- ID notebook hiện hành (`notebook_id`).
- Danh sách nguồn/ghi chú được chọn thủ công:
  - `selected_sources` hoặc `selected_source_ids`.
  - `selected_notes` hoặc `selected_note_ids`.
- Nội dung đã vector hóa từ:
  - `source.full_text`.
  - `source_embedding.content`.
  - `source_insight.content`.
  - `note.content`.
- Cấu hình mô hình mặc định từ `model_manager.get_defaults()`.
- Tùy chọn `session_id` cho luồng chat có bộ nhớ hội thoại.

---

## 4. Các bước Xử lý (Processing Steps)

### 4.1. Luồng Ask API theo Notebook

```mermaid
flowchart TD
    A[POST /api/notebooks/:id/ask] --> B[Kiểm tra notebook tồn tại]
    B --> C{Người dùng chọn source/note?}
    C -->|Có| D[Nạp full_text/content theo ID được chọn]
    C -->|Không| E[vector_search theo câu hỏi]
    E --> F{Có kết quả vector?}
    F -->|Có| G[Nạp bản ghi nguồn/ghi chú từ ID kết quả]
    F -->|Không| H[Fallback sang toàn bộ source/note của notebook]
    D --> I[Ghép context_text]
    G --> I
    H --> I
    I --> J[Render system prompt có yêu cầu citation]
    J --> K[provision_langchain_model default chat]
    K --> L[LLM trả lời cùng ID nguồn]
    L --> M[Trích xuất citations xuất hiện trong câu trả lời]
```

Endpoint `ask_notebook()` ưu tiên dữ liệu được người dùng chọn. Nếu không có lựa chọn thủ công, endpoint thử `vector_search(payload.message, 10, True, True)`. Nếu vector search không trả về dữ liệu, hệ thống fallback sang toàn bộ nguồn và ghi chú của notebook để tránh trả lời rỗng khi dữ liệu chưa được embed đầy đủ.

### 4.2. Luồng Ask Graph dạng chiến lược

```mermaid
flowchart TD
    A[question] --> B[ask/entry.jinja]
    B --> C[LLM sinh Strategy JSON]
    C --> D{Danh sách searches <= 5}
    D --> E1[Send provide_answer term 1]
    D --> E2[Send provide_answer term n]
    E1 --> F1[vector_search]
    E2 --> F2[vector_search]
    F1 --> G1[ask/query_process.jinja với ids thật]
    F2 --> G2[ask/query_process.jinja với ids thật]
    G1 --> H[Tổng hợp answers]
    G2 --> H
    H --> I[ask/final_answer.jinja]
    I --> J[final_answer có citations]
```

Đồ thị [ask.py](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/graphs/ask.py) dùng `PydanticOutputParser(Strategy)` để ép mô hình sinh chiến lược truy vấn có cấu trúc. Mỗi truy vấn con được gửi qua `Send("provide_answer", ...)`, cho phép LangGraph xử lý nhiều nhánh tìm kiếm song song. Ở từng nhánh, hệ thống lấy `ids = [r["id"] for r in results]` và truyền trực tiếp vào prompt `ask/query_process.jinja`; prompt yêu cầu mô hình chỉ trích dẫn các ID nằm trong kết quả truy xuất.

### 4.3. Luồng Chat có bộ nhớ

`chat_notebook()` xây dựng context từ các nguồn/ghi chú được chọn rồi gọi [chat.py](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/graphs/chat.py). Graph này dùng `SqliteSaver` với `LANGGRAPH_CHECKPOINT_FILE`, vì vậy mỗi `session_id` có thể duy trì lịch sử hội thoại riêng thông qua `thread_id` của LangGraph.

### 4.4. Luồng Source Chat

[source_chat.py](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/graphs/source_chat.py) dùng `ContextBuilder(source_id=..., include_insights=True, include_notes=False, max_tokens=50000)` để dựng context tập trung quanh một tài liệu nguồn. Luồng này trả về thêm `context_indicators`, gồm các ID nguồn và insight đã đưa vào prompt.

---

## 5. Cơ chế Truy xuất (Retrieval Design)

### 5.1. Vector Search

Hàm `vector_search()` trong domain notebook tạo embedding cho câu hỏi rồi gọi hàm SurrealQL `fn::vector_search`. Các migration vector search hiện gom dữ liệu từ nhiều bảng:

- `source_embedding`: đoạn nội dung đã chunk/embed từ tài liệu nguồn.
- `source_insight`: insight sinh ra từ các transformation trên source.
- `note`: ghi chú người dùng hoặc ghi chú AI có embedding.

Kết quả trả về gồm ID bản ghi, tiêu đề, điểm tương đồng (`similarity`) và các đoạn khớp (`matches`). Migration `010_vector_search_opt_2.surrealql` bổ sung kiểm tra `embedding != none` và độ dài embedding để tránh so sánh vector lỗi.

### 5.2. Full-text Search

Hàm `text_search()` cũng tồn tại trong domain và migration, bao phủ `source.title`, `source.full_text`, `source_embedding.content`, `source_insight.content`, `note.title` và `note.content`. Tại thời điểm tài liệu này, endpoint `ask_notebook()` đang ưu tiên vector search; full-text search là năng lực nền để mở rộng hybrid retrieval.

### 5.3. Context Builder

`ContextBuilder` quản lý các phần tử ngữ cảnh theo kiểu:

- `source`: trọng số mặc định 100.
- `insight`: trọng số mặc định 75.
- `note`: trọng số mặc định 50.

Sau khi thêm dữ liệu, builder loại trùng ID, sắp xếp theo priority và cắt bỏ các phần tử thấp ưu tiên nếu tổng token vượt `max_tokens`. Đây là lớp nền cho `source_chat.py` và `personal_agent.py`.

---

## 6. Mô hình / Thư viện sử dụng (Models / Libraries)

- **LangGraph:** điều phối graph hỏi đáp, chat và source chat.
- **LangChain Core:** định nghĩa `SystemMessage`, `HumanMessage`, gọi `ainvoke`.
- **ai-prompter + Jinja:** render prompt từ template độc lập với mã Python.
- **PydanticOutputParser:** ép đầu ra chiến lược tìm kiếm trong `ask.py` về schema `Strategy`.
- **SurrealDB / SurrealQL:** lưu dữ liệu đồ thị, embedding và hàm truy xuất.
- **Ollama hoặc OpenAI-compatible local/private endpoint:** mô hình chat và embedding thông qua `ModelManager` và `provision_langchain_model`.

---

## 7. Dữ liệu Đầu ra (Output)

- Câu trả lời dạng văn bản theo ngôn ngữ câu hỏi của người dùng.
- Danh sách citations được trích từ nội dung câu trả lời:
  - Chat endpoint dùng regex để bắt `[source:*]`, `[note:*]`, `[insight:*]`.
  - Ask endpoint so khớp các ID context xuất hiện trong câu trả lời.
- `session_id` cho hội thoại notebook.
- Với source chat, graph trả thêm `source`, `insights`, `context` và `context_indicators`.

---

## 8. Chính sách Bảo mật và Quyền riêng tư

- Các graph `ask.py`, `chat.py` và `source_chat.py` kiểm tra provider mode. Nếu phát hiện provider external, prompt/payload được quét bằng `scan_text_for_privacy()` và che mờ bằng `redact_text_for_privacy()` trước khi gửi.
- Lớp `ModelManager` hiện chặn các provider cloud không thuộc `ollama` hoặc `openai_compatible`, phù hợp với chính sách local-first.
- Prompt chat và ask yêu cầu không bịa ID nguồn. Tuy nhiên, việc ép citations vẫn phụ thuộc vào tuân thủ của mô hình, nên backend tiếp tục hậu xử lý danh sách ID xuất hiện trong câu trả lời.

---

## 9. Quan hệ với các Phân hệ khác (Pipeline Connections)

- Nhận dữ liệu từ pipeline nhập liệu và vector hóa tài liệu nguồn.
- Đọc insight sinh bởi `source_graph` và các transformation.
- Cấp ngữ cảnh cho Evidence Workspace, Chat, Ask và Source Chat.
- Dùng chung cấu hình mô hình từ `my_notebook/ai`.
- Chia sẻ ranh giới bảo mật với `privacy-security.md` và Privacy Gate.

---

## 10. Trạng thái Triển khai & Nhận xét (Implementation Status & Evaluation)

- **Trạng thái:** Đã triển khai ở backend cho notebook chat/ask, source chat và ask graph; hybrid retrieval đầy đủ vẫn ở mức mở rộng vì endpoint hiện ưu tiên vector search.
- **Hành vi quan sát từ mã nguồn:**
  - `POST /api/notebooks/{notebook_id}/chat` có kiểm tra notebook, dựng context từ selection, dùng LangGraph checkpoint và trả citations.
  - `POST /api/notebooks/{notebook_id}/ask` có ba tầng ngữ cảnh: selection, vector search, fallback toàn notebook.
  - `ask.py` có orchestration nhiều bước: lập chiến lược, truy xuất song song, trả lời từng nhánh và tổng hợp cuối.
  - `ContextBuilder` đã có cơ chế priority/token budget để tránh prompt quá lớn.
- **Kiểm thử liên quan:** `tests/api/test_notebooks.py` có test cho notebook chat/ask API. Tài liệu này không khẳng định frontend đã tiêu thụ đầy đủ mọi biến thể graph nếu chưa kiểm chứng trực tiếp giao diện.

---

## 11. Hạn chế và Cải tiến tiếp theo (Limitations & Future Improvements)

- Cần hợp nhất rõ ràng hơn giữa endpoint `ask_notebook()` và LangGraph `ask.py` để tránh tồn tại hai chiến lược RAG song song.
- Cần bổ sung hybrid retrieval thực sự ở endpoint, kết hợp điểm full-text và vector thay vì chỉ fallback theo từng tầng.
- Cần thêm bước xác thực citations ở backend: chỉ chấp nhận citation nằm trong tập ID context đã cấp cho mô hình.
- Cần test tích hợp với SurrealDB thật cho `fn::vector_search` và `fn::text_search`.
- Cần đo chất lượng câu trả lời bằng bộ câu hỏi chuẩn: độ chính xác, độ phủ citation, hallucination rate và thời gian phản hồi.

---

## 12. Diễn giải sẵn cho Luận văn (Thesis-ready Explanation)

Phân hệ RAG của My Notebook được thiết kế như một lớp truy vấn tri thức cá nhân. Thay vì để mô hình ngôn ngữ trả lời hoàn toàn từ tham số đã học, hệ thống đưa vào prompt các tài liệu, ghi chú và insight có liên quan được truy xuất từ cơ sở dữ liệu cục bộ. Cơ chế này giúp câu trả lời bám sát dữ liệu thật của người dùng, có thể dẫn nguồn bằng ID bản ghi và vẫn giữ dữ liệu riêng tư trong môi trường local-first. Điểm khác biệt quan trọng của thiết kế là RAG không chỉ là một truy vấn vector đơn lẻ, mà gồm nhiều đường ngữ cảnh: lựa chọn thủ công của người dùng, truy xuất vector tự động, fallback theo notebook, context builder theo token budget và đồ thị LangGraph có khả năng tách câu hỏi thành nhiều truy vấn con.
