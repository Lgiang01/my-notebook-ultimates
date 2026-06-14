import { getApiBaseUrl } from "./health";

export type PrivacyCheckResult = {
  status: "PASS" | "WARN" | "REJECT_REVIEW_REQUIRED";
  warnings: string[];
};

export type PrivacyStatusResult = {
  status: string;
};

export async function checkPrivacy(
  text: string = "",
  providerMode: "local" | "private-lan" | "external" = "local",
  baseUrl: string = getApiBaseUrl(),
  fetcher: typeof fetch = fetch
): Promise<PrivacyCheckResult> {
  try {
    const response = await fetcher(`${baseUrl}/api/privacy/check`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        text,
        provider_mode: providerMode,
      }),
    });

    if (!response.ok) {
      return {
        status: "WARN",
        warnings: [`API returned HTTP ${response.status}`],
      };
    }

    const data = await response.json();
    return {
      status: data.status || "PASS",
      warnings: data.warnings || [],
    };
  } catch (error) {
    return {
      status: "WARN",
      warnings: ["Failed to connect to privacy check API"],
    };
  }
}

export async function getPrivacyStatus(
  baseUrl: string = getApiBaseUrl(),
  fetcher: typeof fetch = fetch
): Promise<PrivacyStatusResult> {
  try {
    const response = await fetcher(`${baseUrl}/api/privacy/status`);
    if (!response.ok) {
      return { status: "unknown" };
    }
    return await response.json();
  } catch {
    return { status: "offline" };
  }
}
