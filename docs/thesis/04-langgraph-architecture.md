# Kiến trúc và Điều phối Đồ thị Stateful LangGraph trong My Notebook Ultimates

Tài liệu này đặc tả chi tiết kiến trúc, mô hình trạng thái (State Schema), cơ chế lưu trữ (Checkpointing) và quy trình điều phối đồ thị trạng thái (**Stateful Agentic Workflows**) dựa trên **LangGraph** trong dự án **My Notebook Ultimates**.

---

## 1. Tổng quan Kiến trúc LangGraph trong My Notebook Ultimates

Trong các ứng dụng AI thông thường, việc tương tác với LLM thường diễn ra theo chuỗi tuyến tính (Sequential Chains) hoặc mẫu Prompt Zero-shot. Tuy nhiên, với hệ thống quản lý tri thức cá nhân local-first như **My Notebook**, các tác vụ như xử lý tài liệu, hỏi đáp RAG đa bước, thực thi Recipe và nghiên cứu sâu đòi hỏi khả năng:
- **Tự chủ điều hướng (State-driven Control Flow)**: Chia nhỏ bài toán phức tạp thành các Node suy luận nhỏ.
- **Phân nhánh song song (Dynamic Fan-out / Map-Reduce)**: Chạy nhiều truy vấn vector search hoặc phép biến đổi dữ liệu đồng thời.
- **Tự sửa lỗi (Self-Correction Loop)**: Rẽ nhánh quay lại bước trước nếu phát hiện lỗi hoặc kết quả không đạt yêu cầu.
- **Lưu trữ trạng thái bền vững (State Persistence & Checkpointing)**: Ghi nhớ vết thực thi tại từng Node vào CSDL SurrealDB để có thể khôi phục khi xảy ra gián đoạn.
- **Kiểm soát An ninh & Quyền riêng tư (Privacy Interceptor Protocol)**: Đặt các bộ lọc bảo mật (`Privacy Gate`) ngay tại các điểm rẽ nhánh của đồ thị trước khi gửi dữ liệu ra bên ngoài.

```mermaid
flowchart TD
    subgraph ClientLayer ["Cockpit UI (Next.js)"]
        UserReq["Yêu cầu người dùng (Ask/Chat/Recipe/Ingestion)"]
    end

    subgraph ServiceLayer ["FastAPI Service Layer"]
        Router["API Routers (api/routers/*)"]
        PrivacyGate["Privacy Service Gate (api/privacy_service.py)"]
    end

    subgraph LangGraphEngine ["LangGraph Execution Engine (my_notebook/graphs/*)"]
        SourceGraph["Source Ingest Graph (source.py)"]
        AskGraph["Ask RAG Graph (ask.py)"]
        ChatGraph["Chat RAG Graph (chat.py)"]
        AgentGraph["Personal Agent Graph (personal_agent.py)"]
        MultiAgentGraph["Multi-Agent Research Graph (multi_agent.py)"]
        TransformGraph["Transformation Graph (transformation.py)"]
    end

    subgraph DatabaseLayer ["SurrealDB Local Storage"]
        VectorDB["Vector Index & Source Chunks"]
        CheckpointerDB["graph_checkpoints (SurrealDBSaver)"]
    end

    UserReq --> Router
    Router --> PrivacyGate
    PrivacyGate --> LangGraphEngine
    LangGraphEngine <--> CheckpointerDB
    LangGraphEngine <--> VectorDB
```

---

## 2. Mô hình Trạng thái (State Management & Schema Reducers)

LangGraph quản lý dữ liệu luân chuyển giữa các Node thông qua một đối tượng State kiểu `TypedDict`. Mỗi trạng thái có thể bổ sung cơ chế gộp dữ liệu (`Reducer`) bằng `Annotated`:

| State Class | File Mã nguồn | Mục đích & Mô hình dữ liệu | Reducer chính |
| --- | --- | --- | --- |
| `SourceState` | `my_notebook/graphs/source.py:L29-L38` | Lưu trạng thái Ingestion tài liệu, danh sách notebook, danh sách transformation | `transformation: Annotated[list, operator.add]` |
| `ThreadState` | `my_notebook/graphs/ask.py:L58-L67` | Trạng thái luồng Ask RAG tổng thể, chứa câu hỏi, kế hoạch search, danh sách id và câu trả lời | `searches: list`, `ids: list`, `answers: list` |
| `SubGraphState` | `my_notebook/graphs/ask.py:L31-L39` | Trạng thái truy vấn con trong bước fan-out tìm kiếm vector song song | Trạng thái cô lập cho từng nhánh search |
| `AgentState` | `my_notebook/graphs/personal_agent.py:L25-L35` | Trạng thái chạy Recipe của Personal Agent, lưu Context Pack, Prompt, Trace | Trạng thái tuyến tính qua Privacy Gate |
| `MultiAgentState` | `my_notebook/graphs/multi_agent.py:L14-L21` | Trạng thái luồng nghiên cứu sâu qua 3 Agent (Researcher, Critic, Writer) | `messages: Annotated[Sequence[BaseMessage], add_messages]` |

