# Chương 0: Nền tảng Trí tuệ Nhân tạo trong My Notebook

Tài liệu này không nhằm trình bày lý thuyết AI chung chung, mà tập trung giải thích các định nghĩa, kỹ thuật cốt lõi trực tiếp gắn liền với cách **My Notebook** được thiết kế và hiện thực trong mã nguồn. Mỗi khái niệm dưới đây đều đóng vai trò quan trọng trong việc vận hành hệ thống local-first.

## 1. Vì sao LLM cần ngữ cảnh ngoài?

Một Mô hình ngôn ngữ lớn (LLM) như Llama 3 hay Qwen 2 chỉ mang trong mình "tri thức tĩnh" được nén lại tại thời điểm huấn luyện. Nếu hỏi nó về một tài liệu nội bộ, một ghi chú cá nhân, hoặc một bài báo mới xuất bản hôm qua, LLM sẽ không biết và dễ rơi vào trạng thái "ảo giác" (hallucination) — sinh ra thông tin sai lệch nhưng nghe có vẻ rất thuyết phục.

**Trong project này:** Để mô hình có thể trả lời các câu hỏi về tài liệu riêng tư của người dùng mà không bị ảo giác, hệ thống không huấn luyện lại (fine-tune) mô hình. Thay vào đó, hệ thống cung cấp "ngữ cảnh ngoài" (external context) — chính là các đoạn văn bản từ tài liệu người dùng đã tải lên — vào trực tiếp câu lệnh (prompt) trước khi yêu cầu LLM trả lời.

## 2. RAG là gì và vì sao My Notebook cần RAG?

RAG (Retrieval-Augmented Generation - Sinh văn bản tăng cường truy xuất) là kỹ thuật kết nối kho dữ liệu bên ngoài với LLM.
Thay vì hỏi LLM: *"Hãy tóm tắt dự án X"*, RAG sẽ làm:
- Tìm các tài liệu liên quan đến dự án X.
- Ghép chúng vào prompt: *"Dựa trên các tài liệu sau [Nội dung tài liệu], hãy tóm tắt dự án X"*.

**Trong project này:** RAG là xương sống của tính năng Hỏi đáp (Ask/Chat). RAG được dùng để kết nối kho dữ liệu cá nhân trong SurrealDB với mô hình LLM local (Ollama). Khi người dùng đặt câu hỏi, hệ thống ưu tiên context được chọn thủ công; nếu không có, hệ thống gọi vector search trên các embedding đã lưu. Kỹ thuật này giúp hệ thống luôn hoạt động dựa trên chứng cứ thực tế.

## 3. NLP preprocessing trong project gồm những bước nào?

Xử lý ngôn ngữ tự nhiên (NLP) tiền xử lý là bước làm sạch văn bản thô để máy tính dễ dàng phân tích hơn trước khi đưa vào các thuật toán AI phức tạp.

**Trong project này:** NLP preprocessing được hiện thực ở thư viện `content-core` và các module tiện ích. Quá trình này bao gồm:
- **Trích xuất văn bản (Text extraction):** Đọc chữ từ file PDF, DOCX, hoặc bóc tách HTML từ URL (bỏ qua quảng cáo, menu).
- **Làm sạch (Sanitization):** Xóa các khoảng trắng thừa, ký tự ẩn, chuẩn hóa unicode.
- **Đếm token (Token counting):** Sử dụng các thuật toán như `tiktoken` để ước tính độ dài của văn bản, đảm bảo dữ liệu không bị tràn bộ nhớ khi đưa vào LLM.

## 4. Chunking là gì và vì sao không thể đưa toàn bộ tài liệu vào LLM?

LLM có một giới hạn gọi là "cửa sổ ngữ cảnh" (Context Window), quy định số lượng token (từ/cụm từ) tối đa nó có thể đọc cùng lúc. Hơn nữa, việc đẩy một cuốn sách 500 trang vào LLM cục bộ trên máy tính cá nhân sẽ gây tràn RAM/VRAM và khiến mô hình phản hồi cực kỳ chậm.

**Trong project này:** Chunking (chia nhỏ văn bản) được hiện thực trong các background job (Data pipeline). Sau khi tài liệu được trích xuất (full_text), hệ thống sử dụng `RecursiveCharacterTextSplitter` (của LangChain) để cắt văn bản thành các "chunk" (khoảng 300-500 từ). Các chunk này được cắt sao cho có độ rải lặp (overlap) nhỏ ở hai đầu để không làm đứt gãy ý nghĩa của một câu đang nói dở.

## 5. Embedding là gì và vì sao dùng vector search?

Máy tính không hiểu chữ "apple", nó chỉ hiểu các con số. Embedding là quá trình dùng một mô hình AI để chuyển một đoạn văn bản (chunk) thành một danh sách các số thực (vector) — ví dụ một mảng gồm 1024 con số. Nhờ toán học, các đoạn văn có ý nghĩa tương tự nhau sẽ sinh ra các vector nằm gần nhau trong không gian đa chiều.

**Trong project này:** Embedding không được dùng như một kỹ thuật độc lập, mà là bước trung gian trong pipeline RAG. Mỗi chunk văn bản được gửi qua Ollama (sử dụng mô hình như `nomic-embed-text`) để biến thành vector. Sau đó, vector này được lưu vào bảng `source_embedding` trong SurrealDB để phục vụ truy xuất ngữ nghĩa (Vector Search). Khi người dùng hỏi "Quả táo", hệ thống vẫn có thể tìm ra đoạn văn nói về "Trái cây" vì vector của chúng nằm gần nhau.

