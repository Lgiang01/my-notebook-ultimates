"use client";

import { useEffect, useState, useRef } from "react";
import { 
  listRecipes, 
  Recipe, 
  RecipeRun, 
  triggerRecipeRun, 
  getRecipeRun,
  getNote,
  RecipeApiError
} from "@/lib/api/recipes";
import { 
  listNotebooks, 
  Notebook, 
  createContextPack,
  getNotebookData,
  getSourceDetail,
  Source
} from "@/lib/api/context-packs";
import { createInboxItem } from "@/lib/api/inbox";
import { createNote } from "@/lib/api/notes";
import { NotificationModal, NotificationState, NotificationType } from "@/components/NotificationModal";
import { 
  Play, 
  Sparkles, 
  FileText, 
  Check, 
  AlertTriangle,
  Loader2,
  FileCode,
  ArrowRight,
  Save,
  BookOpen,
  Eye,
  Edit3
} from "lucide-react";
import { AssistantAnswer } from "@/components/AssistantAnswer";

export function StudioWorkspace() {
  const [recipes, setRecipes] = useState<Recipe[]>([]);
  const [selectedRecipe, setSelectedRecipe] = useState<Recipe | null>(null);
  const [notebooks, setNotebooks] = useState<Notebook[]>([]);
  const [selectedNotebookId, setSelectedNotebookId] = useState("");
  
  // Input & Real Source states
  const [inputMode, setInputMode] = useState<"text" | "notebook-source">("notebook-source");
  const [rawText, setRawText] = useState("");
  const [notebookSources, setNotebookSources] = useState<Source[]>([]);
  const [selectedSourceId, setSelectedSourceId] = useState("");
  const [selectedSourceDetail, setSelectedSourceDetail] = useState<Source | null>(null);
  const [isLoadingSources, setIsLoadingSources] = useState(false);

  // Run states
  const [activeRun, setActiveRun] = useState<RecipeRun | null>(null);
  const [runProgress, setRunProgress] = useState(0);
  const [draftContent, setDraftContent] = useState("");
  const [isEditingDraft, setIsEditingDraft] = useState(false);
  const [saveStatus, setSaveStatus] = useState<"idle" | "saving" | "saved">("idle");

  const [notification, setNotification] = useState<NotificationState>({
    isOpen: false,
    type: "success",
    title: "",
    message: ""
  });

  const showNotification = (type: NotificationType, title: string, message: string, details?: string) => {
    setNotification({
      isOpen: true,
      type,
      title,
      message,
      details
    });
  };

  const isMountedRef = useRef(true);
  const isRunningRef = useRef(false);
  const isSavingDraftRef = useRef(false);

  useEffect(() => {
    isMountedRef.current = true;
    async function loadData() {
      try {
        const [recipeList, nbs] = await Promise.all([
          listRecipes(),
          listNotebooks()
        ]);
        if (isMountedRef.current) {
          setRecipes(recipeList);
          if (recipeList.length > 0) setSelectedRecipe(recipeList[0]);
          setNotebooks(nbs);
          if (nbs.length > 0) setSelectedNotebookId(nbs[0].id);
        }
      } catch (err) {
        console.error("Failed to load studio assets", err);
      }
    }
    loadData();
    return () => {
      isMountedRef.current = false;
    };
  }, []);

  // Fetch real sources when selected notebook changes
  useEffect(() => {
    if (!selectedNotebookId) return;
    async function loadSources() {
      setIsLoadingSources(true);
      try {
        const data = await getNotebookData(selectedNotebookId);
        if (!isMountedRef.current) return;
        const srcs = data.sources || [];
        setNotebookSources(srcs);
        if (srcs.length > 0) {
          const firstId = srcs[0].id;
          setSelectedSourceId(firstId);
          try {
            const detail = await getSourceDetail(firstId);
            if (isMountedRef.current) setSelectedSourceDetail(detail);
          } catch {
            if (isMountedRef.current) setSelectedSourceDetail(srcs[0]);
          }
        } else {
          setSelectedSourceId("");
          setSelectedSourceDetail(null);
        }
      } catch (err) {
        console.error("Failed to load notebook sources", err);
      } finally {
        if (isMountedRef.current) setIsLoadingSources(false);
      }
    }
    loadSources();
  }, [selectedNotebookId]);

  const handleSelectSourceId = async (sourceId: string) => {
    setSelectedSourceId(sourceId);
    const found = notebookSources.find(s => s.id === sourceId);
    if (found) setSelectedSourceDetail(found);
    try {
      const detail = await getSourceDetail(sourceId);
      if (isMountedRef.current) setSelectedSourceDetail(detail);
    } catch (err) {
      console.error("Failed to fetch source detail", err);
    }
  };

  const handleRunRecipe = async () => {
    if (!selectedRecipe || isRunningRef.current) return;

    let targetSourceId = "";

    if (inputMode === "text") {
      if (!rawText.trim()) {
        showNotification("error", "Thiếu nội dung", "Vui lòng nhập văn bản thô vào ô bên dưới!");
        return;
      }

      isRunningRef.current = true;
      setDraftContent("");
      setRunProgress(10);
      setActiveRun({
        id: `run-${Math.random().toString(36).substr(2, 9)}`,
        recipeId: selectedRecipe.id,
        status: "running",
        createdAt: new Date().toISOString()
      });

      try {
        setRunProgress(20);
        const sourceTitle = `Studio Text Source - ${selectedRecipe.name} (${new Date().toLocaleTimeString("vi-VN")})`;
        const sourceData = await createInboxItem(sourceTitle, rawText, selectedNotebookId || undefined);
        targetSourceId = sourceData.id;
      } catch (err) {
        showNotification("error", "Lỗi tạo nguồn", err instanceof Error ? err.message : String(err));
        isRunningRef.current = false;
        return;
      }
    } else {
      if (!selectedSourceId) {
        showNotification("error", "Chưa chọn nguồn", "Vui lòng chọn một tài liệu nguồn từ danh sách Sổ tay!");
        return;
      }
      targetSourceId = selectedSourceId;
      isRunningRef.current = true;
      setDraftContent("");
      setRunProgress(10);
      setActiveRun({
        id: `run-${Math.random().toString(36).substr(2, 9)}`,
        recipeId: selectedRecipe.id,
        status: "running",
        createdAt: new Date().toISOString()
      });
    }

    try {
      setRunProgress(40);
      const contextPackTitle = `Studio Context Pack - ${selectedRecipe.name} (${new Date().toLocaleTimeString("vi-VN")})`;
      const contextPackData = await createContextPack(contextPackTitle, [targetSourceId], []);
      const contextPackId = contextPackData.id;

      if (!isMountedRef.current) return;

      setRunProgress(60);
      const recipeRun = await triggerRecipeRun(
        selectedRecipe.id,
        contextPackId,
        selectedNotebookId || undefined
      );

      if (isMountedRef.current) {
        setActiveRun(recipeRun);
      }

      const initialNoteId = recipeRun.result;
      if (initialNoteId || recipeRun.status === "completed") {
        if (initialNoteId) {
          const noteData = await getNote(initialNoteId);
          if (isMountedRef.current) {
            setDraftContent(noteData.content || "");
            setActiveRun({ ...recipeRun, status: "completed", result: initialNoteId });
            setRunProgress(100);
            showNotification("success", "Thực thi Recipe AI thành công!", `Đã tổng hợp nội dung kết quả mới cho bản thảo.`);
            return;
          }
        }
      }

      const runId = recipeRun.id;
      let isDone = false;
      let attempts = 0;
      const maxAttempts = 60;

      while (!isDone && attempts < maxAttempts && isMountedRef.current) {
        attempts++;
        await new Promise(resolve => setTimeout(resolve, 1000));
        
        if (!isMountedRef.current) break;
        
        try {
          const runStatus = await getRecipeRun(runId);
          if (!isMountedRef.current) break;
          
          if (runStatus.status === "completed" || !!runStatus.result) {
            isDone = true;
            if (isMountedRef.current) setRunProgress(90);
            
            const noteId = runStatus.result;
            if (noteId) {
              const noteData = await getNote(noteId);
              if (isMountedRef.current) {
                setDraftContent(noteData.content || "");
                setActiveRun({ ...runStatus, status: "completed", result: noteId });
                setRunProgress(100);
                showNotification("success", "Thực thi Recipe AI thành công!", `Đã tổng hợp nội dung kết quả mới cho bản thảo.`);
              }
            } else {
              throw new Error("Không tìm thấy output_note_id từ recipe run");
            }
          } else if (runStatus.status === "failed") {
            isDone = true;
            throw new Error("Recipe run thất bại trên backend");
          }
        } catch (pollErr) {
          console.error("Lỗi khi polling trạng thái recipe run:", pollErr);
          if (pollErr instanceof RecipeApiError || attempts >= maxAttempts) {
            throw pollErr;
          }
        }
      }

      if (!isMountedRef.current) return;

      if (!isDone) {
        throw new Error("Thời gian chờ recipe run kết thúc vượt quá giới hạn");
      }

    } catch (err) {
      console.error("Lỗi khi thực hiện chạy Recipe AI:", err);
      if (isMountedRef.current) {
        showNotification("error", "Chạy Recipe AI thất bại", err instanceof Error ? err.message : String(err));
        setActiveRun(null);
        setRunProgress(0);
      }
    } finally {
      isRunningRef.current = false;
    }
  };

  const handleSaveDraftToNotebook = async () => {
    if (!draftContent.trim() || saveStatus === "saving" || isSavingDraftRef.current) return;
    isSavingDraftRef.current = true;
    setSaveStatus("saving");
    try {
      const noteTitle = selectedRecipe 
        ? `Studio Draft - ${selectedRecipe.name} (${new Date().toLocaleDateString()})` 
        : `Draft Note (${new Date().toLocaleDateString()})`;
      
      await createNote(
        selectedNotebookId || undefined,
        noteTitle,
        draftContent,
        "human",
      );

      if (isMountedRef.current) {
        setSaveStatus("saved");
        setTimeout(() => {
          if (isMountedRef.current) {
            setSaveStatus("idle");
          }
        }, 2000);
      }
    } catch (err) {
      console.error("Lỗi khi lưu bản nháp vào Notebook:", err);
      if (isMountedRef.current) {
        setSaveStatus("idle");
        alert(`Lưu bản nháp thất bại: ${err instanceof Error ? err.message : String(err)}`);
      }
    } finally {
      isSavingDraftRef.current = false;
    }
  };

  return (
    <div className="grid grid-cols-1 xl:grid-cols-12 gap-6 h-[calc(100vh-180px)]">
      
      {/* Left Column: Recipe Selector & Raw Source Input (5 cols) */}
      <div className="xl:col-span-5 flex flex-col gap-6 h-full">
        
        {/* Recipe Selection Panel */}
        <div className="border border-line rounded-lg bg-panel p-4 shadow-sm flex flex-col gap-3">
          <h2 className="text-sm font-semibold flex items-center gap-1.5 text-accent">
            <Sparkles className="h-4.5 w-4.5" />
            1. Chọn Recipe AI
          </h2>
          
          <div className="flex flex-col gap-2">
            {recipes.map(recipe => {
              const isSelected = selectedRecipe?.id === recipe.id;
              return (
                <button
                  key={recipe.id}
                  type="button"
                  aria-pressed={isSelected}
                  onClick={() => setSelectedRecipe(recipe)}
                  className={`p-3 rounded-lg border text-left flex flex-col gap-1 transition-all ${
                    isSelected
                      ? "border-accent bg-accent-soft/20 ring-1 ring-accent"
                      : "border-line bg-white hover:bg-gray-50"
                  }`}
                >
                  <span className="font-semibold text-xs text-ink">{recipe.name}</span>
                  <span className="text-[11px] text-muted">{recipe.description}</span>
                </button>
              );
            })}
          </div>
        </div>

        {/* Source Text Input Panel */}
        <div className="border border-line rounded-lg bg-panel p-4 shadow-sm flex-1 flex flex-col gap-3">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold flex items-center gap-1.5 text-accent">
              <FileText className="h-4.5 w-4.5" />
              2. Nội dung nguồn
            </h2>
            <div className="flex border border-line rounded-md overflow-hidden text-xs">
              <button
                type="button"
                aria-pressed={inputMode === "notebook-source"}
                onClick={() => setInputMode("notebook-source")}
                className={`px-3 py-1 font-semibold ${inputMode === "notebook-source" ? "bg-accent text-white" : "bg-white text-muted hover:bg-gray-50"}`}
              >
                Chọn Nguồn Sổ tay
              </button>
              <button
                type="button"
                aria-pressed={inputMode === "text"}
                onClick={() => setInputMode("text")}
                className={`px-3 py-1 font-semibold ${inputMode === "text" ? "bg-accent text-white" : "bg-white text-muted hover:bg-gray-50"}`}
              >
                Nhập Text
              </button>
            </div>
          </div>

          {inputMode === "text" ? (
            <textarea
              placeholder="Nhập hoặc dán văn bản thô vào đây để biến đổi bằng AI..."
              value={rawText}
              onChange={(e) => setRawText(e.target.value)}
              className="flex-1 w-full p-3 border border-line rounded-md text-xs focus:outline-none focus:ring-1 focus:ring-accent resize-none placeholder-gray-400 min-h-[150px]"
            />
          ) : (
            <div className="flex-1 flex flex-col gap-3">
              <select
                value={selectedSourceId}
                onChange={(e) => handleSelectSourceId(e.target.value)}
                disabled={isLoadingSources || notebookSources.length === 0}
                className="w-full px-3 py-2 border border-line rounded-md text-xs focus:outline-none focus:ring-1 focus:ring-accent bg-white font-semibold text-ink"
              >
                {notebookSources.length === 0 ? (
                  <option value="" disabled>-- Sổ tay chưa có tài liệu nguồn --</option>
                ) : (
                  notebookSources.map((src) => (
                    <option key={src.id} value={src.id}>
                      📄 {src.title}
                    </option>
                  ))
                )}
              </select>

              <div className="flex-1 bg-gray-50/80 border border-line border-dashed rounded-md p-3 text-[11px] text-muted overflow-y-auto whitespace-pre-wrap max-h-[250px] font-mono leading-relaxed">
                {isLoadingSources ? (
                  <div className="flex items-center gap-1.5 text-accent font-semibold">
                    <Loader2 className="w-3.5 h-3.5 animate-spin" /> Đang nạp danh sách tài liệu từ Sổ tay...
                  </div>
                ) : selectedSourceDetail ? (
                  selectedSourceDetail.content || `[Tài liệu: ${selectedSourceDetail.title} - Nội dung sẵn sàng cho AI Recipe]`
                ) : (
                  "Chưa chọn tài liệu nguồn nào."
                )}
              </div>
            </div>
          )}

          <button
            onClick={handleRunRecipe}
            disabled={activeRun?.status === "running"}
            className="w-full flex items-center justify-center gap-2 py-2.5 bg-accent hover:bg-accent/90 text-white font-medium rounded-md text-xs transition-all shadow-sm disabled:opacity-50"
          >
            {activeRun?.status === "running" ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" />
                <span>Đang chạy Recipe ({runProgress}%)</span>
              </>
            ) : (
              <>
                <Play className="h-4 w-4 fill-white" />
                <span>Chạy Recipe AI</span>
              </>
            )}
          </button>
        </div>

      </div>

      {/* Right Column: Drafting / Editor Workspace (7 cols) */}
      <div className="xl:col-span-7 border border-line rounded-lg bg-panel shadow-sm flex flex-col h-full overflow-hidden">
        
        {/* Editor Header */}
        <div className="p-4 border-b border-line bg-gray-50 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <FileCode className="h-5 w-5 text-accent" />
            <span className="font-semibold text-sm">Kết quả biến đổi & Soạn thảo bản nháp</span>
          </div>

          <div className="flex items-center gap-3">
            {draftContent && (
              <button
                type="button"
                onClick={() => setIsEditingDraft(!isEditingDraft)}
                className="px-2.5 py-1 text-xs font-semibold border border-line rounded bg-white hover:bg-gray-100 transition-colors flex items-center gap-1 text-ink shadow-2xs"
              >
                {isEditingDraft ? <Eye className="w-3.5 h-3.5 text-accent" /> : <Edit3 className="w-3.5 h-3.5 text-accent" />}
                <span>{isEditingDraft ? "Xem bản đẹp" : "Soạn thảo"}</span>
              </button>
            )}

            {/* Target Notebook Selector */}
            <div className="flex items-center gap-1.5 text-xs">
              <label htmlFor="notebook-select" className="text-muted">Notebook lưu:</label>
              <select
                id="notebook-select"
                value={selectedNotebookId}
                onChange={(e) => setSelectedNotebookId(e.target.value)}
                className="px-2 py-1 border border-line rounded bg-white text-xs font-semibold focus:outline-none"
              >
                {notebooks.map(nb => (
                  <option key={nb.id} value={nb.id}>{nb.name}</option>
                ))}
              </select>
            </div>

            <button
              onClick={handleSaveDraftToNotebook}
              disabled={!draftContent.trim() || saveStatus === "saving"}
              className="flex items-center gap-1 px-4 py-1.5 bg-accent hover:bg-accent/90 text-white font-medium rounded text-xs transition-colors disabled:opacity-50"
            >
              {saveStatus === "saving" ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : saveStatus === "saved" ? (
                <Check className="h-3.5 w-3.5" />
              ) : (
                <Save className="h-3.5 w-3.5" />
              )}
              <span>{saveStatus === "saving" ? "Đang lưu..." : saveStatus === "saved" ? "Đã lưu!" : "Lưu vào Notebook"}</span>
            </button>
          </div>
        </div>

        {/* Editor Textarea */}
        <div className="flex-1 p-5 relative overflow-y-auto">
          {activeRun?.status === "running" && (
            <div className="absolute inset-0 bg-white flex flex-col items-center justify-center gap-3 z-20 p-6 text-center">
              <Loader2 className="h-9 w-9 animate-spin text-accent" />
              <div className="text-sm font-bold text-accent">AI đang phân tích và soạn thảo...</div>
              <div className="text-xs text-muted">Chạy hoàn toàn cục bộ trên CPU/GPU của bạn ({runProgress}%)</div>
            </div>
          )}

          {draftContent ? (
            isEditingDraft ? (
              <textarea
                value={draftContent}
                onChange={(e) => setDraftContent(e.target.value)}
                className="w-full h-full font-serif text-[14.5px] leading-relaxed text-ink/95 border-none outline-none resize-none focus:ring-0 bg-transparent min-h-[300px]"
              />
            ) : (
              <div className="h-full">
                <AssistantAnswer text={draftContent} />
              </div>
            )
          ) : activeRun?.status !== "running" ? (
            <div className="w-full h-full flex flex-col items-center justify-center text-muted text-xs border border-dashed border-line rounded-lg bg-gray-50/50 p-6 text-center">
              <ArrowRight className="h-8 w-8 text-muted/40 mb-2" />
              <span>Chưa có nội dung chạy Recipe.</span>
              <span className="mt-1">Chọn một Recipe và nhấn &quot;Chạy Recipe AI&quot; ở cột bên trái.</span>
            </div>
          ) : null}
        </div>

        {/* Editor Footer / Info */}
        <div className="p-3 border-t border-line bg-gray-50 text-[10px] text-muted flex justify-between">
          <span>Draft Editor • Hỗ trợ định dạng Markdown</span>
          {activeRun && (
            <span className="flex items-center gap-1 font-semibold text-accent">
              <Check className="h-3 w-3" /> Recipe chạy thành công cục bộ
            </span>
          )}
        </div>

      </div>

      {/* Notification Modal */}
      <NotificationModal
        notification={notification}
        onClose={() => setNotification((prev) => ({ ...prev, isOpen: false }))}
      />
    </div>
  );
}
