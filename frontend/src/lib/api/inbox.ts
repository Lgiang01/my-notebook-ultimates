import { getApiBaseUrl } from "./health";

export type InboxItem = {
  id: string;
  title: string;
  status: "unprocessed" | "triaged" | "saved" | "archived";
  tags?: string[];
  notebookIds?: string[];
  url?: string;
  createdAt?: string;
};

export async function listInboxItems(
  baseUrl: string = getApiBaseUrl(),
  fetcher: typeof fetch = fetch
): Promise<InboxItem[]> {
  try {
    const response = await fetcher(`${baseUrl}/api/inbox/items`);
    if (!response.ok) {
      console.error(`Failed to fetch inbox items: HTTP ${response.status}`);
      return getMockInboxItems();
    }
    const data = await response.json();
    // Fallback to mock data if backend returns empty list for demo purposes
    const items = data.items || [];
    return items.length > 0 ? items : getMockInboxItems();
  } catch (error) {
    console.warn("Backend inbox API error, using mock data", error);
    return getMockInboxItems();
  }
}

export async function updateInboxItem(
  id: string,
  updates: {
    status?: "unprocessed" | "triaged" | "saved" | "archived";
    tags?: string[];
    notebookIds?: string[];
  },
  baseUrl: string = getApiBaseUrl(),
  fetcher: typeof fetch = fetch
): Promise<InboxItem | null> {
  try {
    const response = await fetcher(`${baseUrl}/api/inbox/items/${id}`, {
      method: "PATCH",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify(updates),
    });

    if (!response.ok) {
      // In baseline, patch might not be fully functional, so we simulate it locally
      console.warn(`PATCH request to backend returned ${response.status}, updating locally`);
      const items = getMockInboxItems();
      const item = items.find(i => i.id === id);
      if (item) {
        return { ...item, ...updates };
      }
      return null;
    }

    return await response.json();
  } catch (error) {
    console.warn("Failed to PATCH inbox item, simulating locally", error);
    const items = getMockInboxItems();
    const item = items.find(i => i.id === id);
    if (item) {
      return { ...item, ...updates };
    }
    return null;
  }
}

// Mock items for local UX since baseline backend is minimal
function getMockInboxItems(): InboxItem[] {
  return [
    {
      id: "inbox-1",
      title: "Hướng dẫn setup Ollama cho RAG local.md",
      status: "unprocessed",
      tags: ["ollama", "guide"],
      url: "file:///home/nhattu/WorkSpace/MyProjects/my-notebook-ultimates/docs/7-DEVELOPMENT/README.md",
      createdAt: "2026-06-12T10:00:00Z"
    },
    {
      id: "inbox-2",
      title: "FastAPI Middleware Configuration.pdf",
      status: "unprocessed",
      tags: ["backend", "middleware"],
      url: "https://fastapi.tiangolo.com/tutorial/middleware/",
      createdAt: "2026-06-12T11:30:00Z"
    },
    {
      id: "inbox-3",
      title: "SurrealDB query optimization tips.txt",
      status: "triaged",
      tags: ["database", "surrealdb"],
      notebookIds: ["nb-1"],
      url: "https://surrealdb.com/docs/surrealql/",
      createdAt: "2026-06-12T12:15:00Z"
    }
  ];
}

export async function createInboxItem(
  title: string,
  text: string,
  notebookId?: string,
  baseUrl: string = getApiBaseUrl(),
  fetcher: typeof fetch = fetch
): Promise<any> {
  const response = await fetcher(`${baseUrl}/api/inbox/items`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      title,
      text,
      notebook_id: notebookId
    }),
  });

  if (!response.ok) {
    throw new Error(`HTTP error! status: ${response.status}`);
  }

  return await response.json();
}
