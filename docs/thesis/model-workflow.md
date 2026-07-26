# Luồng Công việc Mô hình AI (Model Workflow)

Tài liệu này đặc tả cách **My Notebook** điều phối và quản lý việc tương tác với các mô hình AI cục bộ, bao gồm việc quản lý ngữ cảnh, cấu trúc lời nhắc (prompt), và giới hạn rủi ro vận hành.

## 1. Bài toán cần giải quyết (Problem Solved)

Trong một hệ thống ứng dụng AI đa nhiệm, việc tương tác với LLM không chỉ đơn thuần là gửi một chuỗi văn bản và nhận về kết quả. Bài toán đặt ra bao gồm:
- Làm sao để hệ thống giao tiếp được với nhiều loại mô hình khác nhau (ví dụ: Ollama chạy local, hoặc một endpoint nội bộ) mà không phải viết lại code cho từng mô hình?
- Làm sao để ép LLM trả về đúng định dạng dữ liệu máy tính đọc được (như JSON) thay vì văn bản tự do?
- Khi một tác vụ AI cần nhiều bước phức tạp (như nghiên cứu → phản biện → tổng hợp), làm sao để hệ thống điều hướng, lưu lại trạng thái (state) và có thể phục hồi nếu một bước bị lỗi?
- Trên một máy tính cá nhân có RAM/VRAM giới hạn, làm sao để chặn các ngữ cảnh quá dài khiến LLM bị tràn bộ nhớ hoặc làm treo máy?

## 2. Cơ sở lý thuyết và Kỹ thuật cốt lõi (Fundamental Technique)

Để giải quyết các bài toán trên, dự án áp dụng kiến trúc phân tách trách nhiệm rõ ràng thông qua hai bộ khung chính:
- **LangChain:** Đóng vai trò là Lớp trừu tượng hóa (Abstraction Layer) cho mô hình. Nó cung cấp các giao diện chuẩn để gọi mô hình, định dạng prompt, và phân tích cú pháp đầu ra (Output Parsing) thành JSON.
- **LangGraph:** Đóng vai trò là Bộ điều phối luồng có trạng thái (Stateful Workflow Orchestrator). Nó định nghĩa các Agent như những Node trong một đồ thị toán học, kiểm soát hướng đi của dữ liệu và lưu lại trạng thái sau mỗi bước.

### 2.1. So sánh vai trò của các framework trong hệ thống
Một điểm thường bị nhầm lẫn là coi LangChain như "bộ não điều phối". Bảng dưới đây phân định rõ ranh giới trách nhiệm:

| Tiêu chí | LangChain | LangGraph | Ollama | SurrealDB |
| --- | --- | --- | --- | --- |
| **Nhiệm vụ chính** | Chuẩn hóa giao diện gọi mô hình, cấu trúc prompt và tin nhắn. | Quản lý vòng đời chạy của Agent, chuyển bước giữa các Node, lưu checkpoint. | Thực thi mô hình LLM và Embedding cục bộ ngoại tuyến. | Lưu trữ dữ liệu quan hệ, vector embedding và LangGraph checkpoints. |
| **Dạng dữ liệu sở hữu** | Prompt templates, Message objects. | Graph State (Trạng thái đồ thị tạm thời). | Trọng số mô hình (Model weights). | Dữ liệu persistent (Notebook, Source, Note, Logs). |
| **Quyết định điều hướng** | Không điều hướng. | Điều hướng dựa trên Cạnh có điều kiện (Conditional edges). | Không điều hướng. | Không điều hướng. |
| **Bản chất thực thi** | Đồng bộ / Bất đồng bộ qua API wrapper. | Đồ thị có trạng thái (Stateful Graph). | Trình suy luận mô hình (Inference Engine). | Hệ quản trị cơ sở dữ liệu đa mô hình. |

## 3. Hiện thực trong Codebase (Codebase Implementation Path)