---

## 3. Phân tích Chi tiết 6 Đồ thị LangGraph Lõi

### 3.1. Source Ingestion Graph (`my_notebook/graphs/source.py`)

Đồ thị xử lý tài liệu đầu vào (PDF, TXT, Web URL, YouTube Video/STT).

```mermaid
flowchart LR
    START ((START)) --> content_process["1. content_process\n(Trích xuất text/STT)"]
    content_process --> save_source["2. save_source\n(Lưu SurrealDB & Embedding)"]
    save_source --> trigger_transformations{"3. trigger_transformations\n(Phân nhánh Transformations)"}
    trigger_transformations -->|Send Fan-out| transform_content["4. transform_content\n(Thực thi Recipe Transformation)"]
    transform_content --> END ((END))
    trigger_transformations -->|Không có Recipe| END
```

- **Vị trí Mã nguồn**: `my_notebook/graphs/source.py:L178-L200`
- **Các Node cốt lõi**:
  - `content_process` (`L46-L102`): Gọi `content-core` để trích xuất Markdown từ URL/Doc hoặc chuyển giọng nói thành văn bản (`audio_provider`/`audio_model`).
  - `save_source` (`L104-L141`): Tạo record `Source` trong SurrealDB, cập nhật `Asset` và tự động thực thi Vector Chunking/Embedding nếu `embed=True`.
  - `trigger_transformations` (`L143-L158`): Kiểm tra danh sách `apply_transformations`. Nếu có, sử dụng `Send("transform_content", ...)` để phân nhánh song song (Map-Reduce).
  - `transform_content` (`L160-L176`): Chạy đồ thị con `transformation_graph` để trích xuất tóm tắt, FAQ, Key Takeaways.

---

### 3.2. Ask RAG Graph (`my_notebook/graphs/ask.py`)

Đồ thị RAG Hỏi đáp đa bước theo mô hình **Plan-Search-Synthesize**.

```mermaid
flowchart TD
    START ((START)) --> call_model["1. call_model_with_messages\n(Strategy Planning LLM)"]
    call_model --> trigger_queries{"2. trigger_queries\n(Conditional Fan-out)"}
    trigger_queries -->|Send Query 1| provide_answer1["3. provide_answer\n(Vector Search & Extraction 1)"]
    trigger_queries -->|Send Query 2| provide_answer2["3. provide_answer\n(Vector Search & Extraction 2)"]
    trigger_queries -->|Send Query N| provide_answerN["3. provide_answer\n(Vector Search & Extraction N)"]
    provide_answer1 --> write_final["4. write_final_answer\n(Synthesis & Citation Enforcement)"]
    provide_answer2 --> write_final
    provide_answerN --> write_final
    write_final --> END ((END))
```

- **Vị trí Mã nguồn**: `my_notebook/graphs/ask.py:L175-L215`
- **Các Node cốt lõi**:
  - `call_model_with_messages` (`L69-L108`): Yêu cầu LLM lập kế hoạch `Strategy` chứa tối đa 5 truy vấn con (`searches`) dưới dạng Pydantic Structured Output.
  - `trigger_queries` (`L110-L121`): Trả về danh sách `Send("provide_answer", SubGraphState)` để kích hoạt các nhánh truy xuất vector song song.
  - `provide_answer` (`L123-L161`): Thực thi `vector_search()` trên SurrealDB với HNSW Cosine Similarity, trích xuất đoạn tri thức liên quan nhất cho từng truy vấn con.
  - `write_final_answer` (`L163-L188`): Tổng hợp tất cả kết quả con, gọi LLM tạo câu trả lời hoàn chỉnh kèm trích dẫn nguồn, sau đó gọi `validate_citations()` để kiểm tra độ tin cậy.

---

### 3.3. RAG Chat Graph (`my_notebook/graphs/chat.py` & `source_chat.py`)

