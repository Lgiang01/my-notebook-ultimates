import { afterEach, describe, expect, it, vi } from "vitest";

vi.mock("./health", () => ({
  getApiBaseUrl: () => "http://127.0.0.1:5055",
}));

import { createPodcastEpisode, generatePodcastAudio } from "./podcast";

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("podcast API", () => {
  it("sends a selected notebook as notebook_id, not context_pack_id", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ episode_id: "episode:1", name: "Test" }), {
        status: 200,
      }),
    );
    vi.stubGlobal("fetch", fetchMock);

    await createPodcastEpisode("profile:1", "Brief", "notebook:1");

    expect(fetchMock).toHaveBeenCalledWith(
      "http://127.0.0.1:5055/api/podcast/episodes",
      expect.objectContaining({
        body: JSON.stringify({
          profile_id: "profile:1",
          briefing: "Brief",
          notebook_id: "notebook:1",
        }),
      }),
    );
  });

  it("returns API detail when audio cannot yet be generated", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(
          JSON.stringify({ detail: "Chưa có kịch bản thoại để sinh âm thanh." }),
          { status: 400, statusText: "Bad Request" },
        ),
      ),
    );

    await expect(generatePodcastAudio("episode:1")).rejects.toThrow(
      "Chưa có kịch bản thoại để sinh âm thanh.",
    );
  });
});
