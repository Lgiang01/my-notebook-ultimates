import { getApiBaseUrl } from "./health";

export interface DigestData {
  id: string;
  title: string;
  date: string;
  content: string;
  sourcesInDigest: { id: string; title: string; type: string }[];
  notesInDigest: { id: string; title: string }[];
  openQuestions: string[];
  todoNext: string[];
  createdAt: string;
}

export interface DailySummary {
  sourcesCount: number;
  notesCount: number;
  recentSources: { id: string; title: string; time: string }[];
  recentNotes: { id: string; title: string; time: string }[];
}

export async function fetchLatestDigest(
  baseUrl: string = getApiBaseUrl()
): Promise<DigestData | null> {
  const res = await fetch(`${baseUrl}/api/digest/latest`);
  if (!res.ok) {
    throw new Error(`Failed to fetch latest digest: ${res.statusText}`);
  }
  const data = await res.json();
  return data; // returns DigestData or null
}

export async function generateNewDigest(
  baseUrl: string = getApiBaseUrl()
): Promise<DigestData> {
  const res = await fetch(`${baseUrl}/api/digest/generate`, {
    method: "POST"
  });
  
  if (!res.ok) {
    let errorDetail = "Unknown error";
    try {
      const errorData = await res.json();
      errorDetail = errorData.detail || errorDetail;
    } catch {
      errorDetail = res.statusText || errorDetail;
    }
    
    // Check for Security Gate / Privacy Block
    if (res.status === 403) {
      throw new Error(`BẢO MẬT: ${errorDetail}`);
    }
    throw new Error(`Lỗi sinh Daily Digest: ${errorDetail}`);
  }
  
  const data = await res.json();
  return data;
}

export async function fetchDailySummary(
  baseUrl: string = getApiBaseUrl()
): Promise<DailySummary> {
  const res = await fetch(`${baseUrl}/api/digest/summary`);
  if (!res.ok) {
    throw new Error(`Failed to fetch daily summary: ${res.statusText}`);
  }
  const data = await res.json();
  return data;
}
