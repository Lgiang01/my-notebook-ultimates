# Phân hệ Agentic Workflows và Điều phối LangGraph (Agentic Workflows Module)

Tài liệu này đặc tả cách **My Notebook** sử dụng LangGraph để điều phối các workflow AI nhiều bước. Trong phạm vi dự án, "agentic" được hiểu là các đồ thị có trạng thái, có node chuyên trách, có nhánh điều kiện và có lưu vết, không phải một tác nhân tự trị mở hoàn toàn có quyền tự ý gọi mọi công cụ bên ngoài.

---

## 1. Mục tiêu (Objective)

- Chuẩn hóa các tác vụ AI thành workflow có thể đọc, kiểm thử và mở rộng.
- Tách rõ từng trách nhiệm: nạp cấu hình, dựng ngữ cảnh, kiểm tra bảo mật, gọi mô hình, lưu kết quả và ghi trace.
- Giữ dữ liệu riêng tư bằng provider policy, Privacy Gate và redaction trước khi gọi mô hình.
- Cho phép các bước độc lập chạy song song khi phù hợp, ví dụ transformation trên source hoặc subquery trong Ask Graph.
- Tạo metadata phục vụ luận văn: input IDs, model ID, provider mode, prompt version, output note và privacy report.

---

## 2. Các tệp tin liên quan (Related Files)

- **Source Processing Graph:** [source.py](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/graphs/source.py) - xử lý nguồn, lưu nội dung, vector hóa và chạy transformation tùy chọn.
- **Transformation Graph:** [transformation.py](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/graphs/transformation.py) - chạy một công thức biến đổi trên văn bản.
- **Personal Agent Graph:** [personal_agent.py](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/graphs/personal_agent.py) - điều phối Context Pack, Recipe, Privacy Gate và RecipeRun.
- **Ask Graph:** [ask.py](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/graphs/ask.py) - lập chiến lược truy vấn, truy xuất song song và tổng hợp câu trả lời.
- **Chat Graph:** [chat.py](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/graphs/chat.py) - hội thoại notebook có checkpoint.
- **Source Chat Graph:** [source_chat.py](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/graphs/source_chat.py) - hội thoại theo một source.
- **Recipe Service:** [recipe_service.py](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/api/recipe_service.py) - API service gọi `personal_agent_graph` và tạo/cập nhật `PrivacyReport`.
- **Model Layer:** [models.py](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/ai/models.py), [model_discovery.py](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/ai/model_discovery.py), [provision.py](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/ai/provision.py).

---

## 3. Dữ liệu Đầu vào (Input)

- Nguồn dữ liệu mới cần xử lý (`SourceState`) gồm `content_state`, `source_id`, `notebook_ids`, `apply_transformations` và cờ `embed`.
- Recipe run gồm `recipe_id`, `context_pack_id`, `notebook_id`, `model_id` và cấu hình provider mode.
- Câu hỏi của người dùng cho Ask Graph.
- Tin nhắn hội thoại và `thread_id` cho chat graph.
- Cấu hình mô hình mặc định: chat, tools, transformation, embedding, speech-to-text và large-context model.

---

## 4. Các Workflow chính (Main Workflows)

### 4.1. Source Processing Graph

```mermaid
flowchart TD
    A[START] --> B[content_process]
    B --> C[save_source]
    C --> D{apply_transformations?}
    D -->|Có| E1[transform_content 1]
    D -->|Có| E2[transform_content n]
    D -->|Không| F[END]
    E1 --> F
    E2 --> F
```

[source.py](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/graphs/source.py) dùng `content_core.extract_content()` để trích xuất nội dung từ URL, tài liệu hoặc audio/video. Node `save_source` lưu `full_text`, asset và tiêu đề vào `Source`. Nếu cờ `embed` bật, source được gọi `source.vectorize()` để phục vụ vector search. Nếu có danh sách transformation, graph dùng `Send("transform_content", ...)` để chạy các công thức AI trên cùng một source và lưu kết quả thành `source_insight`.

### 4.2. Transformation Graph

`transformation.py` là graph một node, nhận `input_text` và một `Transformation`, render prompt bằng `ai-prompter`, cấp phát mô hình qua `provision_langchain_model()`, gọi `ainvoke()` và làm sạch nội dung suy luận thừa bằng `clean_thinking_content()`. Đây là primitive được tái sử dụng bởi Source Graph và Personal Agent Graph.

