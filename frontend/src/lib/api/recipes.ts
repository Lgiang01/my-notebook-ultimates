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
  try {
    const response = await fetcher(`${baseUrl}/api/recipes/runs/${runId}`);
    if (!response.ok) {
      throw new Error(`HTTP error! status: ${response.status}`);
    }
    const data = await response.json();
    return {
      id: data.id || data.run_id || runId,
      recipeId: data.recipe_id || "summarize",
      status: data.output_note_id ? "completed" : "running",
      result: data.output_note_id || "",
      createdAt: data.created || new Date().toISOString()
    };
  } catch (error) {
    console.error(`Failed to get recipe run ${runId}:`, error);
    return {
      id: runId,
      recipeId: "summarize",
      status: "failed",
      result: error instanceof Error ? error.message : String(error),
      createdAt: new Date().toISOString()
    };
  }
}

export async function triggerRecipeRun(
  recipeId: string,
  contextPackId: string,
  notebookId?: string,
  baseUrl: string = getApiBaseUrl(),
  fetcher: typeof fetch = fetch
): Promise<RecipeRun> {
  try {
    const response = await fetcher(`${baseUrl}/api/recipes/${recipeId}/runs`, {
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
      throw new Error(`HTTP error! status: ${response.status}`);
    }

    const data = await response.json();
    return {
      id: data.run_id || data.id || `run-${Math.random().toString(36).substr(2, 9)}`,
      recipeId,
      status: data.output_note_id ? "completed" : "running",
      result: data.output_note_id || "",
      createdAt: new Date().toISOString()
    };
  } catch (error) {
    console.error(`Failed to trigger recipe run for ${recipeId}:`, error);
    return {
      id: `failed-${Math.random().toString(36).substr(2, 9)}`,
      recipeId,
      status: "failed",
      result: error instanceof Error ? error.message : String(error),
      createdAt: new Date().toISOString()
    };
  }
}

export async function getNote(
  noteId: string,
  baseUrl: string = getApiBaseUrl(),
  fetcher: typeof fetch = fetch
): Promise<{ id: string; title: string; content: string }> {
  const response = await fetcher(`${baseUrl}/api/recipes/notes/${noteId}`);
  if (!response.ok) {
    throw new Error(`HTTP error! status: ${response.status}`);
  }
  return await response.json();
}
