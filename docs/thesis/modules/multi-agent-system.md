# Phân hệ Multi-Agent, Điều phối LangChain và LangGraph

Tài liệu này đặc tả phân hệ **Hệ thống Đa Đại lý (Multi-Agent System)** của My Notebook, tập trung vào việc giải quyết các bài toán tổng hợp tri thức phức tạp bằng cách mô phỏng quy trình làm việc của một nhóm nghiên cứu.

## 1. Bài toán cần giải quyết (Problem Solved)

Một prompt duy nhất có thể yêu cầu LLM thực hiện đồng thời nhiều việc: đọc tài liệu, trích xuất ý chính, kiểm tra chéo, và viết báo cáo. Tuy nhiên, trong thực tế vận hành cục bộ (local execution), hệ thống vướng phải hai vấn đề nghiêm trọng:
- **Thiên kiến tự xác nhận (Self-bias):** Mô hình LLM dễ có xu hướng tin vào những gì chính nó vừa sinh ra. Nếu yêu cầu LLM tự tìm lỗi trong đoạn văn nó vừa viết, nó thường bỏ qua lỗi.
- **Giới hạn của mô hình nhỏ:** Các mô hình local thường có kích thước dưới 8B tham số, năng lực suy luận đa tác vụ đồng thời khá yếu. Nếu giao quá nhiều việc trong một prompt, mô hình dễ bị mất trí nhớ ngữ cảnh (context drift) hoặc sinh ra thông tin ảo giác (hallucination).

Bài toán đặt ra là: Làm sao để tận dụng các mô hình nhỏ này tạo ra một kết quả nghiên cứu chất lượng cao, có phản biện và trích dẫn chuẩn xác?

## 2. Cơ sở lý thuyết và Kỹ thuật cốt lõi (Fundamental Technique)

Giải pháp là chia nhỏ bài toán thông qua cơ chế **Phân vai Đa Đại lý (Multi-Agent Roleplay)**. Quá trình suy luận được bẻ gãy thành các Node độc lập, mỗi Node chạy một Prompt riêng biệt với một hệ giá trị (System Instruction) cụ thể:
- **Researcher (Nhà nghiên cứu):** Tập trung tuyệt đối vào việc trích xuất chứng cứ từ ngữ cảnh, không quan tâm tới văn phong.
- **Critic (Nhà phê bình):** Không đọc câu hỏi gốc ban đầu, chỉ đối chiếu chéo kết quả của Researcher với tài liệu gốc để bắt lỗi logic, bắt lỗi trích dẫn giả mạo và tìm điểm mâu thuẫn. Cơ chế này loại bỏ hoàn toàn Self-bias.
- **Writer (Người viết):** Tiếp nhận bản nháp của Researcher và danh sách lỗi của Critic để tổng hợp lại thành văn bản hoàn chỉnh, tinh chỉnh văn phong.

## 3. Hiện thực trong Codebase (Codebase Implementation Path)

Phân hệ Multi-Agent là nơi thể hiện rõ nhất sự kết hợp giữa LangChain (chuẩn hóa mô hình) và LangGraph (điều phối luồng).

### 3.1. Cấu trúc Đồ thị (Graph Structure)
Trong `my_notebook/graphs/multi_agent.py`, luồng được biên dịch thành một `StateGraph` tuyến tính:
```python
workflow = StateGraph(MultiAgentState)
workflow.add_node("researcher", research)
workflow.add_node("critic", critique)
workflow.add_node("writer", write)
workflow.add_edge(START, "researcher")
workflow.add_edge("researcher", "critic")
workflow.add_edge("critic", "writer")
workflow.add_edge("writer", END)
multi_agent_graph = workflow.compile()
```

### 3.2. Quản lý Trạng thái (Graph State)
`MultiAgentState` mang theo: `objective`, `context_text`, `context_ids` (danh sách ID được phép dùng), `research`, `critique`, `final_output`, và `citations`.

