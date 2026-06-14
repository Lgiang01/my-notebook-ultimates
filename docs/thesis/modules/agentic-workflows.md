# Phân hệ Agentic Workflows và điều phối LangGraph

Tài liệu này mô tả các workflow dùng **LangGraph** trong My Notebook. Trọng tâm là cách hệ thống tách tác vụ AI thành các node có trạng thái, cách kiểm soát lỗi, và những phần cần bổ sung để workflow ổn định hơn với mô hình local.

## 1. Mô hình đồ thị có trạng thái

Một workflow LangGraph có thể được mô hình hóa thành:

$$G = (V, E, S, f)$$

Trong đó:

- `V` là tập node xử lý;
- `E` là các cạnh chuyển tiếp;
- `S` là state được truyền qua workflow;
- `f` là điều kiện rẽ nhánh hoặc hàm tạo nhánh song song.

```mermaid
flowchart TD
    A[START] --> B[Node 1]
    B --> C{Conditional Edge}
    C -->|Pass| D[Node 2]
    C -->|Fail| E[Error / Stop]
    D --> F[END]
    E --> F
```

Lợi ích của cách tổ chức này:

- tách workflow AI thành các bước nhỏ;
- dễ ghi trace và debug;
- có thể rẽ nhánh hoặc chạy song song;
- dễ gắn kiểm tra privacy trước khi gọi model.

## 2. Các graph chính trong codebase

| Graph | Mã nguồn | Mục đích |
| --- | --- | --- |
| `source_graph` | `my_notebook/graphs/source.py` | Trích xuất nội dung nguồn, lưu source và kích hoạt vectorization. |
| `ask_graph` | `my_notebook/graphs/ask.py` | Lập chiến lược tìm kiếm, chạy các nhánh retrieval và tổng hợp answer. |
| `source_chat_graph` | `my_notebook/graphs/source_chat.py` | Chat dựa trên một nguồn cụ thể. |
| `transform_graph` | `my_notebook/graphs/transformation.py` | Chạy prompt transformation trên input. |
| `personal_agent_graph` | `my_notebook/graphs/personal_agent.py` | Chạy recipe từ context pack, kiểm tra privacy/provider và lưu output. |

## 3. Ask Graph: plan-search-synthesize thay vì agent tự lặp nhiều vòng

Tài liệu trước đây mô tả Ask Graph như một agent tự suy luận và gọi công cụ nhiều vòng. Cách gọi này dễ gây hiểu nhầm. Hiện trạng gần hơn với mô hình **plan-search-synthesize**:

1. **Plan:** node `agent` yêu cầu LLM tạo `Strategy` gồm các search term.
2. **Search/Answer branches:** graph dùng `Send` để chạy nhánh `provide_answer` cho từng search term.
3. **Synthesize:** node `write_final_answer` tổng hợp các câu trả lời phụ thành câu trả lời cuối.

```mermaid
flowchart TD
    A[Question] --> B[agent: Strategy JSON]
    B --> C1[provide_answer: search 1]
    B --> C2[provide_answer: search 2]
    B --> C3[provide_answer: search n]
    C1 --> D[write_final_answer]
    C2 --> D
    C3 --> D
    D --> E[Final answer]
```

Graph này có một bước “reasoning để lập kế hoạch”, nhưng không phải ReAct nhiều vòng `Thought -> Action -> Observation` lặp lại cho đến khi dừng. Vì vậy khi viết luận văn nên dùng thuật ngữ “multi-branch search synthesis” hoặc “plan-search-synthesize” để chính xác hơn.

## 4. Personal Agent Graph

Personal Agent Graph điều phối recipe:

1. `load_configuration`: tải context pack, recipe và cấu hình cần thiết.
2. `build_context_and_verify`: dựng context, kiểm tra privacy và provider mode.
3. `run_recipe`: gọi transformation graph để sinh output.
4. `save_output_and_trace`: lưu kết quả thành note và ghi trace metadata.

Điểm mạnh của workflow này là đặt privacy gate trước bước gọi LLM. Nếu dữ liệu nhạy cảm hoặc provider không hợp lệ, workflow dừng trước khi nội dung đi vào model.

## 5. Source Graph

Source Graph xử lý đầu vào:

1. nhận source hoặc inbox item;
2. gọi `content-core` để trích xuất nội dung;
3. lưu `full_text`;
4. gọi vectorization nếu cấu hình cho phép.

