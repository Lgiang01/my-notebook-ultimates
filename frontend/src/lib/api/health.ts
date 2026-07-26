export type BackendHealthState = "loading" | "online" | "offline";

export type BackendHealth = {
  state: BackendHealthState;
  detail: string;
};

type HealthResponse = {
  status?: string;
};

const DEFAULT_API_BASE_URL = "http://127.0.0.1:8001";

export function getApiBaseUrl() {
  return process.env.NEXT_PUBLIC_API_BASE_URL || DEFAULT_API_BASE_URL;
}

export async function fetchBackendHealth(
  baseUrl: string = getApiBaseUrl(),
  fetcher: typeof fetch = fetch
): Promise<BackendHealth> {
  try {
    const response = await fetcher(`${baseUrl}/health`, {
      cache: "no-store"
    });

    if (!response.ok) {
      return {
        state: "offline",
        detail: `API returned HTTP ${response.status}`
      };
    }

    const body = (await response.json()) as HealthResponse;
    if (body.status !== "ok") {
      return {
        state: "offline",
        detail: "API returned an unexpected health payload"
      };
    }

    return {
      state: "online",
      detail: "Backend API is online"
    };
  } catch {
    return {
      state: "offline",
      detail: "Backend API is offline"
    };
  }
}

export function healthStatusLabel(state: BackendHealthState) {
  if (state === "online") {
    return "API online";
  }
  if (state === "offline") {
    return "API offline";
  }
  return "Checking API";
}