### 3.3. Hậu kiểm Trích dẫn (Citation Validation)
Được đặt tại Node `writer`. Node này gọi hàm `validate_citations` để quét chuỗi kết quả cuối cùng. Bất kỳ ID trích dẫn nào LLM sinh ra mà không nằm trong mảng `context_ids` truyền vào ban đầu đều sẽ ném ra lỗi `ValueError`, chặn đứng việc hiển thị kết quả giả mạo.

## 4. Luồng dữ liệu (Data Flow)

Luồng Multi-Agent được tích hợp vào kiến trúc thông qua FastAPI Service, xử lý từ request đến lúc lưu Note:

```mermaid
flowchart TD
    A[Client: POST /api/agent-workflows/runs] --> B[Router: agent_workflows.py]
    B --> C[Service: multi_agent_service.py]
    C --> D[Dựng Context Pack & Quét Privacy Gate]
    D --> E[Lưu state ban đầu: AgentWorkflowRun]
    E --> F[LangGraph: multi_agent_graph.ainvoke]
    subgraph Graph["LangGraph Workflows"]
        F --> G[Node researcher: Tìm chứng cứ]
        G --> H[Node critic: Phản biện chéo]
        H --> I[Node writer: Tổng hợp]
        I --> J[Citation Validation check]
    end
    J -->|Thành công| K[Lưu kết quả thành Note & Cập nhật Trace]
    J -->|Lỗi / Hallucination| L[Đánh dấu failed & Ghi Log]
    K --> M[Client: Trả về trạng thái hoàn tất]
```

## 5. Kết quả đạt được (Achieved Result)

- Xây dựng thành công cơ chế kiểm duyệt chéo 3 bước, giúp hạn chế đáng kể ảo giác của mô hình local cỡ nhỏ.
- Luồng đã được kết nối hoàn chỉnh từ API, qua Service, xuống DB để cấp phát Context và chặn rò rỉ dữ liệu thông qua Privacy Gate.
- **Trạng thái kiểm thử:** Các luồng tuyến tính chính của đồ thị, kiểm tra ràng buộc chính sách bảo mật (Privacy Gate), hậu kiểm trích dẫn hợp lệ (Citation Validation) và cơ chế lưu vết (Trace) đã được phủ unit test sử dụng **in-memory fake store**.

## 6. Giới hạn và Hướng phát triển (Limitations/Future Work)

- **Hạn chế của luồng tuyến tính:** Đồ thị hiện tại chạy một chiều (Researcher -> Critic -> Writer). Nếu Critic phát hiện lỗi quá nghiêm trọng, hệ thống không tự động quay lại Researcher để tìm kiếm thêm thông tin mà chuyển luôn sang Writer xử lý thủ công hoặc ném lỗi.
- **Tải phần cứng (Hardware Overhead):** Chạy 3 lần suy luận LLM liên tiếp cho một lượt workflow tạo ra áp lực lớn lên RAM/VRAM máy cá nhân, dễ dẫn đến hiện tượng nghẽn. Cần tính toán hàng đợi (queue) phù hợp.
- **Chưa có Integration Test toàn diện:** Mặc dù luồng logic đã pass Unit Test với in-memory store, hệ thống vẫn thiếu các Integration Test chạy thử nghiệm tải nặng trực tiếp với các mô hình local (như Ollama) và đo lường benchmark thực tế trên cơ sở dữ liệu SurrealDB.
- **Hướng Nâng cấp (Planned Hardening):** 
  1. Thêm **Self-Correction Loop** (Cạnh rẽ nhánh có điều kiện) từ Critic quay lại Researcher (tối đa 3 vòng lặp).
  2. Bổ sung Node **Supervisor** để chia một mục tiêu lớn thành nhiều mục tiêu con, phân tán cho nhiều Researcher chạy song song (Phân cấp Đại lý).
