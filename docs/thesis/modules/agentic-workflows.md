# Phân hệ Agentic Workflows và Điều phối LangGraph

Tài liệu này đặc tả cách hệ thống My Notebook tổ chức, điều hướng và lưu trữ trạng thái của các tác vụ AI thông qua LangGraph, chuyển đổi từ mô hình nhắc (prompt) tuyến tính sang các luồng công việc tự chủ (Agentic Workflows).

## 1. Bài toán cần giải quyết (Problem Solved)

Khi tích hợp AI vào một hệ thống quản lý tri thức, việc chỉ đưa ra một câu hỏi và nhận về một câu trả lời (Zero-shot) thường dẫn đến kết quả kém chất lượng, đặc biệt với các mô hình kích thước nhỏ chạy cục bộ. Bài toán hệ thống đối mặt là:
- Làm sao để ép AI giải quyết một vấn đề lớn bằng cách chia nhỏ thành các bước (ví dụ: lập kế hoạch -> tìm kiếm -> tổng hợp) thay vì làm mọi thứ trong một lần suy luận?
- Trong quá trình hội thoại hoặc khi chạy một tác vụ dài, làm sao để hệ thống "nhớ" được các thông tin từ các bước trước đó (State Management)?
- Nếu một bước trong chuỗi bị lỗi (ví dụ JSON parser lỗi), làm sao để hệ thống rẽ nhánh tự sửa lỗi (Self-correction) hoặc dừng lại một cách an toàn mà không làm sập toàn bộ ứng dụng?

## 2. Cơ sở lý thuyết và Kỹ thuật cốt lõi (Fundamental Technique)

Để giải quyết bài toán trên, hệ thống sử dụng **LangGraph** để lập mô hình các tác vụ AI thành Đồ thị có hướng (Directed Graph). Một workflow được mô hình hóa thành $G = (V, E, S, f)$. Lợi ích là tách quy trình thành các bước nhỏ để dễ debug và dễ chèn các bước kiểm tra (Privacy check).

### 2.1. Giải thích các khái niệm LangGraph
Dành cho người mới tiếp cận, dưới đây là thuật ngữ cốt lõi:

| Khái niệm | Ý nghĩa | Vai trò trong Codebase |
| --- | --- | --- |
| **Node (Nút)** | Một bước xử lý logic. | Ví dụ: Node `researcher` gọi LLM để nghiên cứu, Node `critic` phê bình kết quả. |
| **Edge (Cạnh)** | Đường nối định hướng đi giữa các Node. | Xác định bước tiếp theo sau khi Node hiện tại chạy xong. |
| **State (Trạng thái)** | Bộ nhớ chung lưu trữ dữ liệu của đồ thị. | Chứa câu hỏi, ngữ cảnh, các kết quả trung gian và kết quả cuối. |
| **Conditional Edge (Cạnh điều kiện)** | Nhánh rẽ hướng dựa trên điều kiện logic. | Ví dụ: Nếu `critic` đánh giá không đạt -> Quay lại `researcher`; nếu đạt -> Đi tới `writer`. |
| **Checkpointer (Trình lưu)** | Cơ chế ghi nhớ trạng thái đồ thị tại mỗi bước. | Lưu trạng thái vào SurrealDB để phục hồi khi có lỗi hoặc tiếp tục hội thoại. |

### 2.2. Ví dụ sự thay đổi Trạng thái (State Transition) qua Node
State là một cấu trúc JSON thay đổi liên tục. Ví dụ, khi dữ liệu đi qua Node `researcher`:

```json
// 1. Trạng thái TRƯỚC KHI đi vào Node researcher
{
  "objective": "So sánh SQLite và SurrealDB",
  "context_text": "SQLite là CSDL file... SurrealDB là CSDL đa mô hình hỗ trợ vector...",
  "research": null
}

// 2. Trạng thái SAU KHI Node researcher xử lý xong
{
  "objective": "So sánh SQLite và SurrealDB",
  "context_text": "SQLite là CSDL file... SurrealDB là CSDL đa mô hình hỗ trợ vector...",
  "research": "1. SQLite gọn nhẹ. 2. SurrealDB hỗ trợ tìm kiếm vector."
}
```

## 3. Hiện thực trong Codebase (Codebase Implementation Path)

Các Graph được lưu trong thư mục `my_notebook/graphs/`.

