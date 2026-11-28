# 02. Chuyên đề: Quy trình Sinh Nội dung AI, Tóm tắt, Kịch bản và Tổng hợp Tiếng nói (Podcast TTS) trong My Notebook

---

## 1. Tổng quan Kiến trúc Sinh Nội dung AI (AI Generation Architecture)

Trong hệ thống **My Notebook**, các tính năng sinh nội dung AI đóng vai trò cốt lõi trong việc biến tri thức cá nhân thô (văn bản, PDF, ghi chú, trang web) thành các sản phẩm tri thức có cấu trúc và có giá trị cao. Kiến trúc sinh nội dung của hệ thống được chia làm bốn nhóm chức năng chính:

1. **Sinh văn bản AI có chứng cứ (Grounded Text Generation):** Xử lý câu hỏi tự do của người dùng qua đồ thị `Ask Graph`, kết hợp truy xuất tri thức liên quan (`vector_search`), ước lượng token (`Context Pack`) và kiểm tra trích dẫn (`Citation validation`).
2. **Sinh tóm tắt và biến đổi nguồn (Summarization & Transformation):** Trích xuất các ý chính (insights), tạo tóm tắt tổng quan hoặc chuyển đổi định dạng văn bản theo các công thức có sẵn (Recipes) thông qua `Transformation Graph`.
3. **Sinh kịch bản đa phân đoạn (Multi-segment Script Generation):** Tự động phân tích ngữ cảnh để tạo khung nội dung (Outline) và sinh kịch bản đối thoại/đơn thoại chi tiết (Transcript) cho tập Podcast thông qua mẫu Jinja2 templates có cấu trúc JSON nghiêm ngặt.
4. **Tổng hợp âm thanh Podcast (Audio Synthesis / TTS):** Chuyển đổi kịch bản thoại thành tệp âm thanh đa người nói (Multi-speaker Audio) bằng mô hình Google Gemini TTS (`gemini-3.1-flash-tts-preview`), lưu trữ tệp `.wav` artifacts và phục vụ stream qua REST API.

---

### Sơ đồ Luồng Tổng quát từ Request đến Output Audio/Text

```mermaid
flowchart TD
    subgraph Client["Lớp Giao diện / API Client"]
        REQ[User Request / Client API Call]
    end

    subgraph ServiceLayer["Lớp Dịch vụ & Xử lý Bất đồng bộ (Service & Async Layer)"]
        POST_POD[api/routers/podcast.py]
        POD_SVC[api/podcast_service.py]
        CP_SVC[api/context_pack_service.py]
        ASK_SVC[api/routers/chat.py]
        TRANS_SVC[api/routers/transformations.py]
        BG_TASK[asyncio.create_task / Background Task]
    end

    subgraph PromptEngine["Động cơ Prompt & Mẫu Cấu trúc (Prompt Engine)"]
        JINJA_OUT[prompts/podcast/outline.jinja]
        JINJA_TR[prompts/podcast/transcript.jinja]
        JINJA_ASK[prompts/ask/*]
        PROMPTER[ai_prompter.Prompter Engine]
    end

    subgraph GraphLayer["Lớp Điều phối Đồ thị AI (LangGraph / LangChain Execution)"]
        ASK_GRAPH[my_notebook/graphs/ask.py]
        TRANS_GRAPH[my_notebook/graphs/transformation.py]
        PRIV_GATE[my_notebook/utils/privacy_scan.py]
        MODEL_PROV[my_notebook/ai/provision.py]
    end

    subgraph AI_Engine["Động cơ Trí tuệ Nhân tạo (AI & TTS Engine)"]
        LLM[Local / Remote Chat LLM]
        TTS[Google Gemini TTS Engine]
    end

    subgraph ArtifactStorage["Lớp Lưu trữ & Artifacts"]
        DB[(SurrealDB Record: Episode / Source Insight / Note)]
        AUDIO_FILE[./data/podcasts/*.wav Artifact File]
    end

    REQ -->|POST /api/podcast/episodes| POST_POD
    POST_POD --> POD_SVC
    POD_SVC --> BG_TASK
    BG_TASK -->|1. Build Context| CP_SVC
    BG_TASK -->|2. Privacy Scan| PRIV_GATE
    BG_TASK -->|3. Render Prompt| PROMPTER
    JINJA_OUT --> PROMPTER
    JINJA_TR --> PROMPTER
    PROMPTER --> MODEL_PROV
    MODEL_PROV --> LLM
    LLM -->|JSON Response| POD_SVC
    POD_SVC -->|4. Save Transcript| DB
    POD_SVC -->|5. Privacy Scan & TTS| PRIV_GATE
    PRIV_GATE --> TTS
    TTS --> AUDIO_FILE
    POD_SVC -->|6. Save Audio Filename| DB
```

