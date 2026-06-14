import { getApiBaseUrl } from "./health";

export type ExportFormat = "markdown" | "json" | "obsidian";

export type ExportOptions = {
  cleanMetadata?: boolean;
  targetPath?: string;
};

export type ExportResponse = {
  status: "queued" | "completed" | "failed";
  exportPath?: string;
  detail?: string;
};

export async function triggerExport(
  notebookId: string,
  format: ExportFormat,
  options: ExportOptions = { cleanMetadata: true },
  baseUrl: string = getApiBaseUrl(),
  fetcher: typeof fetch = fetch
): Promise<ExportResponse> {
  try {
    const { cleanMetadata = true } = options;
    const mappedFormat = format === "obsidian" ? "zip" : format;

    const response = await fetcher(`${baseUrl}/api/exports`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        target: {
          type: "notebook",
          id: notebookId,
        },
        format: mappedFormat,
        scan_before_export: cleanMetadata,
      }),
    });

    if (!response.ok) {
      throw new Error(`Export API returned HTTP ${response.status}`);
    }

    const data = await response.json();
    const isSuccess = data.status === "PASS" || data.status === "WARNING" || !!data.artifact_path;
    
    return {
      status: isSuccess ? "completed" : "failed",
      exportPath: data.artifact_path || data.export_path || `/exports/notebook_${notebookId}_export.${format === "json" ? "json" : "zip"}`,
      detail: data.warnings ? data.warnings.join(", ") : undefined,
    };
  } catch (error) {
    console.error("Failed to trigger export:", error);
    return {
      status: "failed",
      detail: error instanceof Error ? error.message : String(error),
    };
  }
}