Đồ thị duy trì hội thoại RAG có trạng thái (Stateful Conversation) kết hợp Checkpointer.

```mermaid
flowchart LR
    START ((START)) --> search_sources["1. search_sources\n(Vector Search trên Notebook Context)"]
    search_sources --> call_model["2. call_model\n(Sinh phản hồi kèm Memory)"]
    call_model --> END ((END))
```

- **Vị trí Mã nguồn**: `my_notebook/graphs/chat.py:L48-L69`
- **Các Node cốt lõi**:
  - `call_model` (`L28-L46`): Lấy lịch sử tin nhắn từ State, gọi Jinja2 template `prompts/chat/system.jinja` để tạo khung hệ thống, sinh câu trả lời và ghi vào bộ nhớ.
  - **Checkpointer**: Sử dụng `SurrealDBSaver` ghi lại toàn bộ `messages` theo `thread_id` vào SurrealDB, cho phép tiếp tục đoạn chat bất kỳ lúc nào.

---

### 3.4. Personal Agent / Recipe Execution Graph (`my_notebook/graphs/personal_agent.py`)

Đồ thị thực thi Công thức tri thức (Recipe Engine) với **Privacy Gate Interceptor**.

```mermaid
flowchart TD
    START ((START)) --> load_config["1. load_configuration\n(Đọc Recipe & Context Pack)"]
    load_config --> build_context["2. build_context_and_verify\n(Privacy Gate Check & Secret Scan)"]
    build_context -->|Đạt tiêu chuẩn an toàn| run_recipe["3. run_recipe\n(Thực thi LLM sinh nội dung)"]
    build_context -->|Phát hiện rò rỉ secret| SecurityBlock["Block Request & Báo lỗi"]
    run_recipe --> save_output["4. save_output_and_trace\n(Lưu Note & Vết RecipeRun)"]
    save_output --> END ((END))
```

- **Vị trí Mã nguồn**: `my_notebook/graphs/personal_agent.py:L260-L285`
- **Các Node cốt lõi**:
  - `load_configuration` (`L58-L101`): Nạp cấu hình Recipe, kiểm tra `ContextPack` đầu vào và model được chỉ định.
  - `build_context_and_verify` (`L103-L170`): **Privacy Interceptor Node**. Quét toàn bộ ngữ cảnh qua `privacy_scan.py`. Nếu phát hiện API Key, Secret hoặc đường dẫn cá nhân khi `ALLOW_EXTERNAL_PROVIDERS=False`, ngăn chặn ngay lập tức.
  - `run_recipe` (`L172-L215`): Render prompt qua Jinja2 template của Recipe, thực thi mô hình LLM và làm sạch `<think>` tags.
  - `save_output_and_trace` (`L217-L258`): Tạo `Note` mới lưu kết quả và ghi vết `RecipeRun` chứa đầy đủ metadata audit (`provider_mode`, `model_id`, `input_ids`).

---

### 3.5. Multi-Agent Deep Research Graph (`my_notebook/graphs/multi_agent.py`)

Đồ thị nghiên cứu sâu đa đại lý với vòng lặp phê bình và tự sửa lỗi (Self-Correction Loop).

```mermaid
flowchart LR
    START ((START)) --> researcher["1. researcher\n(Thu thập tri thức & Viết nháp)"]
    researcher --> critic["2. critic\n(Phê bình & Đánh giá chất lượng)"]
    critic --> check_pass{"Chất lượng đạt?"}
    check_pass -->|Chưa đạt (Cần sửa)| researcher
    check_pass -->|Đạt tiêu chuẩn| writer["3. writer\n(Biên tập báo cáo cuối)"]
    writer --> END ((END))
```

- **Vị trí Mã nguồn**: `my_notebook/graphs/multi_agent.py:L90-L125`
- **Các Node cốt lõi**:
  - `researcher` (`L23-L45`): Đội mũ Nghiên cứu viên, tìm kiếm và tạo bản thảo phân tích ban đầu.
  - `critic` (`L47-L68`): Đội mũ Kiểm định viên, phân tích bản thảo, tìm lỗi lập luận hoặc thiếu sót trích dẫn.
  - `writer` (`L70-L88`): Đội mũ Tổng bối biên tập, hoàn thiện văn bản báo cáo khoa học.

---

### 3.6. Source Transformation Graph (`my_notebook/graphs/transformation.py`)

Đồ thị tự động trích xuất tri thức từ tài liệu (Summarization, Key Insights, FAQ).

