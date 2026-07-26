import { getApiBaseUrl } from "./health";

export type Recipe = {
  id: string;
  name: string;
  description: string;
  promptTemplate: string;
};

export type RecipeRun = {
  id: string;
  recipeId: string;
  status: "pending" | "running" | "completed" | "failed";
  result?: string;
  createdAt: string;
};

export class RecipeApiError extends Error {
  constructor(
    message: string,
    public readonly status: number,
  ) {
    super(message);
    this.name = "RecipeApiError";
  }
}

export async function listRecipes(): Promise<Recipe[]> {
  return [
    {
      id: "summarize",
      name: "Tóm tắt tài liệu nguồn",
      description: "Tạo một bản tóm tắt có cấu trúc gồm các ý chính và kết luận.",
      promptTemplate: "Hãy tóm tắt văn bản sau:\n\n{text}"
    },
    {
      id: "extract-qa",
      name: "Trích xuất câu hỏi/trả lời (Q&A)",
      description: "Tìm và trích xuất các cặp câu hỏi - trả lời hữu ích từ tài liệu.",
      promptTemplate: "Trích xuất các câu hỏi và câu trả lời tương ứng từ văn bản sau:\n\n{text}"
    },
    {
      id: "action-items",
      name: "Trích xuất công việc (Action Items)",
      description: "Liệt kê các đầu việc cần làm, người phụ trách và thời hạn.",
      promptTemplate: "Hãy trích xuất các action items hoặc công việc cần thực hiện từ văn bản sau:\n\n{text}"
    }
  ];
}

export async function getRecipeRun(
  runId: string,
  baseUrl: string = getApiBaseUrl(),
  fetcher: typeof fetch = fetch
): Promise<RecipeRun> {
  const response = await fetcher(`${baseUrl}/api/recipes/runs/${encodeURIComponent(runId)}`);
  if (!response.ok) {
    throw new RecipeApiError(`Không thể lấy trạng thái Recipe: HTTP ${response.status}`, response.status);
  }

  const data = await response.json();
  const noteId = data.result || data.output_note_id || "";
  const isCompleted = data.status === "completed" || data.status === "PASS" || !!noteId;
  return {
    id: data.id || data.run_id || runId,
    recipeId: data.recipe_id || "summarize",
    status: data.status === "failed" ? "failed" : (isCompleted ? "completed" : "running"),
    result: noteId,
    createdAt: data.created || data.created_at || new Date().toISOString()
  };
}

export async function triggerRecipeRun(
  recipeId: string,
  contextPackId: string,
  notebookId?: string,
  baseUrl: string = getApiBaseUrl(),
  fetcher: typeof fetch = fetch
): Promise<RecipeRun> {
  const response = await fetcher(`${baseUrl}/api/recipes/${encodeURIComponent(recipeId)}/runs`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      context_pack_id: contextPackId,
      output: {
        save_as_note: true,
        notebook_id: notebookId || undefined,
      }
    }),
  });

  if (!response.ok) {
    throw new RecipeApiError(`Không thể chạy Recipe AI: HTTP ${response.status}`, response.status);
  }

  const data = await response.json();
  return {
    id: data.run_id || data.id || `run-${Math.random().toString(36).substr(2, 9)}`,
    recipeId,
    status: data.output_note_id ? "completed" : "running",
    result: data.output_note_id || "",
    createdAt: new Date().toISOString()
  };
}

export async function getNote(
  noteId: string,
  baseUrl: string = getApiBaseUrl(),
  fetcher: typeof fetch = fetch
): Promise<{ id: string; title: string; content: string }> {
  const response = await fetcher(`${baseUrl}/api/recipes/notes/${encodeURIComponent(noteId)}`);
  if (!response.ok) {
    throw new RecipeApiError(`Không thể lấy kết quả Recipe: HTTP ${response.status}`, response.status);
  }
  return await response.json();
}
