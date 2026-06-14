"use client";

import { useEffect, useState, useRef } from "react";
import { 
  getNotebookData, 
  Notebook, 
  Source, 
  Note,
  createContextPack,
  getSourceDetail,
  getNoteDetail
} from "@/lib/api/context-packs";
import {
  listRecipes,
  triggerRecipeRun,
  getRecipeRun,
  getNote,
  Recipe,
  RecipeRun
} from "@/lib/api/recipes";
import { triggerExport } from "@/lib/api/exports";
import { createNote, updateNote, deleteNote, askNotebook } from "@/lib/api/notes";
import { 
  FileText, 
  Edit3, 
  MessageSquare, 
  BookOpen, 
  Plus, 
  Send, 
  Trash2, 
  Bookmark, 
  ExternalLink,
  ShieldCheck,
  Sparkles,
  Loader2
} from "lucide-react";

type Workspace3ColsProps = {
  notebookId: string;
};

type Message = {
  sender: "user" | "ai";
  text: string;
  citations?: string[];
};

export function Workspace3Cols({ notebookId }: Workspace3ColsProps) {
  const [notebook, setNotebook] = useState<Notebook | null>(null);
  const [sources, setSources] = useState<Source[]>([]);
  const [notes, setNotes] = useState<Note[]>([]);
  const [activeTab, setActiveTab] = useState<"sources" | "notes">("sources");
  
  const isMountedRef = useRef(true);
  const activeSourceIdRef = useRef<string | null>(null);
  const activeNoteIdRef = useRef<string | null>(null);

  useEffect(() => {
    isMountedRef.current = true;
    return () => {
      isMountedRef.current = false;
    };
  }, []);
  
  // Selected detail states
  const [selectedSource, setSelectedSource] = useState<Source | null>(null);
  const [selectedNote, setSelectedNote] = useState<Note | null>(null);
  const [isEditingNote, setIsEditingNote] = useState(false);
  const [noteFormTitle, setNoteFormTitle] = useState("");
  const [noteFormContent, setNoteFormContent] = useState("");

  // Checkbox selection states
  const [selectedSourceIds, setSelectedSourceIds] = useState<string[]>([]);
  const [selectedNoteIds, setSelectedNoteIds] = useState<string[]>([]);

  // Studio & Export states
  const [rightPanelTab, setRightPanelTab] = useState<"copilot" | "studio">("copilot");
  const [recipes, setRecipes] = useState<Recipe[]>([]);
  const [selectedRecipeId, setSelectedRecipeId] = useState("summarize");
  const [contextPackName, setContextPackName] = useState("");
  const [createdContextPackId, setCreatedContextPackId] = useState<string | null>(null);
  const [isCreatingPack, setIsCreatingPack] = useState(false);
  
  // Recipe running states
  const [activeRun, setActiveRun] = useState<RecipeRun | null>(null);
  const [runProgress, setRunProgress] = useState(0);
  const [recipeResultNote, setRecipeResultNote] = useState<Note | null>(null);

  // Export states
  const [exportFormat, setExportFormat] = useState<"markdown" | "json" | "obsidian">("markdown");
  const [isExporting, setIsExporting] = useState(false);
  const [exportResult, setExportResult] = useState<string | null>(null);
  const [exportError, setExportError] = useState<string | null>(null);

  // Chat states
  const [messages, setMessages] = useState<Message[]>([
    {
      sender: "ai",
      text: "Xin chào! Tôi là AI Assistant của bạn. Tôi có thể giúp bạn trả lời các câu hỏi dựa trên các tài liệu nguồn có trong notebook này.",
    }
  ]);
  const [inputMessage, setInputMessage] = useState("");
  const [isTyping, setIsTyping] = useState(false);

  useEffect(() => {
    async function loadRecipesData() {
      try {
        const recipeList = await listRecipes();
        setRecipes(recipeList);
      } catch (err) {
        console.error("Failed to load recipes in workspace", err);
      }
    }
    loadRecipesData();
  }, []);

  useEffect(() => {
    async function loadData() {
      try {
        const data = await getNotebookData(notebookId);
        setNotebook(data.notebook);
        setSources(data.sources);
        setNotes(data.notes);
        if (data.sources.length > 0) {
          // Lazy load the first source content
          try {
            const detail = await getSourceDetail(data.sources[0].id);
            setSelectedSource(detail);
          } catch (err) {
            console.error("Failed to lazy load first source detail", err);
            setSelectedSource(data.sources[0]);
          }
        }
      } catch (err) {
        console.error("Failed to load notebook data", err);
      }
    }
    loadData();
  }, [notebookId]);

  const handleSelectSource = async (src: Source) => {
    setIsEditingNote(false);
    activeSourceIdRef.current = src.id;
    if (src.content) {
      setSelectedSource(src);
      return;
    }
    setSelectedSource(src); // set temporarily
    try {
      const detail = await getSourceDetail(src.id);
      if (activeSourceIdRef.current === src.id) {
        setSelectedSource(detail);
      }
      // Cache details in source list state
      setSources(prev => prev.map(s => s.id === src.id ? { ...s, content: detail.content } : s));
    } catch (err) {
      console.error("Failed to load source detail", err);
    }
  };

  const handleSelectNote = async (note: Note) => {
    setIsEditingNote(true);
    setActiveTab("notes");
    activeNoteIdRef.current = note.id;
    if (note.content) {
      setSelectedNote(note);
      setNoteFormTitle(note.title);
      setNoteFormContent(note.content);
      return;
    }
    setSelectedNote(note); // set temporarily
    setNoteFormTitle(note.title);
    setNoteFormContent("");
    try {
      const detail = await getNoteDetail(note.id);
      if (activeNoteIdRef.current === note.id) {
        setSelectedNote(detail);
        setNoteFormTitle(detail.title);
        setNoteFormContent(detail.content);
      }
      // Cache details in note list state
      setNotes(prev => prev.map(n => n.id === note.id ? { ...n, title: detail.title, content: detail.content } : n));
    } catch (err) {
      console.error("Failed to load note detail", err);
    }
  };

  const handleCreateNote = async () => {
    try {
      const newNote = await createNote(notebookId, "Ghi chú mới", "Nội dung ghi chú của bạn...");
      setNotes(prev => [newNote, ...prev]);
      setSelectedNote(newNote);
      setNoteFormTitle(newNote.title);
      setNoteFormContent(newNote.content);
      setIsEditingNote(true);
      setActiveTab("notes");
    } catch (err) {
      console.error("Lỗi khi tạo ghi chú:", err);
      alert("Không thể tạo ghi chú. Vui lòng thử lại!");
    }
  };

  const handleSaveNote = async () => {
    if (!selectedNote) return;
    try {
      const updatedNote = await updateNote(selectedNote.id, noteFormTitle, noteFormContent);
      setNotes(prev => prev.map(n => n.id === selectedNote.id ? updatedNote : n));
      setSelectedNote(updatedNote);
      setIsEditingNote(false);
    } catch (err) {
      console.error("Lỗi khi cập nhật ghi chú:", err);
      alert("Không thể lưu ghi chú. Vui lòng thử lại!");
    }
  };

  const handleDeleteNote = async (id: string) => {
    if (!confirm("Bạn có chắc chắn muốn xóa ghi chú này không?")) return;
    try {
      await deleteNote(id);
      setNotes(prev => prev.filter(n => n.id !== id));
      if (selectedNote?.id === id) {
        setSelectedNote(null);
        setIsEditingNote(false);
      }
    } catch (err) {
      console.error("Lỗi khi xóa ghi chú:", err);
      alert("Không thể xóa ghi chú. Vui lòng thử lại!");
    }
  };

  const handleSendMessage = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!inputMessage.trim()) return;

    const userMsg = inputMessage;
    setMessages(prev => [...prev, { sender: "user", text: userMsg }]);
    setInputMessage("");
    setIsTyping(true);

    try {
      const result = await askNotebook(
        notebookId,
        userMsg,
        selectedSourceIds,
        selectedNoteIds
      );

      if (isMountedRef.current) {
        setMessages(prev => [
          ...prev,
          {
            sender: "ai",
            text: result.text,
            citations: result.citations,
          },
        ]);
      }
    } catch (err) {
      console.error("Lỗi khi trò chuyện với notebook:", err);
      if (isMountedRef.current) {
        setMessages(prev => [
          ...prev,
          {
            sender: "ai",
            text: "Xin lỗi, đã xảy ra lỗi khi xử lý câu hỏi của bạn. Vui lòng thử lại!",
          },
        ]);
      }
    } finally {
      if (isMountedRef.current) {
        setIsTyping(false);
      }
    }
  };

  const handleCitationClick = (citationId: string) => {
    if (citationId.startsWith("source:")) {
      const src = sources.find(s => s.id === citationId);
      if (src) {
        handleSelectSource(src);
      }
    } else if (citationId.startsWith("note:")) {
      const note = notes.find(n => n.id === citationId);
      if (note) {
        handleSelectNote(note);
      }
    }
  };

  const getCitationTitle = (citationId: string) => {
    if (citationId.startsWith("source:")) {
      const src = sources.find(s => s.id === citationId);
      return src ? src.title : citationId;
    } else if (citationId.startsWith("note:")) {
      const note = notes.find(n => n.id === citationId);
      return note ? note.title : citationId;
    }
    return citationId;
  };

  const handleCreateContextPack = async () => {
    if (selectedSourceIds.length === 0 && selectedNoteIds.length === 0) {
      alert("Vui lòng chọn ít nhất một tài liệu nguồn hoặc ghi chú!");
      return;
    }
    
    setIsCreatingPack(true);
    const defaultName = contextPackName.trim() || `Context Pack - ${notebook?.name || "Notebook"} (${new Date().toLocaleTimeString("vi-VN")})`;
    
    try {
      const pack = await createContextPack(defaultName, selectedSourceIds, selectedNoteIds);
      setCreatedContextPackId(pack.id || pack.context_pack_id);
      setContextPackName(defaultName);
      alert(`Đã tạo Context Pack thật thành công! ID: ${pack.id || pack.context_pack_id}`);
    } catch (err) {
      console.error("Lỗi khi tạo Context Pack:", err);
      alert(`Không thể tạo Context Pack: ${err instanceof Error ? err.message : String(err)}`);
    } finally {
      setIsCreatingPack(false);
    }
  };

  const handleRunRecipe = async () => {
    if (!createdContextPackId) {
      alert("Vui lòng tạo Context Pack trước!");
      return;
    }
    
    setRunProgress(10);
    setRecipeResultNote(null);
    setActiveRun({
      id: `run-${Math.random().toString(36).substr(2, 9)}`,
      recipeId: selectedRecipeId,
      status: "running",
      createdAt: new Date().toISOString()
    });

    try {
      setRunProgress(30);
      const recipeRun = await triggerRecipeRun(
        selectedRecipeId,
        createdContextPackId,
        notebookId
      );

      if (isMountedRef.current) {
        setActiveRun(recipeRun);
      }

      const runId = recipeRun.id;
      let isDone = false;
      let attempts = 0;
      const maxAttempts = 60; // 60s timeout

      while (!isDone && attempts < maxAttempts && isMountedRef.current) {
        attempts++;
        await new Promise(resolve => setTimeout(resolve, 1000));
        
        if (!isMountedRef.current) break;
        
        try {
          const runStatus = await getRecipeRun(runId);
          if (!isMountedRef.current) break;
          
          if (runStatus.status === "completed") {
            isDone = true;
            setRunProgress(90);
            
            const noteId = runStatus.result;
            if (noteId) {
              const noteData = await getNote(noteId);
              if (isMountedRef.current) {
                const newNote: Note = {
                  id: noteData.id,
                  title: noteData.title || "Note Insight",
                  content: noteData.content || "",
                  createdAt: new Date().toISOString()
                };
                
                // Add to list and select it
                setNotes(prev => [newNote, ...prev]);
                setSelectedNote(newNote);
                setNoteFormTitle(newNote.title);
                setNoteFormContent(newNote.content);
                setIsEditingNote(true);
                setActiveTab("notes");

                setRecipeResultNote(newNote);
                setActiveRun(prev => prev ? { ...prev, status: "completed", result: noteId } : null);
                setRunProgress(100);
                
                // Reload notebook metadata for counts
                const updatedData = await getNotebookData(notebookId);
                setNotebook(updatedData.notebook);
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
          if (attempts >= maxAttempts) {
            throw pollErr;
          }
        }
      }

      if (!isMountedRef.current) return;

      if (!isDone) {
        throw new Error("Thời gian chờ recipe run kết thúc vượt quá giới hạn");
      }

    } catch (err) {
      console.error("Lỗi khi chạy Recipe AI:", err);
      if (isMountedRef.current) {
        alert(`Chạy Recipe AI thất bại: ${err instanceof Error ? err.message : String(err)}`);
        setActiveRun(null);
        setRunProgress(0);
      }
    }
  };

  const handleExport = async () => {
    setIsExporting(true);
    setExportResult(null);
    setExportError(null);
    try {
      const res = await triggerExport(notebookId, exportFormat);
      if (res.status === "completed") {
        setExportResult(res.exportPath || "Đã xuất bản thành công!");
      } else {
        setExportError(res.detail || "Xuất bản thất bại.");
      }
    } catch (err) {
      console.error("Lỗi khi xuất bản:", err);
      setExportError(err instanceof Error ? err.message : String(err));
    } finally {
      setIsExporting(false);
    }
  };

  return (
    <div className="grid grid-cols-1 lg:grid-cols-12 border border-line rounded-xl bg-panel shadow-sm overflow-hidden h-[calc(100vh-160px)]">
      
      {/* Column 1: Sources & Notes Navigation (3 cols) */}
      <div className="lg:col-span-3 border-r border-line flex flex-col h-full bg-gray-50/50">
        {/* Toggle tabs */}
        <div className="p-3 border-b border-line flex bg-gray-100/60">
          <button
            type="button"
            aria-pressed={activeTab === "sources"}
            onClick={() => setActiveTab("sources")}
            className={`flex-1 py-1.5 text-xs font-semibold rounded-md transition-all ${
              activeTab === "sources"
                ? "bg-white text-ink shadow-sm border border-line"
                : "text-muted hover:text-ink"
            }`}
          >
            Nguồn ({sources.length})
          </button>
          <button
            type="button"
            aria-pressed={activeTab === "notes"}
            onClick={() => setActiveTab("notes")}
            className={`flex-1 py-1.5 text-xs font-semibold rounded-md transition-all ${
              activeTab === "notes"
                ? "bg-white text-ink shadow-sm border border-line"
                : "text-muted hover:text-ink"
            }`}
          >
            Ghi chú ({notes.length})
          </button>
        </div>

        {/* Content list */}
        <div className="flex-1 overflow-y-auto divide-y divide-line/60">
          {activeTab === "sources" ? (
            sources.map(src => {
              const isSelected = selectedSourceIds.includes(src.id);
              return (
                <div
                  key={src.id}
                  onClick={() => handleSelectSource(src)}
                  className={`w-full p-3 text-left flex items-start gap-2.5 hover:bg-gray-100/60 transition-colors cursor-pointer ${
                    selectedSource?.id === src.id && !isEditingNote ? "bg-accent-soft/30 border-l-3 border-accent" : ""
                  }`}
                >
                  <input
                    type="checkbox"
                    checked={isSelected}
                    onClick={(e) => e.stopPropagation()}
                    onChange={(e) => {
                      if (e.target.checked) {
                        setSelectedSourceIds(prev => [...prev, src.id]);
                        setRightPanelTab("studio");
                      } else {
                        setSelectedSourceIds(prev => prev.filter(id => id !== src.id));
                      }
                    }}
                    className="mt-1 shrink-0 rounded border-gray-300 text-accent focus:ring-accent"
                  />
                  <FileText className="h-4.5 w-4.5 text-accent shrink-0 mt-0.5" />
                  <div className="min-w-0 flex-1">
                    <div className="text-xs font-semibold text-ink truncate">{src.title}</div>
                    <div className="text-[10px] text-muted mt-0.5 truncate">{src.url || "Tài liệu tải lên"}</div>
                  </div>
                </div>
              );
            })
          ) : (
            <div className="flex flex-col h-full">
              <div className="p-2 border-b border-line bg-white">
                <button
                  onClick={handleCreateNote}
                  className="w-full flex items-center justify-center gap-1.5 py-2 px-3 bg-accent hover:bg-accent/90 text-white rounded-md text-xs font-medium transition-all"
                >
                  <Plus className="h-3.5 w-3.5" /> Ghi chú mới
                </button>
              </div>
              <div className="flex-1 overflow-y-auto divide-y divide-line/60">
                {notes.map(note => {
                  const isSelected = selectedNoteIds.includes(note.id);
                  return (
                    <div
                      key={note.id}
                      className={`w-full p-3 hover:bg-gray-100/60 transition-colors flex items-start justify-between gap-2 cursor-pointer ${
                        selectedNote?.id === note.id && isEditingNote ? "bg-accent-soft/30 border-l-3 border-accent" : ""
                      }`}
                      onClick={() => handleSelectNote(note)}
                    >
                      <div className="flex items-start gap-2.5 min-w-0 flex-1">
                        <input
                          type="checkbox"
                          checked={isSelected}
                          onClick={(e) => e.stopPropagation()}
                          onChange={(e) => {
                            if (e.target.checked) {
                              setSelectedNoteIds(prev => [...prev, note.id]);
                              setRightPanelTab("studio");
                            } else {
                              setSelectedNoteIds(prev => prev.filter(id => id !== note.id));
                            }
                          }}
                          className="mt-1 shrink-0 rounded border-gray-300 text-accent focus:ring-accent"
                        />
                        <div className="min-w-0 flex-1">
                          <div className="text-xs font-semibold text-ink truncate">{note.title}</div>
                          <div className="text-[10px] text-muted mt-0.5 line-clamp-2">{note.content || "(Ghi chú trống)"}</div>
                        </div>
                      </div>
                      <button
                        onClick={(e) => {
                          e.stopPropagation();
                          handleDeleteNote(note.id);
                        }}
                        className="text-muted hover:text-danger p-1 shrink-0"
                        title="Xóa ghi chú"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  );
                })}
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Column 2: Document / Note Editor Panel (5 cols) */}
      <div className="lg:col-span-5 border-r border-line flex flex-col h-full bg-white">
        {isEditingNote && selectedNote ? (
          // Note Editor Mode
          <div className="flex flex-col h-full">
            <div className="p-4 border-b border-line bg-gray-50 flex items-center justify-between">
              <div className="flex items-center gap-2">
                <Edit3 className="h-4.5 w-4.5 text-accent" />
                <span className="font-semibold text-sm">Soạn thảo ghi chú</span>
              </div>
              <button
                onClick={handleSaveNote}
                className="px-3 py-1 bg-accent text-white font-medium rounded text-xs hover:bg-accent/90 transition-colors"
              >
                Lưu lại
              </button>
            </div>
            <div className="flex-1 p-5 flex flex-col gap-4">
              <input
                type="text"
                value={noteFormTitle}
                onChange={(e) => setNoteFormTitle(e.target.value)}
                placeholder="Tiêu đề ghi chú..."
                className="w-full text-base font-bold border-none outline-none focus:ring-0 placeholder-gray-400"
              />
              <textarea
                value={noteFormContent}
                onChange={(e) => setNoteFormContent(e.target.value)}
                placeholder="Nội dung ghi chú..."
                className="w-full flex-1 text-sm border-none outline-none resize-none focus:ring-0 placeholder-gray-400"
              />
            </div>
          </div>
        ) : selectedSource ? (
          // Source Viewer Mode
          <div className="flex flex-col h-full">
            <div className="p-4 border-b border-line bg-gray-50 flex items-center justify-between">
              <div className="flex items-center gap-2">
                <BookOpen className="h-4.5 w-4.5 text-accent" />
                <span className="font-semibold text-sm truncate max-w-[200px]">{selectedSource.title}</span>
              </div>
              {selectedSource.url && (
                <a
                  href={selectedSource.url}
                  target="_blank"
                  rel="noreferrer"
                  className="p-1 text-muted hover:text-ink hover:bg-gray-100 rounded"
                >
                  <ExternalLink className="h-4 w-4" />
                </a>
              )}
            </div>
            <div className="flex-1 p-6 overflow-y-auto prose prose-sm max-w-none">
              <p className="text-sm leading-relaxed text-ink whitespace-pre-wrap">
                {selectedSource.content || "Đang tải nội dung..."}
              </p>
            </div>
          </div>
        ) : (
          <div className="flex h-full items-center justify-center text-muted text-sm p-4 text-center">
            Hãy chọn một tài liệu nguồn hoặc ghi chú để xem nội dung.
          </div>
        )}
      </div>

      {/* Column 3: Chat Box & Studio & Export (4 cols) */}
      <div className="lg:col-span-4 flex flex-col h-full bg-gray-50/30">
        {/* Toggle Panel Tabs */}
        <div className="flex border-b border-line bg-gray-50/50">
          <button
            onClick={() => setRightPanelTab("copilot")}
            className={`flex-1 py-2.5 text-xs font-semibold border-b-2 transition-all flex items-center justify-center gap-1.5 ${
              rightPanelTab === "copilot"
                ? "border-accent text-accent bg-white font-bold"
                : "border-transparent text-muted hover:text-ink"
            }`}
          >
            <MessageSquare className="h-3.5 w-3.5" /> AI Copilot
          </button>
          <button
            onClick={() => setRightPanelTab("studio")}
            className={`flex-1 py-2.5 text-xs font-semibold border-b-2 transition-all flex items-center justify-center gap-1.5 ${
              rightPanelTab === "studio"
                ? "border-accent text-accent bg-white font-bold"
                : "border-transparent text-muted hover:text-ink"
            }`}
          >
            <Sparkles className="h-3.5 w-3.5" /> Studio & Export
          </button>
        </div>

        {rightPanelTab === "copilot" ? (
          <>
            {/* Header */}
            <div className="p-3 border-b border-line bg-gray-50 flex items-center justify-between">
              <span className="text-[10px] flex items-center gap-1 text-accent font-semibold px-2 py-0.5 bg-accent-soft rounded-full">
                <ShieldCheck className="h-3.5 w-3.5" /> Local model
              </span>
            </div>

            {/* Message list */}
            <div className="flex-1 p-4 overflow-y-auto space-y-4">
              {messages.map((msg, i) => (
                <div
                  key={i}
                  className={`flex flex-col gap-1 max-w-[85%] ${
                    msg.sender === "user" ? "ml-auto items-end" : "mr-auto items-start"
                  }`}
                >
                  <div
                    className={`p-3 rounded-lg text-xs leading-relaxed ${
                      msg.sender === "user"
                        ? "bg-accent text-white rounded-br-none shadow-sm"
                        : "bg-white text-ink border border-line rounded-bl-none shadow-sm"
                    }`}
                  >
                    {msg.text}
                  </div>

                  {/* Citations block */}
                  {msg.citations && msg.citations.length > 0 && (
                    <div className="flex flex-wrap gap-1 mt-1">
                      {msg.citations.map(cit => (
                        <div
                          key={cit}
                          onClick={() => handleCitationClick(cit)}
                          className="inline-flex items-center gap-1 text-[9px] font-semibold text-accent bg-accent-soft border border-accent/20 px-1.5 py-0.5 rounded cursor-pointer hover:bg-accent/15"
                        >
                          <Bookmark className="h-2.5 w-2.5" />
                          <span>{getCitationTitle(cit)}</span>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              ))}

              {isTyping && (
                <div className="flex items-center gap-1 bg-white border border-line rounded-lg p-3 w-20 shadow-sm">
                  <span className="h-1.5 w-1.5 bg-accent rounded-full animate-bounce" />
                  <span className="h-1.5 w-1.5 bg-accent rounded-full animate-bounce [animation-delay:0.2s]" />
                  <span className="h-1.5 w-1.5 bg-accent rounded-full animate-bounce [animation-delay:0.4s]" />
                </div>
              )}
            </div>

            {/* Question Input form */}
            <form onSubmit={handleSendMessage} className="p-3 border-t border-line bg-white flex gap-2">
              <input
                type="text"
                placeholder="Hỏi về các tài liệu nguồn..."
                value={inputMessage}
                onChange={(e) => setInputMessage(e.target.value)}
                disabled={isTyping}
                className="flex-1 px-3 py-2 border border-line rounded-md text-xs focus:outline-none focus:ring-1 focus:ring-accent disabled:bg-gray-100 disabled:cursor-not-allowed"
              />
              <button
                type="submit"
                disabled={isTyping}
                className="p-2 bg-accent hover:bg-accent/90 text-white rounded-md transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
              >
                <Send className="h-3.5 w-3.5" />
              </button>
            </form>
          </>
        ) : (
          /* Studio & Export View */
          <div className="flex-1 overflow-y-auto p-4 space-y-5">
            {/* Selected Evidence Items Summary */}
            <div className="bg-white border border-line rounded-lg p-3 shadow-sm space-y-2">
              <h3 className="text-xs font-bold text-ink">Chứng cứ đã chọn ({selectedSourceIds.length + selectedNoteIds.length})</h3>
              {selectedSourceIds.length === 0 && selectedNoteIds.length === 0 ? (
                <p className="text-[11px] text-muted">Vui lòng tick chọn các tài liệu nguồn hoặc ghi chú ở cột trái để bắt đầu đóng gói Context Pack.</p>
              ) : (
                <div className="space-y-1.5 max-h-[120px] overflow-y-auto pr-1">
                  {selectedSourceIds.map(id => {
                    const title = sources.find(s => s.id === id)?.title || id;
                    return (
                      <div key={id} className="flex items-center justify-between text-[10px] bg-gray-50 p-1.5 rounded border border-line/50">
                        <span className="truncate font-medium text-ink flex items-center gap-1">
                          <FileText className="h-3 w-3 text-accent shrink-0" />
                          {title}
                        </span>
                        <button
                          onClick={() => setSelectedSourceIds(prev => prev.filter(x => x !== id))}
                          className="text-muted hover:text-danger font-bold text-xs px-1"
                        >
                          ×
                        </button>
                      </div>
                    );
                  })}
                  {selectedNoteIds.map(id => {
                    const title = notes.find(n => n.id === id)?.title || id;
                    return (
                      <div key={id} className="flex items-center justify-between text-[10px] bg-gray-50 p-1.5 rounded border border-line/50">
                        <span className="truncate font-medium text-ink flex items-center gap-1">
                          <Edit3 className="h-3 w-3 text-accent shrink-0" />
                          {title}
                        </span>
                        <button
                          onClick={() => setSelectedNoteIds(prev => prev.filter(x => x !== id))}
                          className="text-muted hover:text-danger font-bold text-xs px-1"
                        >
                          ×
                        </button>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>

            {/* Context Pack Section */}
            <div className="bg-white border border-line rounded-lg p-3 shadow-sm space-y-3">
              <h3 className="text-xs font-bold text-accent flex items-center gap-1">
                <BookOpen className="h-3.5 w-3.5" />
                1. Đóng gói Context Pack
              </h3>
              <div className="space-y-2">
                <input
                  type="text"
                  placeholder="Tên Context Pack (Mặc định tự sinh)..."
                  value={contextPackName}
                  onChange={(e) => setContextPackName(e.target.value)}
                  disabled={selectedSourceIds.length === 0 && selectedNoteIds.length === 0}
                  className="w-full px-2.5 py-1.5 border border-line rounded text-xs focus:outline-none focus:ring-1 focus:ring-accent disabled:opacity-50"
                />
                <button
                  onClick={handleCreateContextPack}
                  disabled={isCreatingPack || (selectedSourceIds.length === 0 && selectedNoteIds.length === 0)}
                  className="w-full py-1.5 px-3 bg-accent hover:bg-accent/90 text-white rounded text-xs font-semibold transition-all disabled:opacity-50 flex items-center justify-center gap-1.5"
                >
                  {isCreatingPack ? (
                    <>
                      <Loader2 className="h-3.5 w-3.5 animate-spin" />
                      <span>Đang đóng gói...</span>
                    </>
                  ) : (
                    <span>Đóng gói Context Pack thật</span>
                  )}
                </button>
                {createdContextPackId && (
                  <div className="text-[10px] text-green-600 bg-green-50 border border-green-200/50 p-2 rounded">
                    ✓ Đã đóng gói xong: <strong className="font-semibold">{createdContextPackId}</strong>
                  </div>
                )}
              </div>
            </div>

            {/* Recipe Section */}
            <div className="bg-white border border-line rounded-lg p-3 shadow-sm space-y-3">
              <h3 className="text-xs font-bold text-accent flex items-center gap-1">
                <Sparkles className="h-3.5 w-3.5" />
                2. Thực thi Recipe AI thật
              </h3>
              <div className="space-y-2">
                <select
                  value={selectedRecipeId}
                  onChange={(e) => setSelectedRecipeId(e.target.value)}
                  disabled={!createdContextPackId}
                  className="w-full px-2.5 py-1.5 border border-line rounded text-xs focus:outline-none focus:ring-1 focus:ring-accent bg-white disabled:opacity-50"
                >
                  {recipes.map(recipe => (
                    <option key={recipe.id} value={recipe.id}>{recipe.name}</option>
                  ))}
                </select>
                
                <button
                  onClick={handleRunRecipe}
                  disabled={!createdContextPackId || activeRun?.status === "running"}
                  className="w-full py-1.5 px-3 bg-accent hover:bg-accent/90 text-white rounded text-xs font-semibold transition-all disabled:opacity-50 flex items-center justify-center gap-1.5"
                >
                  {activeRun?.status === "running" ? (
                    <>
                      <Loader2 className="h-3.5 w-3.5 animate-spin" />
                      <span>Đang chạy AI ({runProgress}%)...</span>
                    </>
                  ) : (
                    <span>Chạy Recipe AI thật</span>
                  )}
                </button>

                {activeRun && activeRun.status === "completed" && recipeResultNote && (
                  <div className="space-y-1">
                    <div className="text-[10px] text-green-600 bg-green-50 border border-green-200/50 p-2 rounded">
                      ✓ Chạy Recipe thành công! Note Insight mới đã được chèn vào Notebook.
                    </div>
                    {/* TRACE DISPLAY CƠ BẢN */}
                    <div className="text-[9px] text-muted bg-gray-50 border border-line p-2 rounded space-y-1 font-mono">
                      <div className="font-bold text-ink uppercase tracking-wider text-[8px] mb-1">Trace Metadata:</div>
                      <div>• Run ID: {activeRun.id}</div>
                      <div>• Recipe ID: {selectedRecipeId}</div>
                      <div>• Provider Mode: local</div>
                      <div>• Context Pack ID: {createdContextPackId}</div>
                      <div>• Input Items Count: {selectedSourceIds.length + selectedNoteIds.length}</div>
                    </div>
                  </div>
                )}
              </div>
            </div>

            {/* Export Section */}
            <div className="bg-white border border-line rounded-lg p-3 shadow-sm space-y-3">
              <h3 className="text-xs font-bold text-accent flex items-center gap-1">
                <ShieldCheck className="h-3.5 w-3.5" />
                3. Xuất bản an toàn (Export)
              </h3>
              <div className="space-y-2">
                <div className="flex gap-2">
                  <select
                    value={exportFormat}
                    onChange={(e) => setExportFormat(e.target.value as any)}
                    className="flex-1 px-2.5 py-1.5 border border-line rounded text-xs focus:outline-none focus:ring-1 focus:ring-accent bg-white"
                  >
                    <option value="markdown">Markdown</option>
                    <option value="json">JSON</option>
                    <option value="obsidian">Obsidian (.zip)</option>
                  </select>
                  <button
                    onClick={handleExport}
                    disabled={isExporting}
                    className="px-4 py-1.5 bg-accent hover:bg-accent/90 text-white rounded text-xs font-semibold transition-all disabled:opacity-50 flex items-center gap-1.5"
                  >
                    {isExporting ? (
                      <Loader2 className="h-3.5 w-3.5 animate-spin" />
                    ) : (
                      <span>Export</span>
                    )}
                  </button>
                </div>

                {exportResult && (
                  <div className="text-[10px] text-green-600 bg-green-50 border border-green-200/50 p-2 rounded whitespace-normal break-all">
                    ✓ Xuất bản thành công!<br />
                    <span className="font-mono text-muted">File: {exportResult}</span>
                  </div>
                )}
                {exportError && (
                  <div className="text-[10px] text-danger bg-red-50 border border-red-200/50 p-2 rounded whitespace-normal break-all">
                    ⚠ Lỗi xuất bản: {exportError}
                  </div>
                )}
              </div>
            </div>
          </div>
        )}
      </div>
      
    </div>
  );
}

