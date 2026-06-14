# Luồng công việc mô hình AI

Tài liệu này mô tả cách **My Notebook** điều phối các mô hình AI cục bộ qua LangGraph, cách quản lý context/prompt, cách lưu trace và các giới hạn hiện tại khi dùng LLM nhỏ chạy local.

## 1. Các workflow AI chính

```mermaid
flowchart TD
    subgraph Ask["Ask Graph"]
        A1[agent: lập chiến lược tìm kiếm] --> A2[provide_answer: retrieval + trả lời phụ]
        A2 --> A3[write_final_answer: tổng hợp]
    end

    subgraph Recipe["Personal Agent Graph"]
        B1[load_configuration] --> B2[build_context_and_verify]
        B2 --> B3[run_recipe]
        B3 --> B4[save_output_and_trace]
    end

    subgraph Source["Source Graph"]
        C1[content_process] --> C2[save_source]
        C2 --> C3[vectorize]
    end
```

| Workflow | Mã nguồn | Vai trò |
| --- | --- | --- |
| Source Graph | `my_notebook/graphs/source.py` | Trích xuất nội dung nguồn, lưu source và kích hoạt vectorization. |
| Ask Graph | `my_notebook/graphs/ask.py` | Phân rã câu hỏi thành search terms, truy xuất ngữ cảnh và tổng hợp câu trả lời. |
| Source Chat Graph | `my_notebook/graphs/source_chat.py` | Chat với một nguồn cụ thể bằng context builder. |
| Transformation Graph | `my_notebook/graphs/transformation.py` | Chạy một transformation/prompt trên nội dung đầu vào. |
| Personal Agent Graph | `my_notebook/graphs/personal_agent.py` | Chạy recipe trên context pack, kiểm tra privacy và lưu output note/trace. |
| Daily Digest | `api/digest_service.py` | Tổng hợp nội dung mới trong ngày, quét privacy, gọi LLM và lưu note digest. |

## 2. Quản lý mô hình local

### 2.1. Model discovery và provider gate

`my_notebook/ai/models.py` và các module liên quan quản lý danh sách model. Thiết kế hiện tại ưu tiên provider local, đặc biệt là Ollama. Cấu hình `allow_external_providers = False` là chốt chặn quan trọng để tránh gửi dữ liệu riêng tư ra cloud ngoài ý muốn.

Provider `openai_compatible` chỉ nên được dùng khi endpoint thực sự trỏ tới hạ tầng nội bộ/local. Nếu endpoint này trỏ ra Internet, nó phá vỡ triết lý local-first và cần bị chặn trong cấu hình vận hành.

### 2.2. Cấp phát model theo kích thước context

`provision_langchain_model` có cơ chế chọn model phù hợp hơn khi prompt/context rất dài. Tuy nhiên, việc chuyển sang model context lớn không tự động giải quyết giới hạn phần cứng. Model context dài thường cần nhiều RAM/VRAM hơn và có thể chậm hơn đáng kể trên máy cá nhân.

Vì vậy, quản trị context vẫn cần đi trước quản trị model:

- giới hạn token đầu vào;
- ưu tiên nguồn quan trọng;
- cắt bớt context ít liên quan;
- tránh đưa toàn bộ tài liệu dài vào prompt nếu retrieval đủ tốt.

## 3. Quản lý prompt

Prompt được tách ra khỏi code trong thư mục `prompts/`. Các workflow dùng template để render câu hỏi, context, search result hoặc nội dung recipe. Cách này giúp điều chỉnh hành vi AI mà không phải sửa logic chính.

Rủi ro cần ghi nhận:

- LLM local nhỏ có thể không tuân thủ prompt nghiêm ngặt.
- Prompt yêu cầu JSON/citation không đảm bảo model luôn xuất đúng.
- Cần parser fallback và cơ chế tự sửa output nếu muốn vận hành ổn định.

## 4. Context builder và token budget

`ContextBuilder` trong `my_notebook/utils/context_builder.py` sắp xếp và cắt bớt context dựa trên độ ưu tiên và token budget. Đây là lớp bảo vệ quan trọng để tránh prompt quá dài.

Các nhóm dữ liệu thường được ưu tiên:

- source/full content hoặc insight có trọng số cao hơn;
- note và nội dung phụ có trọng số thấp hơn;
- dữ liệu vượt token budget bị loại khỏi context cuối.

Điểm cần lưu ý: token counter hiện là ước lượng tiện dụng cho prompt/context. Với chunking embedding hoặc model-specific context, bản vận hành nên dùng tokenizer tương thích với model thực tế.

## 5. Vòng đời state trong LangGraph

### 5.1. Hiện trạng

Các graph hiện truyền state qua node và lưu các trường như input, context, search term, partial answer, final answer, error hoặc trace metadata. Với các workflow ngắn, cách này đủ rõ ràng và dễ debug.

### 5.2. Rủi ro khi state phình to

