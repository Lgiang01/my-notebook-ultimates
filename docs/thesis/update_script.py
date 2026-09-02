import re

with open("usecases-dataflows_v2.md", "r", encoding="utf-8") as f:
    v2_content = f.read()

with open("usecases-dataflows.md", "r", encoding="utf-8") as f:
    current_content = f.read()

# Extract sections from current_content
mapping_table = re.search(r"## 3\. Hiện thực trong Codebase.*?## 4", current_content, re.DOTALL)
failure_flows = re.search(r"## 5\. Kết quả đạt được: Xử lý Lỗi Vận hành Thực tế.*?## 6", current_content, re.DOTALL)
limitations = re.search(r"## 6\. Giới hạn và Hướng phát triển.*", current_content, re.DOTALL)

new_content = v2_content

# 1. Update UC labels in v2_content
new_content = new_content.replace(
    "#### Use Case 6: Tìm kiếm Vector (Vector Search)",
    "#### Use Case 6: Vector Search / Text Search [CURRENT] & Hybrid Search [PLANNED]"
)
new_content = new_content.replace(
    "#### Use Case 7: Trích xuất thẻ trích dẫn (Citation Extraction)",
    "#### Use Case 7: Citation Extraction [CURRENT] & Citation Strict Validation [PLANNED]"
)

# 2. Append the mapping table, failure flows, and limitations at the end of the file
new_content += "\n\n"
if mapping_table:
    new_content += mapping_table.group(0).replace("## 4", "") + "\n"
if failure_flows:
    new_content += failure_flows.group(0).replace("## 6", "") + "\n"
if limitations:
    new_content += limitations.group(0) + "\n"

with open("usecases-dataflows_combined.md", "w", encoding="utf-8") as f:
    f.write(new_content)

print("Created usecases-dataflows_combined.md")
