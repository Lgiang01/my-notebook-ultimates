import { describe, expect, it, vi } from "vitest";

import { fetchBackendHealth, getApiBaseUrl, healthStatusLabel } from "./health";

function jsonResponse(body: unknown, init: ResponseInit = {}) {
  return new Response(JSON.stringify(body), {
    status: 200,
    headers: { "Content-Type": "application/json" },
    ...init
  });
}

describe("fetchBackendHealth", () => {
  it("uses the My Notebook API port by default", () => {
    expect(getApiBaseUrl()).toBe("http://127.0.0.1:5055");
  });

  it("returns online when backend health is ok", async () => {
    const fetcher = vi.fn().mockResolvedValue(jsonResponse({ status: "ok" }));

    const health = await fetchBackendHealth("http://api.test", fetcher);

    expect(fetcher).toHaveBeenCalledWith("http://api.test/health", {
      cache: "no-store"
    });
    expect(health).toEqual({
      state: "online",
      detail: "Backend API is online"
    });
  });

  it("returns offline when backend is unreachable", async () => {
    const fetcher = vi.fn().mockRejectedValue(new Error("ECONNREFUSED"));

    const health = await fetchBackendHealth("http://api.test", fetcher);

    expect(health.state).toBe("offline");
  });
});

describe("healthStatusLabel", () => {
  it("maps health states to display labels", () => {
    expect(healthStatusLabel("loading")).toBe("Checking API");
    expect(healthStatusLabel("online")).toBe("API online");
    expect(healthStatusLabel("offline")).toBe("API offline");
  });
});
