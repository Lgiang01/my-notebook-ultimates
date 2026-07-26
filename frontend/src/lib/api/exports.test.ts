import { describe, expect, it, vi } from "vitest";

vi.mock("./health", () => ({
  getApiBaseUrl: () => "http://127.0.0.1:5055",
}));

import { downloadExportFile, isTextExport } from "./exports";

describe("export file client", () => {
  it("downloads a DOCX as binary instead of parsing it as JSON", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(new Uint8Array([0x50, 0x4b, 0x03, 0x04]), {
        status: 200,
        headers: {
          "Content-Type": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
          "Content-Disposition": 'attachment; filename="demo.docx"',
        },
      }),
    );

    const file = await downloadExportFile("data/exports/demo.docx", undefined, fetchMock);

    expect(file.filename).toBe("demo.docx");
    expect([...new Uint8Array(await file.blob.arrayBuffer())]).toEqual([0x50, 0x4b, 0x03, 0x04]);
  });

  it("only marks text exports as previewable", () => {
    expect(isTextExport("data/exports/demo.md")).toBe(true);
    expect(isTextExport("data/exports/demo.json")).toBe(true);
    expect(isTextExport("data/exports/demo.docx")).toBe(false);
  });

  it("unwraps the text response envelope before downloading a Markdown export", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ filename: "demo.md", content: "# Demo" }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      }),
    );

    const file = await downloadExportFile("data/exports/demo.md", undefined, fetchMock);

    expect(file.filename).toBe("demo.md");
    expect(await file.blob.text()).toBe("# Demo");
  });
});
