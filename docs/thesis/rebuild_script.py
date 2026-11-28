import re

with open("usecases-dataflows_v2.md", "r", encoding="utf-8") as f:
    v2_content = f.read()

with open("usecases-dataflows.md", "r", encoding="utf-8") as f:
    current_content = f.read()

# Current sections
sec1_2 = re.search(r"## 1\. Bài toán.*?## 3", current_content, re.DOTALL).group(0).replace("## 3", "")
sec_mapping = re.search(r"## 3\. Hiện thực trong Codebase.*?## 4", current_content, re.DOTALL).group(0).replace("## 3", "## 5").replace("## 4", "")
sec_dataflow = re.search(r"## 4\. Luồng dữ liệu.*?## 5", current_content, re.DOTALL).group(0).replace("## 4", "## 6").replace("## 5", "")
sec_failures = re.search(r"## 5\. Kết quả đạt được.*?## 6", current_content, re.DOTALL).group(0).replace("## 5", "## 7").replace("## 6", "")
sec_limits = re.search(r"## 6\. Giới hạn và Hướng phát triển.*", current_content, re.DOTALL).group(0).replace("## 6", "## 8")

# V2 sections
v2_actors = re.search(r"## 1\. Tác nhân hệ thống.*?## 2\.", v2_content, re.DOTALL).group(0).replace("## 1.", "## 3.1.").replace("## 2.", "")
v2_uc_diagram = re.search(r"## 2\. Sơ đồ Use Case tổng thể.*?## 3\.", v2_content, re.DOTALL).group(0).replace("## 2.", "## 3.2.").replace("## 3.", "")
v2_uc_detail = re.search(r"## 3\. Đặc tả luồng Use Case chi tiết.*?## 4\.", v2_content, re.DOTALL).group(0).replace("## 3.", "## 4.").replace("## 4.", "")
v2_erd = re.search(r"## 4\. Sơ đồ Quan hệ Thực thể Đơn giản.*", v2_content, re.DOTALL).group(0).replace("## 4.", "## 9.")

# Update UC labels in v2 detail
v2_uc_detail = v2_uc_detail.replace(
    "#### Use Case 6: Tìm kiếm Vector (Vector Search)",
    "#### Use Case 6: Vector Search / Text Search [CURRENT] & Hybrid Search [PLANNED]"
)
v2_uc_detail = v2_uc_detail.replace(
    "#### Use Case 7: Trích xuất thẻ trích dẫn (Citation Extraction)",
    "#### Use Case 7: Citation Extraction [CURRENT] & Citation Strict Validation [PLANNED]"
)

header = "# Đặc tả Use Case và Luồng Dữ liệu (Usecases & Dataflows)\n\nTài liệu này đặc tả cách các luồng chức năng của hệ thống được thiết kế và vận hành dưới góc nhìn Use Case tiêu chuẩn và Data Flow, bám sát kiến trúc mã nguồn thực tế.\n\n"

new_content = header + sec1_2 + "## 3. Sơ đồ Use Case và Tác nhân hệ thống\n\n" + v2_actors + v2_uc_diagram + v2_uc_detail + sec_mapping + sec_dataflow + sec_failures + sec_limits + "\n\n" + v2_erd

with open("usecases-dataflows_final.md", "w", encoding="utf-8") as f:
    f.write(new_content)

print("Created usecases-dataflows_final.md")
