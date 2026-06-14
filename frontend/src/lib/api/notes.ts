import { getApiBaseUrl } from "./health";
import { Note } from "./context-packs";

// New signature (requested by subagent instructions)
export async function createNote(
  notebookId: string,
  title: string,
  content: string
): Promise<Note>;

// Old signature (for backward compatibility with StudioWorkspace.tsx)
export async function createNote(
  title: string,
  content: string,
  notebookId?: string,
  noteType?: string
): Promise<Note>;

// Implementation
export async function createNote(
  first: string,
  second: string,
  third?: string,
  fourth?: string
): Promise<Note> {
  let notebookId: string | undefined;
  let title: string;
  let content: string;
  let noteType: string = "human";

  // Determine signature:
  // - New: createNote(notebookId, title, content)
  // - Old: createNote(title, content, notebookId, noteType)
  let isNewSignature = false;
  if (typeof third === "string") {
    if (first.startsWith("notebook:") && !third.startsWith("notebook:")) {
      isNewSignature = true;
    }
  }

  if (isNewSignature) {
    notebookId = first;
    title = second;
    content = third || "";
    if (fourth) {
      noteType = fourth;
    }
  } else {
    title = first;
    content = second;
    notebookId = third;
    if (fourth) {
      noteType = fourth;
    }
  }

  const baseUrl = getApiBaseUrl();
  const response = await fetch(`${baseUrl}/api/notebooks/notes`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      title,
      content,
      note_type: noteType,
      notebook_id: notebookId || null,
    }),
  });

  if (!response.ok) {
    throw new Error(`Failed to create note: ${response.statusText}`);
  }

  const data = await response.json();
  return {
    id: data.id,
    title: data.title || "Ghi chú không tên",
    content: data.content || "",
    createdAt: data.created || "",
  };
}

export async function updateNote(
  noteId: string,
  title: string,
  content: string
): Promise<Note> {
  const baseUrl = getApiBaseUrl();
  const response = await fetch(`${baseUrl}/api/notebooks/notes/${noteId}`, {
    method: "PATCH",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      title,
      content,
    }),
  });

  if (!response.ok) {
    throw new Error(`Failed to update note: ${response.statusText}`);
  }

  const data = await response.json();
  return {
    id: data.id,
    title: data.title || "Ghi chú không tên",
    content: data.content || "",
    createdAt: data.created || "",
  };
}

export async function deleteNote(noteId: string): Promise<void> {
  const baseUrl = getApiBaseUrl();
  const response = await fetch(`${baseUrl}/api/notebooks/notes/${noteId}`, {
    method: "DELETE",
  });

  if (!response.ok) {
    throw new Error(`Failed to delete note: ${response.statusText}`);
  }
}

export async function askNotebook(
  notebookId: string,
  message: string,
  selectedSources: string[],
  selectedNotes: string[]
): Promise<{ text: string; citations: string[] }> {
  const baseUrl = getApiBaseUrl();
  const response = await fetch(`${baseUrl}/api/notebooks/${notebookId}/ask`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      message,
      selected_sources: selectedSources,
      selected_notes: selectedNotes,
    }),
  });

  if (!response.ok) {
    throw new Error(`Failed to ask notebook: ${response.statusText}`);
  }

  const data = await response.json();
  return {
    text: data.text,
    citations: data.citations || [],
  };
}