### 3.1. Các Graph lõi đã triển khai
1. **Ask Graph (`ask.py`):** Lập chiến lược tìm kiếm, chạy song song các nhánh truy xuất và tổng hợp câu trả lời cuối cùng.
2. **Personal Agent Graph (`personal_agent.py`):** Chạy các Recipe (Công thức) tự động từ một Context Pack, kiểm tra tính hợp lệ của Provider và lưu Output/Trace xuống Database.
3. **Multi-Agent Graph (`multi_agent.py`):** Luồng nghiên cứu sâu qua 3 đại lý tuyến tính (Researcher -> Critic -> Writer).
4. **Source Graph (`source.py`):** Xử lý đầu vào (trích xuất text, gọi vectorization).

### 3.2. Mô hình Plan-Search-Synthesize của Ask Graph
Ask Graph không phải là dạng Agent lặp vòng (ReAct) vô hạn, mà theo thiết kế **Plan-Search-Synthesize**:
1. **Plan:** Node `agent` yêu cầu LLM lập kế hoạch tìm kiếm (danh sách `search_terms`).
2. **Search:** Graph dùng tính năng `Send` API rẽ nhánh song song `provide_answer` cho mỗi `search_term`.
3. **Synthesize:** Node `write_final_answer` đợi tất cả nhánh gom đủ và tổng hợp lại.

## 4. Luồng dữ liệu (Data Flow)

Luồng dữ liệu trong đồ thị được điều phối bởi Edges.
```mermaid
flowchart TD
    A[Question] --> B[agent: Lập chiến lược JSON]
    B --> C1[provide_answer: Search 1]
    B --> C2[provide_answer: Search 2]
    B --> C3[provide_answer: Search n]
    C1 --> D[write_final_answer: Tổng hợp]
    C2 --> D
    C3 --> D
    D --> E[Final Answer với Citation]
```

## 5. Kết quả đạt được (Achieved Result)

- Tách rời thành công các quy trình phức tạp thành các Node nhỏ, cho phép nhúng tính năng Privacy Gate vào giữa luồng (trước khi gọi mô hình).
- Ask Graph đã chạy được cơ chế Search phân nhánh song song (Branching/Map-Reduce) thành công.
- Tích hợp thành công Checkpointer trên SurrealDB (Lưu trạng thái vào bảng `checkpoint`), giúp loại bỏ SQLite ra khỏi kiến trúc (Xem Phụ lục A).

## 6. Giới hạn và Hướng phát triển (Limitations/Future Work)

- **Nguy cơ phình to Trạng thái (State Bloat):** Ask Graph đang lưu toàn bộ Context, Search Results và Partial Answers vào State. Khi chạy tài liệu lớn, JSON State sẽ phình to, gây tốn RAM và làm DB chậm. Cần triển khai thuật toán "State Pruning" (Dọn rác State sau khi sử dụng).
- **Parser Fallback chưa đồng bộ:** Đôi khi LLM trả về JSON lỗi. Nếu Parse thất bại, graph thường bị kẹt. Việc thêm các Node "Self-correction" (tự động nhắc LLM sửa lại JSON) đang là hướng phát triển cần làm ngay để vận hành trơn tru.

---

## Phụ lục A: Chi tiết Kỹ thuật SurrealDB Checkpointer

### A.1. Hạn chế của SQLite Checkpointer mặc định
Hệ thống ban đầu dùng `SqliteSaver` đi kèm của LangGraph. Gây ra các lỗi:
- Khóa cơ sở dữ liệu (`database is locked`) khi các Node async ghi đồng thời.
- Phân mảnh hệ thống: Logic nghiệp vụ nằm ở SurrealDB nhưng log đồ thị nằm ở file SQLite riêng biệt.

### A.2. Thiết kế `SurrealDBSaver`
Hệ thống đã loại bỏ SQLite và tự viết Checkpointer kế thừa `BaseCheckpointSaver` ghi thẳng vào SurrealDB.
- **Bảng `checkpoint`**: Lưu trạng thái gốc.
- **Bảng `checkpoint_write`**: Lưu các trạng thái trung gian của nhánh bất đồng bộ.
- **Tuần tự hóa (Serialization)**: Data nhị phân được mã hóa Base64 trước khi lưu vào DB.

> [!NOTE]
> Checkpointer mới đã pass Unit Test (chạy In-memory Store ảo). Việc tích hợp (Integration Test) kiểm thử tải nặng trên SurrealDB thực tế là hạng mục (TODO) cần hoàn thiện để đảm bảo Database Connection không bị tràn.