## 6. BM25/Text Search bổ sung gì cho vector search?

Dù Vector Search rất tốt để tìm ý nghĩa, nó lại khá tệ trong việc tìm kiếm các từ khóa chính xác như mã lỗi ("ERR_502"), tên biến trong code ("myVar_x"), hay số hiệu hợp đồng ("HD-2023-XYZ"). 

**Trong project này:** BM25 (thuật toán tìm kiếm toàn văn bản) được tích hợp trực tiếp vào schema của SurrealDB thông qua các text index (`fn::text_search`). Nó hoạt động song song với Vector Search nhằm đảm bảo hệ thống không bỏ sót các truy vấn mang tính từ khóa cứng. Đây là nền tảng để tiến tới Hybrid Search (kết hợp cả Vector và Keyword) trong các phiên bản sau.

## 7. Citation trong RAG khác citation học thuật như thế nào?

Citation (trích dẫn) học thuật truyền thống dùng để ghi nhận quyền tác giả (ví dụ: "Theo Nguyễn Văn A, 2023"). Trong kiến trúc AI, Citation là một cơ chế kỹ thuật để **chống ảo giác (anti-hallucination)** và truy vết dữ liệu (traceability).

**Trong project này:** Citation được quản lý nghiêm ngặt. Hệ thống chèn các thẻ ID duy nhất (ví dụ: `[source:doc_01#chunk_2]`) vào các chunk đưa vào prompt. Khi LLM trả lời, nó bị ép buộc (thường qua system prompt) phải xuất lại các ID này kế bên các luận điểm nó sinh ra. Bước cuối cùng, backend phân tích regex để lấy lại các ID này, biến chúng thành các liên kết (UI links) để người dùng có thể nhấp vào và kiểm chứng tận mắt đoạn văn bản gốc.

## 8. LangChain được dùng để chuẩn hóa model call ra sao?

Một sai lầm phổ biến là xem LangChain như "bộ não" điều phối toàn bộ ứng dụng. Thực tế, LangChain chỉ là một lớp trừu tượng (Abstraction Layer).

**Trong project này:** LangChain được dùng để ứng dụng không bị phụ thuộc cứng (vendor lock-in) vào một API cụ thể. Nó bọc cấu trúc API của Ollama hoặc OpenAI-compatible lại thành các interface chung như `BaseChatModel`. Các message được chuẩn hóa thành `SystemMessage` và `HumanMessage`. Đầu ra của LLM được chuyển thành JSON an toàn thông qua `PydanticOutputParser` hoặc `JsonOutputParser` giúp tăng độ bền bỉ (robustness) khi sử dụng các mô hình local LLM nhỏ.

## 9. LangGraph được dùng để điều phối workflow ra sao?

Các tác vụ AI phức tạp (ví dụ: tạo bản tin Daily Digest, hay chạy Multi-Agent để nghiên cứu) hiếm khi chỉ là một lệnh "gọi LLM rồi trả về". Nó là một chuỗi xử lý nhiều bước, có thể thất bại, có thể rẽ nhánh, và cần lưu trạng thái (state).

**Trong project này:** Thay vì viết các đoạn code if-else tuyến tính khổng lồ, LangGraph được áp dụng để điều phối Workflow (Orchestration). LangGraph quản lý các Node (bước gọi hàm/model) và Edge (đường nối giữa các bước). Nó lưu toàn bộ dữ liệu tạm thời (Graph State) qua từng bước và sử dụng cơ chế Checkpointer (được ghi xuống SurrealDB) để hệ thống có thể tạm dừng hoặc phục hồi từ điểm lỗi mà không mất dữ liệu.

## 10. OCR nằm ở đâu trong data pipeline?

Nhận dạng Ký tự Quang học (OCR - Optical Character Recognition) là công nghệ trích xuất chữ viết từ hình ảnh hoặc tài liệu bị scan.

**Trong project này:** OCR không phải là trọng tâm tối ưu (không ứng dụng các mô hình AI nhận diện ảnh phức tạp), mà chỉ đóng vai trò như một nhánh xử lý phụ thuộc vào thư viện bên thứ 3 trong đường ống Data Pipeline. Khi một file PDF dạng scan hoặc file ảnh được tải lên, module trích xuất văn bản (`content-core`) sẽ gọi thư viện OCR để "vớt vát" văn bản trước khi đưa vào quy trình Chunking. Chất lượng đầu ra phụ thuộc hoàn toàn vào giới hạn của thư viện OCR đang dùng.

## 11. Local-first ảnh hưởng gì đến thiết kế hệ thống?

Local-first không đơn thuần là "cài trên máy tính". Việc mọi thứ chạy ở localhost thay đổi hoàn toàn cách ứng dụng quản lý dữ liệu.

**Trong project này:** Thiết kế local-first mang ý nghĩa bảo vệ ranh giới dữ liệu. Hệ thống sở hữu `Privacy Gate` nhằm quét và che mờ (redact) thông tin nhạy cảm trước khi dữ liệu rời khỏi cơ sở dữ liệu. Cấu hình hệ thống mặc định khóa `allow_external_providers = False` để LLM buộc phải chạy qua Ollama nội bộ, loại trừ rủi ro dữ liệu bị gửi qua mạng internet tới OpenAI hay các cloud API vô danh. Điểm nghẽn về tài nguyên phần cứng (RAM/VRAM) buộc kiến trúc phải triển khai module quản lý ngân sách ngữ cảnh (`ContextBuilder`) để bảo vệ máy cá nhân không bị crash.
