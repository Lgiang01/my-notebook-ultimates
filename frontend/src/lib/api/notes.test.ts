import { afterEach, describe, expect, it, vi } from "vitest";

vi.mock("./health", () => ({
  getApiBaseUrl: () => "http://127.0.0.1:5055",
}));

import { createNote } from "./notes";

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("createNote", () => {
  it("keeps an encoded notebook record id in the notebook argument position", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(
        JSON.stringify({
          id: "note:1",
          title: "Ghi chú mới",
          content: "Nội dung ghi chú của bạn...",
          created: "2026-07-26T10:23:49Z",
        }),
        { status: 200 },
      ),
    );
    vi.stubGlobal("fetch", fetchMock);

    await createNote(
      "notebook%3Aukp90essy7mfuz0j62hd",
      "Ghi chú mới",
      "Nội dung ghi chú của bạn...",
    );

    expect(fetchMock).toHaveBeenCalledWith(
      "http://127.0.0.1:5055/api/notebooks/notes",
      expect.objectContaining({
        method: "POST",
        body: JSON.stringify({
          title: "Ghi chú mới",
          content: "Nội dung ghi chú của bạn...",
          note_type: "human",
          notebook_id: "notebook:ukp90essy7mfuz0j62hd",
        }),
      }),
    );
  });
});
