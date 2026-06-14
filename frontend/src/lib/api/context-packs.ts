import { getApiBaseUrl } from "./health";

export type ContextPack = {
  id: string;
  name: string;
  allowedProviderModes: Array<"local" | "private-lan" | "external">;
  description?: string;
};

export type Notebook = {
  id: string;
  name: string;
  description?: string;
  createdAt: string;
  sourcesCount: number;
  notesCount: number;
};

export type Source = {
  id: string;
  title: string;
  url?: string;
  content: string;
  createdAt: string;
};

export type Note = {
  id: string;
  title: string;
  content: string;
  createdAt: string;
  sourceId?: string;
};

export async function listNotebooks(): Promise<Notebook[]> {
  const baseUrl = getApiBaseUrl();
  const response = await fetch(`${baseUrl}/api/notebooks`);
  if (!response.ok) {
    throw new Error(`Failed to list notebooks: ${response.statusText}`);
  }
  const data = await response.json();
  return data.map((nb: any) => ({
    id: nb.id,
    name: nb.name,
    description: nb.description,
    createdAt: nb.created,
    sourcesCount: nb.source_count,
    notesCount: nb.note_count,
  }));
}

export async function getNotebookData(id: string): Promise<{
  notebook: Notebook;
  sources: Source[];
  notes: Note[];
}> {
  const baseUrl = getApiBaseUrl();
  
  const [nbRes, sourcesRes, notesRes] = await Promise.all([
    fetch(`${baseUrl}/api/notebooks/${id}`),
    fetch(`${baseUrl}/api/notebooks/${id}/sources`),
    fetch(`${baseUrl}/api/notebooks/${id}/notes`)
  ]);

  if (!nbRes.ok) {
    throw new Error(`Failed to fetch notebook ${id}: ${nbRes.statusText}`);
  }
  if (!sourcesRes.ok) {
    throw new Error(`Failed to fetch sources for notebook ${id}: ${sourcesRes.statusText}`);
  }
  if (!notesRes.ok) {
    throw new Error(`Failed to fetch notes for notebook ${id}: ${notesRes.statusText}`);
  }

  const nbData = await nbRes.json();
  const sourcesData = await sourcesRes.json();
  const notesData = await notesRes.json();

  const notebook: Notebook = {
    id: nbData.id,
    name: nbData.name,
    description: nbData.description,
    createdAt: nbData.created,
    sourcesCount: nbData.source_count,
    notesCount: nbData.note_count
  };

  const sources: Source[] = sourcesData.map((src: any) => ({
    id: src.id,
    title: src.title || "Tài liệu không tên",
    content: "", // Will be lazy-loaded
    createdAt: src.created
  }));

  const notes: Note[] = notesData.map((note: any) => ({
    id: note.id,
    title: note.title || "Ghi chú không tên",
    content: "", // Will be lazy-loaded
    createdAt: note.created
  }));

  return { notebook, sources, notes };
}

export async function getSourceDetail(id: string): Promise<Source> {
  const baseUrl = getApiBaseUrl();
  const response = await fetch(`${baseUrl}/api/notebooks/sources/${id}`);
  if (!response.ok) {
    throw new Error(`Failed to fetch source detail: ${response.statusText}`);
  }
  const data = await response.json();
  return {
    id: data.id,
    title: data.title || "Tài liệu không tên",
    content: data.full_text || "",
    createdAt: data.created,
  };
}

export async function getNoteDetail(id: string): Promise<Note> {
  const baseUrl = getApiBaseUrl();
  const response = await fetch(`${baseUrl}/api/notebooks/notes/${id}`);
  if (!response.ok) {
    throw new Error(`Failed to fetch note detail: ${response.statusText}`);
  }
  const data = await response.json();
  return {
    id: data.id,
    title: data.title || "Ghi chú không tên",
    content: data.content || "",
    createdAt: data.created,
  };
}

export async function getContextPack(
  contextPackId: string,
  baseUrl: string = getApiBaseUrl(),
  fetcher: typeof fetch = fetch
): Promise<ContextPack> {
  try {
    const response = await fetcher(`${baseUrl}/api/context-packs/${contextPackId}`);
    if (!response.ok) {
      throw new Error(`HTTP error! status: ${response.status}`);
    }
    const data = await response.json();
    return {
      id: data.context_pack_id || data.id || contextPackId,
      name: data.name || `Context Pack ${contextPackId}`,
      allowedProviderModes: data.provider_allowed_modes || ["local"],
      description: data.description
    };
  } catch (error) {
    console.error(`Failed to get context pack ${contextPackId}:`, error);
    throw error;
  }
}

export async function createContextPack(
  name: string,
  sourceIds: string[],
  noteIds: string[],
  allowedProviderModes?: string[],
  baseUrl: string = getApiBaseUrl(),
  fetcher: typeof fetch = fetch
): Promise<any> {
  const response = await fetcher(`${baseUrl}/api/context-packs`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      name,
      source_ids: sourceIds,
      note_ids: noteIds,
      allowed_provider_modes: allowedProviderModes || ["local"]
    }),
  });

  if (!response.ok) {
    throw new Error(`HTTP error! status: ${response.status}`);
  }

  return await response.json();
}

