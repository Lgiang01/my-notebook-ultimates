import { afterEach, describe, expect, it, vi } from "vitest";

vi.mock("./health", () => ({
  getApiBaseUrl: () => "http://127.0.0.1:5055",
}));

import { getNote, getRecipeRun, triggerRecipeRun } from "./recipes";

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("Recipe API client", () => {
  it("surfaces a failed run instead of treating its error message as a note id", async () => {
    const fetchMock = vi.fn().mockResolvedValue(new Response(null, { status: 500 }));

    await expect(triggerRecipeRun("summarize", "context_pack:1", undefined, undefined, fetchMock))
      .rejects.toThrow("Không thể chạy Recipe AI: HTTP 500");
  });

  it("marks a failed polling request as a terminal API error", async () => {
    const fetchMock = vi.fn().mockResolvedValue(new Response(null, { status: 404 }));

    await expect(getRecipeRun("recipe_run:missing", undefined, fetchMock))
      .rejects.toMatchObject({ name: "RecipeApiError", status: 404 });
  });

  it("encodes a record id before fetching the output note", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ id: "note:1", title: "Kết quả", content: "Nội dung" }), { status: 200 }),
    );

    await getNote("note:1", undefined, fetchMock);

    expect(fetchMock).toHaveBeenCalledWith("http://127.0.0.1:5055/api/recipes/notes/note%3A1");
  });
});