### 4.3. Personal Agent Graph cho Recipe và Context Pack

```mermaid
flowchart TD
    A[START] --> B[load_configuration]
    B --> C[build_context_and_verify]
    C --> D{Provider/context hợp lệ?}
    D -->|Không| E[SecurityError]
    D -->|Có| F[run_recipe]
    F --> G[save_output_and_trace]
    G --> H[END]
```

[personal_agent.py](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/graphs/personal_agent.py) điều phối luồng chạy Recipe AI:

1. `load_configuration`: nạp `ContextPack` từ cơ sở dữ liệu.
2. `build_context_and_verify`: gọi `build_mixed_context()` để gom source/note theo `max_tokens`, quét privacy bằng `scan_text_for_privacy()`, kiểm tra provider của model và đối chiếu với `ContextPack.provider_allowed_modes`.
3. `run_recipe`: lấy `Transformation` theo `recipe_id` và gọi `transform_graph.ainvoke()`.
4. `save_output_and_trace`: lưu kết quả thành `Note`, liên kết notebook, tạo `RecipeRun` gồm `recipe_id`, `input_ids`, `model_id`, `provider_mode`, `prompt_version` và `output_note_id`.

Ở tầng service, [recipe_service.py](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/api/recipe_service.py) bổ sung chốt chặn `check_privacy_gate()` trước khi gọi graph, chặn `provider_mode == "external"` theo chính sách bảo mật cục bộ và tạo/cập nhật `PrivacyReport`.

### 4.4. Ask Graph

Ask Graph có tính agentic rõ nhất trong nhóm RAG:

- Node `agent`: dùng LLM tools model để sinh `Strategy` có tối đa 5 truy vấn con.
- Conditional edge `trigger_queries`: phát nhiều `Send` tới node `provide_answer`.
- Node `provide_answer`: mỗi nhánh gọi `vector_search()`, render prompt với kết quả và ID thật.
- Node `write_final_answer`: tổng hợp các câu trả lời nhánh thành câu trả lời cuối.

Thiết kế này giúp một câu hỏi phức tạp được tách thành các hướng tìm kiếm nhỏ, thay vì phụ thuộc vào một truy vấn vector duy nhất.

### 4.5. Chat và Source Chat Graph

`chat.py` và `source_chat.py` là các graph một node có checkpoint bằng `SqliteSaver`. Hai graph này không lập kế hoạch nhiều bước, nhưng vẫn dùng LangGraph để quản lý state hội thoại, prompt hệ thống và bộ nhớ theo `thread_id`.

---

## 5. Lớp Mô hình và Điều phối Provider

### 5.1. Model Discovery

[model_discovery.py](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/ai/model_discovery.py) tự động phát hiện mô hình từ:

- Ollama local qua endpoint `/api/tags`.
- OpenAI-compatible endpoint thông qua credential hoặc biến môi trường.

Hệ thống phân loại model theo pattern tên thành các nhóm như `language`, `embedding`, `speech_to_text`, `text_to_speech`. Kết quả có thể được đồng bộ vào bảng `model`.

### 5.2. Model Manager

[models.py](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/ai/models.py) chịu trách nhiệm lấy model theo ID hoặc theo default model. Lớp này chặn provider cloud không nằm trong danh sách cho phép (`ollama`, `openai_compatible`) và ném `ConfigurationError` nếu vi phạm chính sách local-first.

### 5.3. Provisioning

[provision.py](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/ai/provision.py) chọn mô hình LangChain phù hợp dựa trên:

- `model_id` tường minh nếu người dùng hoặc workflow truyền vào.
- Default model theo loại tác vụ (`chat`, `tools`, `transformation`, ...).
- Large-context model nếu prompt vượt ngưỡng token lớn.

---

## 6. Dữ liệu Đầu ra (Output)

- `Source.full_text`, asset và title sau khi xử lý content.
- `source_insight` từ transformation trên source.
- `Note` loại insight hoặc note kết quả từ Recipe.
- `RecipeRun` ghi trace đầu vào/đầu ra của workflow.
- `PrivacyReport` cho hành động chạy recipe.
- `final_answer` hoặc `messages` trong các graph hỏi đáp.
- `context_indicators` cho source chat để biết nguồn/insight nào đã được đưa vào prompt.

