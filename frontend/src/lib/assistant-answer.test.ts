import { describe, expect, it } from "vitest";

import { formatAssistantAnswer } from "./assistant-answer";

describe("formatAssistantAnswer", () => {
  it("turns a raw grounded answer into readable blocks and separate citations", () => {
    const formatted = formatAssistantAnswer(`## IoU trong Object Detection

- **Khái niệm:** Chỉ số đo độ chính xác vị trí vật thể [source:fi3s79eoki652rleayed].
- **Cách tính:** Tỷ lệ phần giao và phần hợp [source:fi3s79eoki652rleayed].

**Công thức:** $$\\text{IoU} = \\frac{\\text{Diện tích phần giao}}{\\text{Diện tích phần hợp}}$$

Giá trị IoU nằm trong khoảng từ 0 đến 1.`);

    expect(formatted.citations).toEqual(["source:fi3s79eoki652rleayed"]);
    expect(formatted.blocks).toEqual([
      { type: "heading", level: 2, text: "IoU trong Object Detection" },
      {
        type: "bullets",
        items: [
          "**Khái niệm:** Chỉ số đo độ chính xác vị trí vật thể.",
          "**Cách tính:** Tỷ lệ phần giao và phần hợp.",
        ],
      },
      {
        type: "formula",
        text: "IoU = (Diện tích phần giao) / (Diện tích phần hợp)",
      },
      { type: "paragraph", text: "Giá trị IoU nằm trong khoảng từ 0 đến 1." },
    ]);
  });

  it("keeps document-style Markdown hierarchy and ordered steps", () => {
    const formatted = formatAssistantAnswer(`# I. NỘI DUNG TỪ TÀI LIỆU NGUỒN

Tóm tắt ngắn.

---

## II. GỢI Ý BỔ SUNG TỪ AI

### 1. Quy trình
1. Gửi yêu cầu.
2. Nhận phản hồi.`);

    expect(formatted.blocks).toEqual([
      { type: "heading", level: 1, text: "I. NỘI DUNG TỪ TÀI LIỆU NGUỒN" },
      { type: "paragraph", text: "Tóm tắt ngắn." },
      { type: "divider" },
      { type: "heading", level: 2, text: "II. GỢI Ý BỔ SUNG TỪ AI" },
      { type: "heading", level: 3, text: "1. Quy trình" },
      { type: "ordered", items: ["Gửi yêu cầu.", "Nhận phản hồi."] },
    ]);
  });

  it("preserves quoted callouts and fenced code as distinct readable blocks", () => {
    const formatted = formatAssistantAnswer(`> Lưu ý: chỉ thu thập dữ liệu khi được phép.

\`\`\`python
response = requests.get(url)
\`\`\``);

    expect(formatted.blocks).toEqual([
      { type: "quote", text: "Lưu ý: chỉ thu thập dữ liệu khi được phép." },
      { type: "code", language: "python", text: "response = requests.get(url)" },
    ]);
  });

  it("does not rewrite citations or LaTex literals inside fenced code", () => {
    const formatted = formatAssistantAnswer(`\`\`\`tex
[source:example] $$a+b$$
\`\`\``);

    expect(formatted.blocks).toEqual([
      { type: "code", language: "tex", text: "[source:example] $$a+b$$" },
    ]);
    expect(formatted.citations).toEqual(["source:example"]);
  });
});
