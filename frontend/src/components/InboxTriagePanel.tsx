"use client";

import { useEffect, useState } from "react";
import { InboxItem, listInboxItems, updateInboxItem } from "@/lib/api/inbox";
import { listNotebooks, Notebook } from "@/lib/api/context-packs";
import { 
  Inbox, 
  Archive, 
  Check, 
  FolderPlus, 
  Tag, 
  Clock, 
  ExternalLink,
  ChevronRight,
  Loader2
} from "lucide-react";

function isSafeUrl(url?: string): boolean {
  if (!url) return false;
  try {
    const sanitized = url.replace(/[\s\x00-\x1F]/g, "").toLowerCase();
    return sanitized.startsWith("/") || sanitized.startsWith("http://") || sanitized.startsWith("https://");
  } catch (e) {
    return false;
  }
}

export function InboxTriagePanel() {
  const [items, setItems] = useState<InboxItem[]>([]);
  const [notebooks, setNotebooks] = useState<Notebook[]>([]);
  const [selectedItem, setSelectedItem] = useState<InboxItem | null>(null);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);

  // Form states for selected item
  const [selectedNotebooks, setSelectedNotebooks] = useState<string[]>([]);
  const [tagInput, setTagInput] = useState("");
  const [tags, setTags] = useState<string[]>([]);

  useEffect(() => {
    async function loadData() {
      setLoading(true);
      try {
        const [inboxItems, nbs] = await Promise.all([
          listInboxItems(),
          listNotebooks()
        ]);
        setItems(inboxItems.filter(item => item.status === "unprocessed"));
        setNotebooks(nbs);
        if (inboxItems.length > 0) {
          const firstItem = inboxItems.find(item => item.status === "unprocessed") || null;
          selectItem(firstItem);
        }
      } catch (err) {
        console.error("Failed to load inbox items", err);
      } finally {
        setLoading(false);
      }
    }
    loadData();
  }, []);

  const selectItem = (item: InboxItem | null) => {
    setSelectedItem(item);
    if (item) {
      setSelectedNotebooks(item.notebookIds || []);
      setTags(item.tags || []);
      setTagInput("");
    }
  };

  const handleAddTag = (e: React.FormEvent) => {
    e.preventDefault();
    const cleanTag = tagInput.trim().toLowerCase();
    if (cleanTag && !tags.includes(cleanTag)) {
      setTags([...tags, cleanTag]);
      setTagInput("");
    }
  };

  const handleRemoveTag = (tagToRemove: string) => {
    setTags(tags.filter(t => t !== tagToRemove));
  };

  const handleToggleNotebook = (nbId: string) => {
    setSelectedNotebooks(prev =>
      prev.includes(nbId) ? prev.filter(id => id !== nbId) : [...prev, nbId]
    );
  };

  const handleTriage = async (action: "save" | "archive") => {
    if (!selectedItem) return;
    setSubmitting(true);
    try {
      const status = action === "save" ? "saved" : "archived";
      const updated = await updateInboxItem(selectedItem.id, {
        status,
        tags,
        notebookIds: selectedNotebooks
      });

      if (updated) {
        // Remove from list
        const remaining = items.filter(item => item.id !== selectedItem.id);
        setItems(remaining);
        // Select next item
        if (remaining.length > 0) {
          selectItem(remaining[0]);
        } else {
          selectItem(null);
        }
      }
    } catch (err) {
      console.error("Failed to triage item", err);
    } finally {
      setSubmitting(false);
    }
  };

  if (loading) {
    return (
      <div className="flex h-[400px] items-center justify-center">
        <Loader2 className="h-8 w-8 animate-spin text-accent" />
        <span className="ml-2 text-sm text-muted">Đang tải hộp thư...</span>
      </div>
    );
  }

  return (
    <div className="grid grid-cols-1 md:grid-cols-3 gap-6 h-[calc(100vh-180px)]">
      {/* List Panel */}
      <div className="border border-line rounded-lg bg-panel flex flex-col overflow-hidden col-span-1">
        <div className="p-4 border-b border-line bg-gray-50 flex items-center justify-between">
          <div className="flex items-center gap-2 font-semibold">
            <Inbox className="h-5 w-5 text-accent" />
            <span>Chờ xử lý ({items.length})</span>
          </div>
        </div>

        <div className="flex-1 overflow-y-auto divide-y divide-line">
          {items.length === 0 ? (
            <div className="p-8 text-center text-muted text-sm flex flex-col items-center gap-2">
              <Check className="h-8 w-8 text-accent bg-accent-soft p-1.5 rounded-full" />
              <span>Tuyệt vời! Tất cả tài liệu đã được phân loại.</span>
            </div>
          ) : (
            items.map(item => (
              <button
                key={item.id}
                onClick={() => selectItem(item)}
                className={`w-full p-4 text-left hover:bg-gray-50 flex items-start justify-between gap-3 transition-colors ${
                  selectedItem?.id === item.id ? "bg-accent-soft/40 border-l-4 border-accent" : ""
                }`}
              >
                <div className="flex-1 min-w-0">
                  <h3 className="font-medium text-sm truncate">{item.title}</h3>
                  <div className="flex items-center gap-1.5 mt-2 text-xs text-muted">
                    <Clock className="h-3.5 w-3.5" />
                    <span>{item.createdAt ? new Date(item.createdAt).toLocaleDateString("vi-VN") : "Hôm nay"}</span>
                  </div>
                  {item.tags && item.tags.length > 0 && (
                    <div className="flex flex-wrap gap-1 mt-2">
                      {item.tags.map(t => (
                        <span key={t} className="px-1.5 py-0.5 bg-gray-100 rounded text-[10px] text-muted-foreground border border-gray-200">
                          {t}
                        </span>
                      ))}
                    </div>
                  )}
                </div>
                <ChevronRight className="h-4 w-4 text-muted/60 shrink-0 mt-0.5" />
              </button>
            ))
          )}
        </div>
      </div>

      {/* Triage Detail & Form Panel */}
      {selectedItem ? (
        <div className="border border-line rounded-lg bg-panel flex flex-col overflow-hidden col-span-2">
          {/* Header */}
          <div className="p-5 border-b border-line bg-gray-50 flex flex-col gap-2">
            <div className="text-xs text-muted flex items-center gap-1">
              <span>SOURCE INGESTED</span>
              {selectedItem.url && isSafeUrl(selectedItem.url) && (
                <>
                  <span>•</span>
                  <a
                    href={selectedItem.url}
                    target="_blank"
                    rel="noreferrer"
                    className="hover:underline flex items-center gap-0.5 text-accent"
                  >
                    Xem link <ExternalLink className="h-3 w-3" />
                  </a>
                </>
              )}
            </div>
            <h2 className="text-lg font-semibold text-ink">{selectedItem.title}</h2>
          </div>

          {/* Form Content */}
          <div className="flex-1 p-6 overflow-y-auto space-y-6">
            {/* Notebook Assignment */}
            <div className="space-y-3">
              <span id="notebook-assignment-label" className="text-sm font-semibold flex items-center gap-1.5">
                <FolderPlus className="h-4 w-4 text-accent" />
                Gán vào Notebook (chọn một hoặc nhiều)
              </span>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                {notebooks.map(nb => {
                  const isChecked = selectedNotebooks.includes(nb.id);
                  const buttonLabelId = `notebook-name-${nb.id}`;
                  return (
                    <button
                      key={nb.id}
                      type="button"
                      aria-pressed={isChecked}
                      aria-labelledby={`notebook-assignment-label ${buttonLabelId}`}
                      onClick={() => handleToggleNotebook(nb.id)}
                      className={`p-3 rounded-lg border text-left flex flex-col gap-1 transition-all ${
                        isChecked
                          ? "border-accent bg-accent-soft/20 ring-1 ring-accent"
                          : "border-line bg-white hover:bg-gray-50"
                      }`}
                    >
                      <span id={buttonLabelId} className="font-medium text-sm flex items-center justify-between">
                        {nb.name}
                        {isChecked && <Check className="h-4 w-4 text-accent" />}
                      </span>
                      {nb.description && (
                        <span className="text-xs text-muted line-clamp-1">{nb.description}</span>
                      )}
                    </button>
                  );
                })}
              </div>
            </div>

            {/* Tags Config */}
            <div className="space-y-3">
              <label htmlFor="tag-input" className="text-sm font-semibold flex items-center gap-1.5 cursor-pointer">
                <Tag className="h-4 w-4 text-accent" />
                Gắn thẻ phân loại (Tags)
              </label>
              <form onSubmit={handleAddTag} className="flex gap-2">
                <input
                  id="tag-input"
                  type="text"
                  placeholder="Thêm thẻ mới..."
                  value={tagInput}
                  onChange={(e) => setTagInput(e.target.value)}
                  className="flex-1 px-3 py-2 border border-line rounded-md text-sm focus:outline-none focus:ring-1 focus:ring-accent"
                />
                <button
                  type="submit"
                  className="px-4 py-2 bg-accent text-white font-medium rounded-md text-sm hover:bg-accent/90 transition-colors"
                >
                  Thêm
                </button>
              </form>
              <div className="flex flex-wrap gap-1.5 mt-2">
                {tags.length === 0 ? (
                  <span className="text-xs text-muted">Chưa có thẻ nào được gắn</span>
                ) : (
                  tags.map(tag => (
                    <span
                      key={tag}
                      className="inline-flex items-center gap-1 px-2.5 py-1 bg-gray-100 rounded-md text-xs text-ink border border-line"
                    >
                      {tag}
                      <button
                        type="button"
                        onClick={() => handleRemoveTag(tag)}
                        className="text-muted hover:text-danger font-bold text-xs ml-1"
                      >
                        ×
                      </button>
                    </span>
                  ))
                )}
              </div>
            </div>
          </div>

          {/* Action Footer */}
          <div className="p-4 border-t border-line bg-gray-50 flex items-center justify-between">
            <button
              onClick={() => handleTriage("archive")}
              disabled={submitting}
              className="flex items-center gap-1.5 px-4 py-2 border border-line bg-white hover:bg-danger-soft/20 hover:text-danger hover:border-danger/30 text-muted rounded-md text-sm font-medium transition-colors disabled:opacity-55"
            >
              <Archive className="h-4 w-4" />
              <span>Lưu kho (Archive)</span>
            </button>

            <div className="flex gap-3">
              <button
                onClick={() => selectItem(null)}
                className="px-4 py-2 text-muted hover:text-ink text-sm font-medium"
              >
                Bỏ qua
              </button>
              <button
                onClick={() => handleTriage("save")}
                disabled={submitting || selectedNotebooks.length === 0}
                className="flex items-center gap-1.5 px-5 py-2 bg-accent hover:bg-accent/90 text-white rounded-md text-sm font-medium transition-all shadow-sm disabled:opacity-50 disabled:cursor-not-allowed"
              >
                {submitting ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : (
                  <Check className="h-4 w-4" />
                )}
                <span>Lưu vào Notebook</span>
              </button>
            </div>
          </div>
        </div>
      ) : (
        <div className="border border-line rounded-lg bg-panel flex flex-col items-center justify-center p-8 col-span-2 text-muted text-sm">
          <span>Hãy chọn một tài liệu ở cột bên trái để bắt đầu phân loại (Triage)</span>
        </div>
      )}
    </div>
  );
}