Với tài liệu dài hoặc đa phương tiện, Source Graph là nơi nên bổ sung metadata trang/timestamp và token-aware chunking.

## 6. Vòng đời state

### 6.1. Rủi ro hiện tại

State có thể chứa nhiều dữ liệu lớn:

- full context từ context pack;
- search results;
- partial answers;
- prompt input/output;
- error metadata;
- trace thông tin recipe.

Nếu workflow mở rộng thêm nhiều nhánh hoặc xử lý tài liệu dài, state phình to sẽ làm tăng RAM, log khó đọc và tăng nguy cơ lưu trùng dữ liệu nhạy cảm.

### 6.2. Chính sách state lifecycle đề xuất

| Chính sách | Cách áp dụng |
| --- | --- |
| Prune sau mỗi node | Node sau khi dùng xong field lớn nên trả state không chứa field đó nữa. |
| Lưu ID thay vì full text | State giữ `source_id`, `note_id`, `chunk_id`; full text chỉ tải khi render prompt. |
| Giới hạn số nhánh | Ask Graph giới hạn số search terms để tránh nổ số request LLM/retrieval. |
| Trace rút gọn | Chỉ ghi metadata, token count, IDs và lỗi đã redacted. |
| Context cap | Mọi prompt đi vào model phải qua token budget. |

## 7. Parser fallback cho local LLM

### 7.1. Hiện trạng

Ask Graph dùng `PydanticOutputParser` để parse chiến lược tìm kiếm. Podcast service có helper parse JSON. Các lỗi được bắt ở một số điểm, nhưng chưa có một cơ chế self-correction thống nhất.

### 7.2. Vấn đề

Model local nhỏ có thể trả:

- JSON kèm văn bản giải thích;
- thiếu field bắt buộc;
- field sai kiểu;
- markdown fenced code;
- danh sách search dài vượt giới hạn.

### 7.3. Hướng xử lý

Mỗi node cần output có cấu trúc nên có fallback:

1. parse bằng schema chính;
2. thử extract JSON object/list từ text;
3. gọi self-correction prompt với lỗi parser;
4. nếu vẫn lỗi, dùng chiến lược mặc định an toàn;
5. ghi metric `schema_compliance`.

Ví dụ với Ask Graph, fallback đơn giản là dùng chính câu hỏi gốc làm một search term thay vì dừng toàn bộ workflow.

## 8. Ngắt vòng lặp và timeout

Các graph hiện tại chủ yếu là DAG ngắn, ít nguy cơ vòng lặp vô hạn hơn agent tự gọi tool nhiều vòng. Tuy vậy, vẫn cần timeout ở mức vận hành vì node có thể treo do:

- Ollama không phản hồi;
- SurrealDB chậm;
- extraction tài liệu lớn;
- embedding model bị lỗi;
- request bị kẹt trong queue.

Hạng mục nên bổ sung:

- timeout cho từng node gọi model;
- timeout toàn workflow;
- trạng thái `failed` có lỗi đã redacted;
- cancel job từ UI;
- giới hạn concurrency model qua semaphore/queue.

Không nên khẳng định hệ thống đã có circuit breaker `recursion_limit` cho mọi graph nếu code chưa thể hiện rõ cấu hình này.

## 9. Đánh giá workflow

Bộ đo nên gồm:

| Chỉ số | Ý nghĩa |
| --- | --- |
| Task completion rate | Tỷ lệ workflow hoàn tất không lỗi. |
| Schema compliance rate | Tỷ lệ output JSON/Pydantic parse thành công. |
| Average graph latency | Thời gian từ START đến END. |
| Timeout rate | Tỷ lệ node/workflow quá thời gian. |
| Privacy block correctness | Tỷ lệ chặn đúng khi context chứa dữ liệu nhạy cảm. |
| Resource wait time | Thời gian chờ hàng đợi AI trước khi được chạy. |

## 10. Kết luận

LangGraph giúp My Notebook tổ chức các tác vụ AI thành workflow rõ ràng và có trace. Hiện trạng phù hợp để chứng minh kiến trúc agentic local-first, nhưng trước khi coi là production agent framework cần bổ sung quản lý vòng đời state, parser fallback/self-correction, timeout, hàng đợi suy luận và metric đánh giá workflow.
