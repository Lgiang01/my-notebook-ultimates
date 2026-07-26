const BASE_RAG_URL = "http://127.0.0.1:8001";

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

  const res = await fetch(`${BASE_RAG_URL}/api/rag-upload`, {
    method: "POST",
    body: formData // ĐỂ TRỐNG HEADERS, ĐỂ TRÌNH DUYỆT TỰ SET
  });

  if (!res.ok) {
    const data = await res.json().catch(() => ({ detail: "Lỗi kết nối server" }));
    throw new Error(data.detail || "Lỗi tải PDF");
  }
  return (await res.json()).message;
}

export async function uploadYoutubeRag(videoUrl: string): Promise<string> {
  const formData = new FormData();
  formData.append("video_url", videoUrl);
  const res = await fetch(`${BASE_RAG_URL}/api/rag-youtube`, { method: "POST", body: formData });
  const data = await res.json();
  if (!res.ok) throw new Error(data.detail || "Lỗi tải YouTube");
  return data.message;
}

export async function getRagSources(): Promise<RagSource[]> {
  const res = await fetch(`${BASE_RAG_URL}/api/rag-sources`);
  if (!res.ok) throw new Error("Không thể lấy danh sách tài liệu");
  return res.json();
}

export async function deleteRagSource(fullId: string): Promise<string> {
  const idOnly = fullId.split(":")[1]; // Cắt chuỗi 'sources_managed:id' lấy phần id thực tế
  const res = await fetch(`${BASE_RAG_URL}/api/rag-sources/${idOnly}`, { method: "DELETE" });
  const data = await res.json();
  return data.message;
}

export async function chatWithRag(question: string): Promise<RagResponse> {
  const formData = new FormData();
  formData.append("question", question);
  const res = await fetch(`${BASE_RAG_URL}/api/rag-chat`, { method: "POST", body: formData });
  if (!res.ok) throw new Error("Lỗi kết nối hỏi đáp RAG");
  return res.json();
}