Khi workflow phức tạp hơn, state có thể tăng nhanh:

- Ask Graph có nhiều nhánh tìm kiếm song song.
- Mỗi nhánh giữ search result và answer phụ.
- Recipe có thể giữ context pack dài.
- Digest hoặc podcast có thể giữ outline, segment, transcript, prompt và response.

Nếu không quản trị vòng đời state, hệ thống có thể tốn RAM, log quá dài, hoặc vô tình lưu dữ liệu nhạy cảm nhiều lần trong trace.

### 5.3. Hướng bổ sung

Trước khi vận hành rộng, nên thêm chính sách state lifecycle:

| Chính sách | Mục tiêu |
| --- | --- |
| State pruning | Xóa intermediate field sau khi node kế tiếp đã dùng xong. |
| State summarization | Thay full text bằng summary/ID khi không cần giữ nguyên văn. |
| Max branch count | Giới hạn số search branches trong Ask Graph. |
| Trace minimization | Lưu trace đủ audit nhưng không sao chép toàn bộ prompt/context nếu không cần. |
| Sensitive field filter | Không ghi secrets hoặc nội dung đã bị privacy scan cảnh báo vào log/trace. |

## 6. Parser fallback và self-correction

### 6.1. Hiện trạng

Một số workflow yêu cầu LLM sinh JSON hoặc cấu trúc Pydantic. Ví dụ `ask.py` dùng `PydanticOutputParser` để đọc chiến lược tìm kiếm. `api/podcast_service.py` có helper `parse_llm_json` để parse JSON từ output LLM.

Khi model local sinh JSON lỗi, code có bắt lỗi và phân loại lỗi ở một số điểm, nhưng chưa có một node tự sửa lỗi thống nhất cho toàn hệ thống.

### 6.2. Vì sao local LLM dễ sai schema

Model nhỏ chạy local thường gặp các lỗi:

- thêm giải thích trước/sau JSON;
- thiếu dấu ngoặc hoặc dấu phẩy;
- dùng key khác schema;
- sinh danh sách quá dài;
- nhầm kiểu dữ liệu, ví dụ số thành chuỗi.

### 6.3. Thiết kế fallback nên bổ sung

Nên thêm chuỗi xử lý theo thứ tự:

1. **Parse lần 1:** dùng parser/schema chính.
2. **JSON repair nhẹ:** cắt phần ngoài JSON, sửa trailing comma nếu an toàn.
3. **Self-correction prompt:** gửi lỗi parser + schema + output cũ cho model, yêu cầu trả lại JSON thuần.
4. **Fallback deterministic:** nếu vẫn lỗi, dùng chiến lược mặc định, ví dụ một search query bằng chính câu hỏi gốc.
5. **Ghi metric:** lưu tỷ lệ schema compliance để đánh giá model local nào phù hợp.

Điều này đặc biệt quan trọng cho Ask Graph, podcast outline, recipe có cấu trúc và bất kỳ workflow nào cần output máy đọc được.

## 7. Citation và trace metadata

### 7.1. Citation trong hỏi đáp

Ask/chat prompt yêu cầu model đưa citation tag như `[source:...]` hoặc `[note:...]`. Backend có logic trích xuất citation từ câu trả lời để frontend hiển thị. Tuy nhiên, cần phân biệt:

- **đã có:** prompt yêu cầu citation và regex extraction;
- **chưa hoàn chỉnh:** hậu kiểm bắt buộc để loại citation không nằm trong context cấp cho model.

Hạng mục cần bổ sung là `allowed_context_ids` và validator ở backend trước khi trả kết quả cho client.

### 7.2. Trace trong recipe/digest

Personal Agent Graph lưu output thành note và ghi metadata như recipe, context pack, provider mode, input IDs và output note. Daily Digest cũng ghi log trạng thái. Đây là điểm mạnh của hệ thống vì giúp người dùng truy vết “AI đã dùng dữ liệu nào để sinh ra nội dung này”.

## 8. Rủi ro vận hành với nhiều tác vụ đồng thời

Các workflow có thể cùng gọi Ollama: ask, chat, recipe, digest, podcast, embedding. Nếu thiếu hàng đợi, nhiều request đồng thời có thể làm máy local hết tài nguyên.

Thiết kế nên bổ sung:

- hàng đợi suy luận chung;
- giới hạn một generation nặng tại một thời điểm trên máy yếu;
- trạng thái job bền vững trong DB;
- timeout và cancel;
- UI báo đang chờ tài nguyên thay vì chỉ spinning.

## 9. Kết luận

Luồng mô hình AI của My Notebook đã có khung xương tốt: LangGraph tách bước rõ ràng, model manager ưu tiên local, context builder có token budget và trace metadata giúp kiểm toán. Phần cần hoàn thiện để đạt độ ổn định sản phẩm là quản lý state dài hạn, parser fallback/self-correction, hậu kiểm citation và hàng đợi tài nguyên cho local LLM.
