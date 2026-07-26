import { getApiBaseUrl } from "./health";

type OcrResponse = {
  data?: {
    clean_text?: string;
    raw_text?: string;
  };
};

/** Send OCR files to the local API, which owns the configured external boundary. */
export async function uploadAndExtractOcr(
  file: File,
  _question?: string,
  baseUrl: string = getApiBaseUrl(),
  fetcher: typeof fetch = fetch
): Promise<string> {
  const formData = new FormData();
  formData.append("file", file);

  try {
    const response = await fetcher(`${baseUrl}/api/ocr/extract`, {
      method: "POST",
      body: formData,
    });

    if (!response.ok) {
      throw new Error(`Vision Server báo lỗi HTTP: ${response.status} ${response.statusText}`);
    }

    const data = (await response.json()) as OcrResponse;
    const result = data.data;

    if (result?.clean_text) {
      return result.clean_text;
    }

    if (result?.raw_text) {
      return result.raw_text;
    }

    throw new Error("Phản hồi OCR không chứa clean_text hoặc raw_text.");
  } catch (error: unknown) {
    const detail = error instanceof Error ? error.message : "Unknown OCR error";
    throw new Error(`Không thể xử lý OCR: ${detail}`);
  }
}