---

## 7. Chính sách Bảo mật áp dụng (Security & Privacy Safeguards)

- External provider bị chặn ở `recipe_service.execute_recipe()` khi `provider_mode == "external"`.
- `personal_agent.py` kiểm tra provider của model, chỉ cho phép `ollama` và `openai_compatible` trong local policy hiện tại.
- `ContextPack.provider_allowed_modes` là ràng buộc dữ liệu: nếu gói ngữ cảnh chỉ cho phép local, graph không được dùng provider khác.
- `ask.py`, `chat.py` và `source_chat.py` có nhánh quét và redaction prompt khi phát hiện provider external.
- Lỗi hệ thống ở API được map sang thông báo chung, log chi tiết nằm server-side để tránh rò rỉ nội dung thô.

---

## 8. Quan hệ với các Phân hệ khác (Pipeline Connections)

- **Data Pipeline:** Source Graph là đầu vào cho chunking/vector search và các insight downstream.
- **RAG:** Ask Graph, Chat Graph và Source Chat Graph dùng trực tiếp context/retrieval layer.
- **Evidence Workspace:** Personal Agent Graph chạy Recipe trên Context Pack do người dùng chọn từ giao diện workspace.
- **Privacy & Security:** Mọi workflow gửi dữ liệu vào LLM phải đi qua provider policy, privacy scan hoặc Privacy Gate tùy đường gọi.
- **Export:** Note/insight sinh bởi agentic workflows có thể được xuất qua safe export pipeline.

---

## 9. Trạng thái Triển khai & Nhận xét (Implementation Status & Evaluation)

- **Trạng thái:** Đã triển khai các graph lõi bằng LangGraph; một số nhánh còn mang tính workflow deterministic hơn là autonomous agent.
- **Hành vi quan sát từ mã nguồn:**
  - Source Graph có nhánh transformation song song qua `Send`.
  - Ask Graph có chiến lược truy vấn có cấu trúc, truy xuất song song và tổng hợp cuối.
  - Personal Agent Graph lưu kết quả thành Note và ghi `RecipeRun`.
  - Chat Graph và Source Chat Graph dùng SQLite checkpoint để duy trì state hội thoại.
  - Model layer enforce local-first provider policy trước khi tạo LangChain model.

---

## 10. Hạn chế và Cải tiến tiếp theo (Limitations & Future Improvements)

- Cần giảm trùng lặp logic phát hiện provider mode giữa `ask.py`, `chat.py` và `source_chat.py` bằng helper dùng chung.
- Cần chuẩn hóa một lớp trace chung cho mọi graph, không chỉ `RecipeRun`.
- Cần bổ sung test tích hợp cho `personal_agent_graph` với SurrealDB thật, Context Pack thật và Privacy Report thật.
- Cần bổ sung eval cho workflow agentic: tỷ lệ citation hợp lệ, thời gian xử lý, lỗi privacy gate, lỗi model provisioning và khả năng phục hồi khi node con thất bại.
- Cần phân biệt rõ trong UI giữa "agentic workflow đã chạy thật" và "chat/ask trả lời tức thời" để người dùng hiểu loại trace nào đang được tạo.

---

## 11. Diễn giải sẵn cho Luận văn (Thesis-ready Explanation)

Phân hệ agentic workflows của My Notebook biến các tác vụ AI thành những đồ thị xử lý có trạng thái. Thay vì gọi một mô hình ngôn ngữ trực tiếp từ giao diện, hệ thống chia tác vụ thành các node nhỏ: nạp cấu hình, dựng ngữ cảnh, kiểm tra an toàn, gọi mô hình, lưu kết quả và ghi trace. Cách tiếp cận này giúp workflow AI dễ kiểm chứng hơn, phù hợp với yêu cầu bảo mật dữ liệu cá nhân và tạo được bằng chứng thực nghiệm cho luận văn. LangGraph đóng vai trò như lớp điều phối, còn model manager, context builder và privacy gate là các lớp kiểm soát để đảm bảo mô hình chỉ nhận dữ liệu đúng phạm vi cho phép.
