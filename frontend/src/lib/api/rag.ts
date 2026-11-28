import { getApiBaseUrl } from "./health";

export interface RagSource {
  id: string;
  name: string;
  type: 'pdf' | 'youtube';
  title?: string;
  url?: string;
  chunks_count: number;
}

export interface RagResponse {
  answer: string;
  sources: string[];
}

export async function uploadRagDocument(file: File): Promise<string> {
  const formData = new FormData();
  formData.append("file", file);
  formData.append("type", "upload");
  formData.append("async_processing", "true");
  formData.append("embed", "true");

  const res = await fetch(`${getApiBaseUrl()}/api/sources`, {
    method: "POST",
    body: formData
  });

  if (!res.ok) {
    const data = await res.json().catch(() => ({ detail: "Lỗi kết nối server" }));
    throw new Error(data.detail || "Lỗi tải PDF");
  }
  return "Đã gửi tài liệu vào pipeline nguồn.";
}

export async function uploadYoutubeRag(videoUrl: string): Promise<string> {
  const formData = new FormData();
  formData.append("type", "link");
  formData.append("url", videoUrl);
  formData.append("async_processing", "true");
  formData.append("embed", "true");
  const res = await fetch(`${getApiBaseUrl()}/api/sources`, { method: "POST", body: formData });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.detail || "Lỗi tải YouTube");
  return "Đã gửi liên kết vào pipeline nguồn.";
}

export async function getRagSources(): Promise<RagSource[]> {
  const res = await fetch(`${getApiBaseUrl()}/api/sources`);
  if (!res.ok) throw new Error("Không thể lấy danh sách tài liệu");
  const sources = await res.json() as Array<{
    id: string;
    title?: string | null;
    asset?: { url?: string | null } | null;
    embedded_chunks?: number;
  }>;
  return sources.map((source) => ({
    id: source.id,
    name: source.title || "Không tiêu đề",
    title: source.title || undefined,
    type: source.asset?.url?.includes("youtube") ? "youtube" : "pdf",
    url: source.asset?.url || undefined,
    chunks_count: source.embedded_chunks || 0,
  }));
}

export async function deleteRagSource(fullId: string): Promise<string> {
  const res = await fetch(
    `${getApiBaseUrl()}/api/sources/${encodeURIComponent(fullId)}`,
    { method: "DELETE" }
  );
  const data = await res.json();
  return data.message;
}

export async function chatWithRag(question: string): Promise<RagResponse> {
  throw new Error(
    `Hỏi đáp RAG cần model IDs đã cấu hình. Dùng workspace Notebook để hỏi: ${question}`
  );
}
