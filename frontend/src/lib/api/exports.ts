import { getApiBaseUrl } from "./health";

export type ExportFormat = "markdown" | "docx" | "json" | "obsidian";

export type ExportOptions = {
  cleanMetadata?: boolean;
  targetPath?: string;
};

export type ExportResponse = {
  status: "queued" | "completed" | "failed";
  exportPath?: string;
  detail?: string;
};

export type ExportFileDownload = {
  blob: Blob;
  filename: string;
};

export function isTextExport(exportPath: string): boolean {
  return /\.(?:md|json|txt)$/i.test(exportPath);
}

function filenameFromExportPath(exportPath: string): string {
  return exportPath.split(/[\\/]/).pop() || "exported_file";
}

function filenameFromContentDisposition(
  contentDisposition: string | null,
  fallback: string,
): string {
  const match = contentDisposition?.match(/filename="?([^";]+)"?/i);
  return match?.[1] || fallback;
}

export async function downloadExportFile(
  exportPath: string,
  baseUrl: string = getApiBaseUrl(),
  fetcher: typeof fetch = fetch,
): Promise<ExportFileDownload> {
  const response = await fetcher(
    `${baseUrl}/api/exports/file?path=${encodeURIComponent(exportPath)}`,
  );
  if (!response.ok) {
    throw new Error(`Không thể tải file export: HTTP ${response.status}`);
  }

  const fallbackFilename = filenameFromExportPath(exportPath);
  if (isTextExport(exportPath) && response.headers.get("content-type")?.includes("application/json")) {
    const data = await response.json();
    if (typeof data.content === "string") {
      return {
        blob: new Blob([data.content], {
          type: exportPath.toLowerCase().endsWith(".json") ? "application/json" : "text/plain;charset=utf-8",
        }),
        filename: typeof data.filename === "string" ? data.filename : fallbackFilename,
      };
    }
  }

  return {
    blob: await response.blob(),
    filename: filenameFromContentDisposition(
      response.headers.get("content-disposition"),
      fallbackFilename,
    ),
  };
}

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