---

## 2. Sinh Văn bản AI & Quản lý Ngữ cảnh (Ask Graph, Context Pack, Prompt Composition)

### 2.1. Đồ thị Hỏi đáp Đa bước (`Ask Graph`)

Tính năng hỏi đáp tự do trên tri thức cá nhân được quản lý bởi LangGraph StateGraph định nghĩa trong [`my_notebook/graphs/ask.py`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/graphs/ask.py#L1-L200). Đồ thị này thực hiện chiến lược **Map-Reduce / Query Decomposition** qua 3 node chính:

1. **Node `agent` / `call_model_with_messages` ([`my_notebook/graphs/ask.py:L53-L93`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/graphs/ask.py#L53-L93)):**
   - Phân tích câu hỏi của người dùng và lập chiến lược tìm kiếm (`Strategy`).
   - Sử dụng `PydanticOutputParser(pydantic_object=Strategy)` để ép kiểu cấu trúc đầu ra chứa mảng các truy vấn tìm kiếm nhỏ (`Search(term, instructions)`).
   - Kiểm tra Chốt chặn Bảo mật (`enforce_model_call_policy`) trước khi gọi LLM.
2. **Node `provide_answer` ([`my_notebook/graphs/ask.py:L109-L147`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/graphs/ask.py#L109-L147)):**
   - Được kích hoạt song song qua LangGraph `Send` API ([`my_notebook/graphs/ask.py:L95-L107`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/graphs/ask.py#L95-L107)) cho từng từ khóa tìm kiếm.
   - Gọi `vector_search(term, limit=10)` để tìm kiếm các văn bản tương đồng trong SurrealDB.
   - Gửi ngữ cảnh trích xuất tới mô hình để tạo các câu trả lời thành phần kèm theo danh sách `context_ids`.
3. **Node `write_final_answer` ([`my_notebook/graphs/ask.py:L149-L189`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/graphs/ask.py#L149-L189)):**
   - Tổng hợp toàn bộ câu trả lời phân đoạn và ngữ cảnh thu được.
   - Render prompt `ask/final_answer` để LLM viết câu trả lời hoàn chỉnh có đính kèm thẻ trích dẫn dạng `[source:id]`.
   - Kiểm tra tính toàn vẹn của trích dẫn bằng `validate_citations(final_content, context_ids)` ([`my_notebook/utils/citations.py`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/utils/citations.py)). Nếu trích dẫn không hợp lệ, hệ thống từ chối đầu ra nhằm đảm bảo không sinh thông tin bịa đặt (hallucination).

### 2.2. Gom nhóm Ngữ cảnh & Giới hạn Token (`Context Pack Service`)

Để tránh hiện tượng tràn cửa sổ ngữ cảnh (Context Window) của LLM cục bộ, hệ thống cung cấp khái niệm **Context Pack** quản lý trong [`api/context_pack_service.py`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/api/context_pack_service.py#L1-L82):

- **Hợp nhất nguồn dữ liệu (`create_context_pack`, [`api/context_pack_service.py:L7-L36`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/api/context_pack_service.py#L7-L36)):** Cho phép người dùng gom nhóm các `source_ids` và `note_ids` cụ thể thành một gói ngữ cảnh làm việc.
- **Ước lượng Dung lượng Token (`calculate_context_pack_tokens`, [`api/context_pack_service.py:L60-L81`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/api/context_pack_service.py#L60-L81)):** Đọc toàn bộ `full_text` của các nguồn và `content` của các ghi chú, sau đó tính toán tổng số token bằng `token_count()` ([`my_notebook/utils/token_utils.py`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/utils/token_utils.py)).
- **Chính sách Quyền riêng tư của Provider (`provider_allowed_modes`):** Mặc định gói ngữ cảnh chỉ được phép chạy trên chế độ `local` hoặc `private-lan`, ngăn chặn việc tự động đẩy dữ liệu riêng tư lên các mô hình Cloud công cộng.

### 2.3. Trình Quản lý Prompt (`Prompter Engine`)

Tất cả các prompt trong hệ thống được quản lý tách biệt khỏi mã nguồn Python dưới dạng file mẫu Jinja2 (`.jinja`) trong thư mục `prompts/`. Lớp `Prompter` (`ai_prompter.Prompter`) chịu trách nhiệm render dữ liệu vào template, giúp dễ dàng tinh chỉnh chỉ dẫn cho LLM mà không ảnh hưởng tới logic điều khiển của ứng dụng.

---

## 3. Pipeline Sinh Tóm tắt & Biến đổi Nguồn (Summarization & Source Transformation)

### 3.1. Đồ thị Biến đổi Nguồn (`Transformation Graph`)

Chức năng tóm tắt và trích xuất tri thức từ tài liệu đầu vào được thực thi thông qua đồ thị LangGraph trong [`my_notebook/graphs/transformation.py`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/graphs/transformation.py#L1-L86).

Quy trình xử lý biến đổi diễn ra như sau:

```text
Source Document / Text Input 
   │
   ▼
Transformation Prompt Composition (DefaultPrompts + transformation.prompt)
   │
   ▼
Privacy Gate Scan (enforce_model_call_policy)
   │
   ▼
LangChain Model Execution (provision_langchain_model, max_tokens=8192)
   │
   ▼
Thinking Redaction & Content Cleaning (clean_thinking_content)
   │
   ▼
Persist Insight to Source (source.add_insight)
```

- **Cấu trúc Trạng thái (`TransformationState`, [`my_notebook/graphs/transformation.py:L17-L22`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/graphs/transformation.py#L17-L22)):**
  ```python
  class TransformationState(TypedDict):
      input_text: str
      source: Optional[Source]
      transformation: Transformation
      output: str
  ```
- **Thực thi Biến đổi (`run_transformation`, [`my_notebook/graphs/transformation.py:L24-L80`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/graphs/transformation.py#L24-L80)):**
  1. Lấy nội dung từ `input_text` hoặc `source.full_text` (dòng 32-33).
  2. Nạp prompt chỉ dẫn từ đối tượng `Transformation` và render qua `Prompter` (dòng 34-43).
  3. Gọi `enforce_model_call_policy` để kiểm tra rò rỉ thông tin nhạy cảm trước khi gửi tới LLM (dòng 47-54).
  4. Khởi tạo mô hình qua `provision_langchain_model` với `max_tokens=8192` (dòng 55-60).
  5. Loại bỏ các thẻ suy luận nội tâm `<think>...</think>` của các mô hình như DeepSeek R1 bằng `clean_thinking_content` (dòng 65-66).
  6. Lưu trực tiếp kết quả vào danh sách `insights` của đối tượng `Source` thông qua `source.add_insight(transformation.title, cleaned_content)` (dòng 68-69).

---

## 4. Sinh Kịch bản Podcast Đa Phân đoạn (Podcast Outline & Transcript Generation)

Quy trình sinh nội dung Podcast được xử lý bất đồng bộ trong [`api/podcast_service.py`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/api/podcast_service.py#L1-L779) và được kích hoạt từ API Endpoint `/api/podcast/episodes` trong [`api/routers/podcast.py`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/api/routers/podcast.py#L70-L100).

### 4.1. Khởi tạo và Quản lý Tiến trình Bất đồng bộ

Khi người dùng gửi yêu cầu sinh Podcast:
1. Endpoint `create_podcast_episode` ([`api/podcast_service.py:L464-L514`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/api/podcast_service.py#L464-L514)) nạp cấu hình `EpisodeProfile` và `SpeakerProfile` từ SurrealDB.
2. Hệ thống tạo một bản ghi `Episode` mới với trạng thái nội dung `"Đang khởi tạo..."`.
3. Khởi chạy một Background Task độc lập bằng `asyncio.create_task(generate_podcast_content_task(episode.id, context_pack_id, notebook_id))` (dòng 510-512) để tránh làm nghẽn HTTP response.

### 4.2. Giai đoạn 1: Sinh Khung Nội dung Podcast (Outline Generation)

Trong hàm `generate_podcast_content_task` ([`api/podcast_service.py:L516-L704`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/api/podcast_service.py#L516-L704)):

1. **Trích xuất Ngữ cảnh (`_build_podcast_context`, [`api/podcast_service.py:L405-L435`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/api/podcast_service.py#L405-L435)):** Thu thập toàn bộ nội dung văn bản từ các `Source` và `Note` thuộc `ContextPack` hoặc `Notebook` được chỉ định.
2. **Làm sạch Bảo mật (`redact_text_for_privacy`, [`api/podcast_service.py:L546-L547`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/api/podcast_service.py#L546-L547)):** Loại bỏ tất cả các API key, mật khẩu, và dữ liệu cá nhân nhạy cảm khỏi `context_text` và `briefing` trước khi gửi tới LLM.
3. **Render Prompt Outline (`prompts/podcast/outline.jinja`, [`prompts/podcast/outline.jinja:L1-L88`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/prompts/podcast/outline.jinja#L1-L88)):**
   - Truyền dữ liệu `briefing`, `context`, `speakers`, và `num_segments` (mặc định là 5 phân đoạn).
   - Prompt quy định cấu trúc đầu ra JSON bắt buộc:
     ```json
     {
       "segments": [
         {"name": "[Tên phân đoạn]", "description": "[Mô tả chi tiết]", "size": "short|medium|long"}
       ]
     }
     ```
4. **Gửi LLM và Tự động Kiểm định / Sửa lỗi JSON:**
   - Hàm `_invoke_podcast_json` ([`api/podcast_service.py:L273-L316`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/api/podcast_service.py#L273-L316)) thực thi gọi mô hình kèm theo JSON Schema Validation (`_OUTLINE_RESPONSE_SCHEMA`, lines 31-48).
   - Nếu LLM sinh ra văn bản bị cắt ngắn do hết token max output, hàm `repair_truncated_json` ([`api/podcast_service.py:L114-L163`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/api/podcast_service.py#L114-L163)) sẽ tự động cân bằng các dấu ngoặc `{}` và `[]` cũng như dấu ngoặc kép `"` để phục hồi đối tượng JSON hợp lệ.
   - Nếu phản hồi vẫn vi phạm schema, hệ thống thực hiện **Retry tự động 1 lần** kèm theo prompt sửa lỗi chi tiết (lines 296-315).
5. **Cập nhật Trạng thái:** Lưu kết quả `outline` vào DB và cập nhật trạng thái `content = "Đang sinh kịch bản thoại..."`.

### 4.3. Giai đoạn 2: Sinh Kịch bản Thoại Chi tiết (Transcript Generation)

Sau khi có outline, hệ thống tiến hành duyệt từng phân đoạn (`segment`) để sinh hội thoại chi tiết (lines 605-667):

1. **Duyệt Phân đoạn & Render Prompt Transcript (`prompts/podcast/transcript.jinja`, [`prompts/podcast/transcript.jinja:L1-L140`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/prompts/podcast/transcript.jinja#L1-L140)):**
   - Truyền `briefing`, `context`, `speakers`, `outline`, `segment` hiện tại và toàn bộ `transcript` đã sinh từ các phân đoạn trước đó (để đảm bảo tính liên tục của cuộc hội thoại).
   - Flag `is_final` được bật ở phân đoạn cuối cùng để thúc đẩy LLM đưa ra kết luận và lời chào kết thúc.
   - Hỗ trợ cả 2 kịch bản: **Solo Podcast** (1 speaker) và **Multi-speaker Podcast** (2+ speakers).
2. **Ép kiểu JSON Schema Transcript (`_TRANSCRIPT_RESPONSE_SCHEMA`, [`api/podcast_service.py:L49-L65`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/api/podcast_service.py#L49-L65)):**
   ```json
   {
     "transcript": [
       {"speaker": "Người dẫn 1", "dialogue": "Lời thoại..."},
       {"speaker": "Người dẫn 2", "dialogue": "Lời thoại..."}
     ]
   }
   ```
3. **Nối Kịch bản & Lưu trữ:** Nối từng lời thoại vào mảng `full_transcript`. Cuối cùng, tổng hợp toàn bộ transcript thành văn bản Markdown chuẩn (`**[Speaker]**: [Dialogue]\n\n`) và cập nhật vào `episode.content` trong SurrealDB (lines 669-681).

---

## 5. Quy trình Tổng hợp Âm thanh Podcast từ TTS (Audio Synthesis & Artifact Management)

Khi kịch bản văn bản đã được khởi tạo hoàn tất, người dùng hoặc hệ thống kích hoạt chức năng sinh file âm thanh thông qua hàm `generate_episode_audio` ([`api/podcast_service.py:L705-L767`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/api/podcast_service.py#L705-L767)).

### 5.1. Quy trình Chuẩn hóa Kịch bản & Ánh xạ Giọng thoại (Voice Mapping)

```text
Full Transcript JSON 
   │
   ▼
_normalize_dialogues_and_speaker_configs()
   ├── Match speaker names with SpeakerProfile
   └── Map voices: ["Puck", "Kore", "Charon", "Fenrir", "Aoede"]
   │
   ▼
_format_transcript_for_tts() -> Format script with 'Speaker: Dialogue'
   │
   ▼
Privacy Gate Scan (scan_text_for_privacy) -> Block if secret detected!
   │
   ▼
Gemini TTS Synthesis (AIFactory.create_text_to_speech)
   ├── Solo: agenerate_speech(script, voice)
   └── Multi: agenerate_multi_speaker_speech(script, speaker_configs)
   │
   ▼
Save Artifact File (./data/podcasts/{episode_id}.wav) & Update DB record
```

1. **Chuẩn hóa Giọng thoại (`_normalize_dialogues_and_speaker_configs`, [`api/podcast_service.py:L336-L402`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/api/podcast_service.py#L336-L402)):**
   - Đọc danh sách diễn giả từ `speaker_profile` của tập podcast.
   - Đối chiếu các tên diễn giả xuất hiện trong `dialogues` với danh sách giọng thoại được hỗ trợ bởi Google TTS (`_VALID_GOOGLE_VOICES = {"Puck", "Charon", "Kore", "Fenrir", "Aoede"}`).
   - Gán giọng mặc định (`"Kore"`, `"Puck"`) nếu tên diễn giả không có giọng chỉ định.
2. **Định dạng Văn bản TTS (`_format_transcript_for_tts`, [`api/podcast_service.py:L318-L331`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/api/podcast_service.py#L318-L331)):**
   - Chuyển đổi mảng đối thoại JSON thành văn bản có cấu trúc:
     ```text
     TTS the following podcast transcript exactly. Do not read this instruction aloud.

     ### TRANSCRIPT
     Speaker 1: Dialogue content...
     Speaker 2: Dialogue content...
     ```

### 5.2. Chốt chặn Bảo mật & Thực thi Tổng hợp Âm thanh (TTS Execution)

1. **Privacy Gate Quét An toàn Kịch bản ([`api/podcast_service.py:L727-L729`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/api/podcast_service.py#L727-L729)):**
   ```python
   privacy_scan = scan_text_for_privacy(script)
   if not privacy_scan["safe"]:
       raise SecurityError("Privacy Gate chặn gửi kịch bản có thông tin nhạy cảm tới Gemini TTS.")
   ```
   Nếu kịch bản vô tình vướng phải các chuỗi mật khẩu, token hoặc thông tin bí mật, Privacy Gate sẽ ngăn chặn lệnh gọi API tới Google Cloud Gemini TTS.
2. **Cấp phát Mô hình TTS qua Esperanto AIFactory ([`api/podcast_service.py:L737-L752`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/api/podcast_service.py#L737-L752)):**
   - Nạp API Key qua `provision_provider_keys("google")`.
   - Khởi tạo TTS Model:
     ```python
     tts_model = AIFactory.create_text_to_speech(
         provider="google",
         model_name=GOOGLE_TTS_MODEL, # "gemini-3.1-flash-tts-preview"
         config={},
     )
     ```
   - Nếu là **Đơn thoại (Solo)**: Gọi `await tts_model.agenerate_speech(script, speaker_configs[0]["voice"], output_file=audio_path)`.
   - Nếu là **Đa thoại (Multi-speaker)**: Gọi `await tts_model.agenerate_multi_speaker_speech(script, speaker_configs=speaker_configs, output_file=audio_path)`.

### 5.3. Quản lý Artifact và Phục vụ File Âm thanh (Audio File Serving)

1. **Lưu trữ Artifact:** Tệp âm thanh sinh ra được ghi trực tiếp vào đĩa cứng tại đè đường dẫn `./data/podcasts/{episode_id_cleaned}.wav` ([`api/podcast_service.py:L733-L734`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/api/podcast_service.py#L733-L734)).
2. **Cập nhật Cơ sở dữ liệu:** Cập nhật trường `audio_file = filename` trong bản ghi `Episode` tại SurrealDB (lines 756-759).
3. **Phục vụ File qua Stream API (`get_episode_audio_file`, [`api/podcast_service.py:L768-L779`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/api/podcast_service.py#L768-L779)):**
   - Phục vụ tệp cho giao diện Frontend qua FastAPI `FileResponse`:
     ```python
     return FileResponse(
         path=audio_path,
         media_type="audio/wav",
         filename=f"podcast_{episode_id.split(':')[-1]}.wav"
     )
     ```

---

## 6. Sơ đồ Luồng Dữ liệu Chi tiết (End-to-End Sequence Diagram)

```mermaid
sequenceDiagram
    autonumber
    actor User as Người dùng / UI Cockpit
    participant Router as api/routers/podcast.py
    participant Svc as api/podcast_service.py
    participant DB as SurrealDB Repository
    participant Gate as Privacy Gate (privacy_scan)
    participant Prompter as ai_prompter (Jinja2)
    participant LLM as Language Model (Local/Cloud)
    participant TTS as Google Gemini TTS Engine
    participant FS as Local File System (./data/podcasts)

    User->>Router: POST /api/podcast/episodes (profile_id, briefing, context_pack_id)
    Router->>Svc: create_podcast_episode()
    Svc->>DB: Save new Episode record (content="Đang khởi tạo...")
    Svc-->>Router: Return Episode object
    Router-->>User: HTTP 200 OK (Episode created, status=processing)

    Note over Svc: Background Task: generate_podcast_content_task()
    Svc->>Svc: _build_podcast_context() -> Fetch Sources & Notes
    Svc->>Gate: redact_text_for_privacy(context & briefing)
    Gate-->>Svc: Cleaned Context & Briefing

    Svc->>Prompter: Render prompts/podcast/outline.jinja
    Prompter-->>Svc: Rendered Outline Prompt
    Svc->>LLM: _invoke_podcast_json(SystemMessage, HumanMessage)
    LLM-->>Svc: JSON Outline (segments)
    Svc->>Svc: parse_llm_json() / repair_truncated_json()
    Svc->>DB: UPDATE Episode SET outline = outline_json

    loop Duyệt từng Segment trong Outline
        Svc->>Prompter: Render prompts/podcast/transcript.jinja
        Prompter-->>Svc: Rendered Segment Transcript Prompt
        Svc->>LLM: _invoke_podcast_json(SystemMessage, HumanMessage)
        LLM-->>Svc: JSON Segment Transcript
        Svc->>DB: UPDATE Episode SET content = "Đang sinh phân đoạn X/Y..."
    end

    Svc->>Svc: Nối full_transcript & format Markdown
    Svc->>DB: UPDATE Episode SET content = markdown_content

    Note over User,Svc: Người dùng kích hoạt sinh Audio hoặc Tự động kích hoạt
    User->>Router: POST /api/podcast/episodes/{id}/audio
    Router->>Svc: generate_episode_audio(episode_id)
    Svc->>Svc: _normalize_dialogues_and_speaker_configs()
    Svc->>Svc: _format_transcript_for_tts()
    Svc->>Gate: scan_text_for_privacy(script)
    Gate-->>Svc: Safe = True

    Svc->>TTS: agenerate_multi_speaker_speech(script, speaker_configs)
    TTS->>FS: Write WAV file to ./data/podcasts/{episode_id}.wav
    Svc->>DB: UPDATE Episode SET audio_file = filename
    Svc-->>Router: Return {"status": "success", "audio_file": filename}
    Router-->>User: Audio Generation Completed

    User->>Router: GET /api/podcast/episodes/{id}/audio
    Router->>Svc: get_episode_audio_file(episode_id)
    Svc->>FS: Read ./data/podcasts/{episode_id}.wav
    Svc-->>User: Stream FileResponse (audio/wav)
```

---

## 7. Bảng Ánh xạ Mã nguồn Chi tiết (Source Code Traceability Matrix)

Below is the complete mapping of functions, classes, prompt files, and exact line numbers implementing AI text generation, summarization, script generation, and TTS synthesis in the codebase:

| Thành phần / Chức năng | Đường dẫn File Mã nguồn | Vị trí Dòng Code | Vai trò & Trách nhiệm Chính |
| --- | --- | --- | --- |
| **Ask Graph State & Strategy** | [`my_notebook/graphs/ask.py`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/graphs/ask.py) | L21 - L93 | Quản lý trạng thái đồ thị Ask, lập chiến lược phân rã câu hỏi (`Strategy`). |
| **Ask Map-Reduce Execution** | [`my_notebook/graphs/ask.py`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/graphs/ask.py) | L95 - L147 | Kích hoạt tìm kiếm vector song song (`Send`) và tạo câu trả lời thành phần. |
| **Ask Citation Validation** | [`my_notebook/graphs/ask.py`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/graphs/ask.py) | L149 - L189 | Tổng hợp câu trả lời cuối cùng và kiểm tra tính hợp lệ của thẻ trích dẫn (`Citation`). |
| **Context Pack Token Estimation** | [`api/context_pack_service.py`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/api/context_pack_service.py) | L7 - L81 | Gom nhóm chứng cứ, tính toán tổng số token và giới hạn chế độ provider. |
| **Source Transformation Graph** | [`my_notebook/graphs/transformation.py`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/my_notebook/graphs/transformation.py) | L17 - L80 | Đồ thị sinh tóm tắt / biến đổi văn bản, lọc thẻ `<think>` và lưu `insight`. |
| **Podcast Outline Prompt** | [`prompts/podcast/outline.jinja`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/prompts/podcast/outline.jinja) | L1 - L88 | Jinja template định hướng LLM sinh khung outline JSON phân đoạn Podcast. |
| **Podcast Transcript Prompt** | [`prompts/podcast/transcript.jinja`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/prompts/podcast/transcript.jinja) | L1 - L140 | Jinja template định hướng LLM sinh hội thoại/đơn thoại theo từng phân đoạn. |
| **Podcast JSON Repair & Parse** | [`api/podcast_service.py`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/api/podcast_service.py) | L114 - L235 | Phục hồi và làm sạch JSON LLM bị cắt ngắn (`repair_truncated_json`). |
| **Podcast JSON Schema Invoke** | [`api/podcast_service.py`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/api/podcast_service.py) | L273 - L316 | Đảm bảo phản hồi tuân thủ JSON schema và tự động Retry khi lỗi. |
| **Podcast Context Builder** | [`api/podcast_service.py`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/api/podcast_service.py) | L405 - L435 | Thu thập toàn bộ văn bản nguồn từ Context Pack hoặc Notebook. |
| **Podcast Episode Creation** | [`api/podcast_service.py`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/api/podcast_service.py) | L464 - L514 | Khởi tạo record `Episode` và kích hoạt Background Task sinh nội dung. |
| **Podcast Background Generation Task** | [`api/podcast_service.py`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/api/podcast_service.py) | L516 - L704 | Tiến trình sinh Outline -> Transcript -> Merge Markdown bất đồng bộ. |
| **Voice Mapping & TTS Format** | [`api/podcast_service.py`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/api/podcast_service.py) | L318 - L402 | Ánh xạ giọng thoại Google (`Puck`, `Kore`,...) và format văn bản kịch bản TTS. |
| **Gemini TTS Audio Synthesis** | [`api/podcast_service.py`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/api/podcast_service.py) | L705 - L767 | Quét Privacy Gate, gọi Gemini TTS tổng hợp WAV file và lưu DB record. |
| **Audio File Streaming** | [`api/podcast_service.py`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/api/podcast_service.py) | L768 - L779 | Phục vụ tệp âm thanh WAV qua FastAPI `FileResponse`. |
| **Podcast API Endpoints** | [`api/routers/podcast.py`](file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/api/routers/podcast.py) | L1 - L266 | REST Router quản lý sinh Podcast, kiểm tra job status và stream audio. |

---

## 8. Kết luận

Hệ thống sinh nội dung AI, tóm tắt và tổng hợp tiếng nói (Podcast TTS) trong **My Notebook** thể hiện sự kết hợp chặt chẽ giữa:
1. **Thiết kế kiểm soát ngữ cảnh & bảo mật:** Kết hợp Privacy Gate redaction và ước lượng Token Budget trước mọi lệnh gọi mô hình.
2. **Kỹ thuật điều phối đồ thị LangGraph:** Tách biệt rõ ràng giữa luồng sinh văn bản có trích dẫn (`Ask Graph`), biến đổi nội dung (`Transformation Graph`) và xử lý bất đồng bộ theo giai đoạn (Outline -> Transcript -> Audio).
3. **Tổng hợp âm thanh đa người nói hiện đại:** Sử dụng Google Gemini TTS tích hợp qua trừu tượng hóa Esperanto AIFactory, cho phép tạo các tập âm thanh chất lượng cao phục vụ trải nghiệm tri thức đa giác quan ngay tại đĩa cục bộ.