- **Vị trí Mã nguồn**: `my_notebook/graphs/transformation.py:L65-L85`
- **Node xử lý**: `transform_content` (`L25-L63`). Đọc `Transformation` template, gọi LLM trích xuất tri thức, tự động dùng `clean_thinking_content()` loại bỏ các thẻ suy luận trung gian `<think>...</think>` của DeepSeek-R1 / Qwen-Thought trước khi ghi vào SurrealDB.

---

## 4. Cơ chế Lưu trữ Trạng thái Chốt điểm (SurrealDBSaver & Checkpointing)

Để đảm bảo tính bền vững (Persistence) và khả năng phục hồi sau lỗi (Fault Tolerance), hệ thống triển khai một Custom Checkpointer dựa trên SurrealDB:

```python
# my_notebook/database/checkpointer.py (SurrealDBSaver)
class SurrealDBSaver(BaseCheckpointSaver):
    """Trình lưu trữ trạng thái LangGraph vào SurrealDB table `graph_checkpoints`."""

    async def aput(self, config: RunnableConfig, checkpoint: Checkpoint, metadata: CheckpointMetadata, new_versions: ChannelVersions) -> RunnableConfig:
        thread_id = config["configurable"]["thread_id"]
        checkpoint_ns = config["configurable"].get("checkpoint_ns", "")

        # Lưu checkpoint dạng JSON byte stream vào SurrealDB
        await db.create("graph_checkpoints", {
            "thread_id": thread_id,
            "checkpoint_ns": checkpoint_ns,
            "checkpoint_id": checkpoint["id"],
            "parent_checkpoint_id": config["configurable"].get("checkpoint_id"),
            "type": checkpoint["type"],
            "checkpoint": dump_checkpoint(checkpoint),
            "metadata": dump_metadata(metadata),
        })
        return {
            "configurable": {
                "thread_id": thread_id,
                "checkpoint_ns": checkpoint_ns,
                "checkpoint_id": checkpoint["id"],
            }
        }
```

**Lợi ích**:
1. Khôi phục chính xác trạng thái đồ thị tại bất kỳ Node nào nếu hệ thống bị dừng đột ngột.
2. Cho phép người dùng xem lại lịch sử suy luận từng bước (Execution Trace Visualizer).

---

## 5. Tích hợp An ninh & Quyền riêng tư (Privacy Interception Protocol)

Khác với các framework Agent mở thông thường, My Notebook nhúng trực tiếp cơ chế **Privacy Interceptor** vào trước các Node gọi LLM bên ngoài:

```python
# Mẫu kiểm tra an toàn trong Node LangGraph
async def build_context_and_verify(state: AgentState) -> dict:
    # 1. Quét nội dung context pack để phát hiện Secret / Path / API Keys
    scan_result = scan_text_for_secrets(context_text)
    
    # 2. Kiểm tra chế độ Provider hiện tại
    if not settings.allow_external_providers and is_cloud_provider(model.provider):
        raise SecurityError("External AI providers are disabled by privacy policy.")
        
    if scan_result.has_secrets and is_cloud_provider(model.provider):
        raise SecurityError(f"Privacy scan blocked call: Detected secret types {scan_result.secret_types}")
        
    return {"verified_context": context_text}
```

---

## 6. Ma trận Quy chiếu Mã nguồn LangGraph (Code Traceability Matrix)

| Tên Đồ thị Graph | File Mã nguồn | Hàm/Class Đồ thị | Các Node chính |
| --- | --- | --- | --- |
| **Source Ingest** | `my_notebook/graphs/source.py` | `graph` (`L178`) | `content_process`, `save_source`, `trigger_transformations`, `transform_content` |
| **Ask RAG** | `my_notebook/graphs/ask.py` | `graph` (`L175`) | `call_model_with_messages`, `trigger_queries`, `provide_answer`, `write_final_answer` |
| **RAG Chat** | `my_notebook/graphs/chat.py` | `graph` (`L48`) | `call_model` + `SurrealDBSaver` |
| **Personal Agent** | `my_notebook/graphs/personal_agent.py` | `graph` (`L260`) | `load_configuration`, `build_context_and_verify`, `run_recipe`, `save_output_and_trace` |
| **Multi-Agent** | `my_notebook/graphs/multi_agent.py` | `graph` (`L90`) | `researcher`, `critic`, `writer` |
| **Transformation** | `my_notebook/graphs/transformation.py` | `graph` (`L65`) | `transform_content` |
