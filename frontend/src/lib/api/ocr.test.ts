import { describe, expect, it, vi } from "vitest";

import { uploadAndExtractOcr } from "./ocr";

describe("uploadAndExtractOcr", () => {
  it("sends the file to the local API, not directly to a Colab tunnel", async () => {
    const fetcher = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ data: { clean_text: "Extracted text" } }), {
        status: 200,
        headers: { "Content-Type": "application/json" }
      })
    );
    const file = new File(["image-data"], "receipt.png", { type: "image/png" });

    await expect(
      uploadAndExtractOcr(file, "Read this", "http://api.test", fetcher)
    ).resolves.toBe("Extracted text");

    expect(fetcher).toHaveBeenCalledWith(
      "http://api.test/api/ocr/extract",
      expect.objectContaining({ method: "POST" })
    );
  });
});