### 3.1. LangChain: Lớp Trừu tượng hóa Mô hình
Trong codebase, LangChain **không** điều phối ứng dụng. Vai trò của nó được giới hạn ở biên giao tiếp:
1. **Trừu tượng hóa việc gọi LLM:** Dùng interface `BaseChatModel` (`my_notebook/ai/models.py`) để bọc endpoint của Ollama, giúp code không bị phụ thuộc vào API cụ thể.
2. **Đóng gói tin nhắn cấu trúc:** Sử dụng `SystemMessage` cho các chỉ thị đóng và `HumanMessage` cho input người dùng.
3. **Phân tích cú pháp đầu ra:** Dùng `PydanticOutputParser` hoặc `JsonOutputParser` để ép kiểu trả về (ví dụ, ép Ask Graph trả về danh sách search terms thay vì văn bản thường).

### 3.2. Cấp phát và Quản lý Mô hình (Model Discovery)
Mô-đun `my_notebook/ai/models.py` chịu trách nhiệm tìm kiếm các provider khả dụng. Cấu hình `allow_external_providers = False` đóng vai trò là ranh giới an toàn chặn đứng mọi nỗ lực gọi mô hình qua internet, ép hệ thống sử dụng Ollama nội bộ (`localhost:11434`).

### 3.3. Luồng Podcast
`api/podcast_service.py` là service bất đồng bộ trực tiếp, không phải LangGraph. UI gửi `notebook_id` riêng biệt; service tải đầy đủ `Source`/`Note` của notebook (hoặc ID Context Pack nếu được gọi qua API), redact dữ liệu trước khi render outline và transcript. `ModelManager` trả Esperanto `LanguageModel`, vì vậy service phải chuyển nó bằng `to_langchain()` trước khi gọi `ainvoke()` theo interface LangChain. Parser nhận chuỗi, structured content parts và object JSON native từ provider; sau đó chuẩn hóa một số shape hợp lệ thường gặp như root array hoặc object lồng `outline` / `transcript` trước khi bắt buộc object cuối cùng có `segments` hoặc `transcript`.

Tiến trình theo các stage tải ngữ cảnh/model, sinh và parse outline, sinh và parse transcript, rồi lưu. Với `langchain_google_genai`, service yêu cầu `response_mime_type="application/json"` và JSON Schema riêng cho outline/transcript; model local không nhận option này để giữ tương thích. Khi parse JSON thất bại hoặc root key sai shape, service thực hiện đúng một lần repair retry: nó gửi lại raw output vừa sinh cho cùng model và yêu cầu trả về duy nhất object JSON hợp lệ, không markdown hay lời giải thích. Nếu lần retry này vẫn thất bại, record episode được chuyển sang thông báo `Lỗi sinh nội dung: ...` tương ứng stage. Log chỉ giữ ID, stage và loại exception; không ghi raw output, prompt hay exception detail từ provider. UI nhận cả record lỗi cũ và mới, nên không hiển thị nhầm lỗi thành trạng thái “đang chuẩn bị”.

Audio chỉ được yêu cầu sau khi transcript đã tồn tại. `generate_episode_audio()` dùng Gemini TTS `gemini-3.1-flash-tts-preview` qua Esperanto, tạo WAV 24 kHz. Với một speaker, service gọi single-speaker TTS; với hai speaker, nó gọi multi-speaker TTS và chuyển transcript có nhãn speaker. Gemini TTS hiện là Preview, giới hạn multi-speaker ở hai người và có thể giảm độ ổn định ở output dài; profile nhiều hơn hai speaker bị từ chối rõ ràng thay vì gán sai giọng.

### 3.4. Trình bày câu trả lời Chat

Endpoint hỏi đáp notebook vẫn yêu cầu citation ID trong câu để backend kiểm chứng nguồn. `frontend/src/lib/assistant-answer.ts` tách các ID này khỏi văn bản hiển thị và giữ chúng thành citation metadata; `AssistantAnswer.tsx` render heading, bullet, bold và công thức LaTex đơn giản bằng React text nodes. Vì không dùng `dangerouslySetInnerHTML`, câu trả lời mô hình không thể chèn HTML chạy trong browser. Chip citation bên dưới câu trả lời giữ liên kết sang Source/Note đã chọn.

Prompt hỏi đáp yêu cầu câu trả lời dài dùng hệ phân cấp Markdown `#`, `##`, `###`, danh sách, bước đánh số và `---` giữa phần lớn. Nội dung suy luận ngoài tài liệu được đặt trong mục “Gợi ý bổ sung từ AI” và phải nêu rõ không thuộc nguồn. Renderer phân biệt các cấp heading, divider, ordered list và bullet list, nên cấu trúc này hiển thị như một tài liệu thay vì một đoạn văn dài.

### 3.5. Các Luồng Công việc LangGraph đã định nghĩa
Hệ thống quản lý 6 loại đồ thị (Graph) chính, đặt tại `my_notebook/graphs/`:
- `source_graph`: Trích xuất nội dung nguồn và kích hoạt vector hóa.
- `ask_graph`: Lập chiến lược tìm kiếm, truy xuất ngữ cảnh và sinh câu trả lời.
- `personal_agent_graph`: Chạy các Recipe tự động trên nội dung được đóng gói (Context Pack).
- `multi_agent_graph`: Phân rã thành nhóm AI làm việc cùng nhau (Researcher, Critic, Writer).

## 4. Luồng dữ liệu (Data Flow)

Để minh họa vòng đời một tác vụ, dưới đây là sơ đồ luồng dữ liệu khi một Node trong LangGraph kích hoạt quy trình gọi LLM cục bộ (End-to-End Model Call Flow):

```mermaid
flowchart TD
    Node[1. Đồ thị kích hoạt Node] --> Prompt[2. Nạp và Render Prompt Template]
    Prompt --> Gate{3. Quét Privacy & Cấu hình Gate}
    Gate -->|Bị chặn / Secret| Block[3a. Hủy tác vụ & Báo lỗi bảo mật]
    Gate -->|An toàn / Redacted| Provision[4. provision_langchain_model]
    Provision -->|Tạo client ChatModel| LangChain[5. LangChain ChatModel Interface]
    LangChain -->|Gửi API request cục bộ| Ollama[6. Ollama Service - localhost:11434]
    Ollama -->|Sinh văn bản thô| LangChain
    LangChain --> Parser[7. Output Parser / Citation Extractor]
    Parser --> State[8. Cập nhật kết quả vào Graph State]
```

Luồng này bảo đảm rằng mọi lệnh gọi mô hình đều phải đi qua `Privacy Gate` (bước 3) trước khi rời khỏi hệ thống và dữ liệu kết quả luôn được phân tích cú pháp (bước 7) trước khi trả về luồng chính.

## 5. Kết quả đạt được (Achieved Result)

- Hệ thống đã phân rã thành công logic điều phối trạng thái (LangGraph) ra khỏi logic gọi mô hình (LangChain), tạo ra kiến trúc sạch và dễ bảo trì.
- Các Workflow AI phức tạp đã có thể vận hành trơn tru với các mô hình kích thước nhỏ (Local LLMs) thông qua các lớp bảo vệ (Parser, Privacy Gate).
- Tất cả các tác vụ đều lưu lại Trace Metadata (như model_id, lượng token tiêu thụ, số bước đồ thị đã qua) để phục vụ quá trình audit.

## 6. Giới hạn và Hướng phát triển (Limitations/Future Work)

- **Trạng thái phình to (State Bloat):** Các đồ thị phức tạp như `Ask Graph` với nhiều nhánh tìm kiếm song song có xu hướng tích lũy một lượng lớn dữ liệu trong `Graph State`. Hiện tại chưa có chính sách tự động dọn dẹp (State Pruning), dẫn đến nguy cơ tiêu tốn RAM theo thời gian.
- **Tính tuân thủ Schema của Local LLM:** Các mô hình LLM nhỏ chạy cục bộ rất dễ sinh ra JSON bị lỗi (thiếu dấu ngoặc, thêm chữ bình luận bên ngoài JSON). Codebase hiện đã có normalization cho một số shape JSON phổ biến và một vòng repair retry duy nhất cho podcast outline/transcript, nhưng chưa có self-correction loop dùng chung cho toàn bộ graph/service AI khác.
- **Thiếu Hàng đợi Suy luận toàn cục (Global Inference Queue):** Khi người dùng kích hoạt nhiều recipe hoặc hỏi đáp cùng lúc, nhiều luồng LangGraph gọi đồng thời vào Ollama. Việc này làm nghẽn GPU/CPU và giảm tokens/second nghiêm trọng. Cần xây dựng hàng đợi để đưa LLM về chế độ xử lý tuần tự (Sequential Execution) trên phần cứng hạn chế.
