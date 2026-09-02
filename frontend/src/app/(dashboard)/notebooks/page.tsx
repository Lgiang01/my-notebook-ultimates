"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { listNotebooks, createNotebook, Notebook } from "@/lib/api/context-packs";
import { 
  BookOpen, 
  FolderClosed, 
  Plus, 
  FileText, 
  Calendar,
  ChevronRight,
  Loader2,
  X
} from "lucide-react";

export default function NotebooksPage() {
  const [notebooks, setNotebooks] = useState<Notebook[]>([]);
  const [loading, setLoading] = useState(true);

  // Modal & form state
  const [showModal, setShowModal] = useState(false);
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    async function loadNotebooks() {
      try {
        const data = await listNotebooks();
        setNotebooks(data);
      } catch (err) {
        console.error("Failed to fetch notebooks", err);
      } finally {
        setLoading(false);
      }
    }
    loadNotebooks();
  }, []);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim()) {
      setError("Vui lòng nhập tên sổ tay.");
      return;
    }
    setCreating(true);
    setError("");
    try {
      const newNb = await createNotebook(name.trim(), description.trim());
      setNotebooks((prev) => [newNb, ...prev]);
      setShowModal(false);
      setName("");
      setDescription("");
    } catch (err: any) {
      console.error("Error creating notebook", err);
      setError("Không thể tạo sổ tay. Vui lòng thử lại.");
    } finally {
      setCreating(false);
    }
  };

  if (loading) {
    return (
      <div className="flex h-[400px] items-center justify-center">
        <Loader2 className="h-8 w-8 animate-spin text-accent" />
        <span className="ml-2 text-sm text-muted">Đang tải danh sách sổ tay...</span>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Page Header */}
      <div className="flex items-center justify-between bg-panel border border-line rounded-lg p-5 shadow-sm">
        <div className="flex flex-col gap-1.5">
          <h2 className="text-base font-bold text-ink">Danh sách Sổ tay (Notebooks)</h2>
          <p className="text-xs text-muted">Không gian tri thức cô lập. Mỗi sổ tay chứa các tài liệu nguồn, ghi chú cá nhân và AI Copilot hỗ trợ riêng biệt.</p>
        </div>
        <button
          onClick={() => setShowModal(true)}
          className="flex items-center gap-1.5 px-4 py-2 bg-accent hover:bg-accent/90 text-white rounded-md text-xs font-medium transition-all shadow-sm"
        >
          <Plus className="h-4 w-4" />
          Tạo Sổ tay mới
        </button>
      </div>

      {/* Grid of Notebooks */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {notebooks.map(nb => (
          <Link
            key={nb.id}
            href={`/notebooks/${nb.id}`}
            className="group block border border-line hover:border-accent bg-panel rounded-xl p-5 shadow-sm hover:shadow transition-all text-left"
          >
            <div className="flex items-start justify-between gap-3">
              <div className="p-2.5 bg-accent-soft text-accent rounded-lg">
                <BookOpen className="h-5 w-5" />
              </div>
              <ChevronRight className="h-4 w-4 text-muted/50 group-hover:text-accent transition-colors" />
            </div>

            <h3 className="font-bold text-sm text-ink mt-4 group-hover:text-accent transition-colors">
              {nb.name}
            </h3>

            {nb.description && (
              <p className="text-xs text-muted mt-2 line-clamp-2 leading-relaxed">
                {nb.description}
              </p>
            )}

            <div className="flex items-center gap-4 mt-5 pt-4 border-t border-line/60 text-[10px] font-semibold text-muted">
              <span className="flex items-center gap-1">
                <FileText className="h-3.5 w-3.5" />
                {nb.sourcesCount} tài liệu nguồn
              </span>
              <span className="flex items-center gap-1">
                <FolderClosed className="h-3.5 w-3.5" />
                {nb.notesCount} ghi chú
              </span>
              <span className="flex items-center gap-1 ml-auto">
                <Calendar className="h-3.5 w-3.5" />
                {nb.createdAt ? new Date(nb.createdAt).toLocaleDateString("vi-VN") : "Hôm nay"}
              </span>
            </div>
          </Link>
        ))}
      </div>

      {/* Create Notebook Modal */}
      {showModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-sm p-4">
          <div className="w-full max-w-md bg-panel border border-line rounded-xl shadow-lg p-6 space-y-4">
            <div className="flex items-center justify-between border-b border-line pb-3">
              <h3 className="text-sm font-bold text-ink flex items-center gap-2">
                <BookOpen className="h-4 w-4 text-accent" />
                Tạo Sổ tay mới
              </h3>
              <button 
                onClick={() => setShowModal(false)}
                className="text-muted hover:text-ink transition-colors"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <form onSubmit={handleCreate} className="space-y-4 text-xs">
              {error && (
                <div className="p-2.5 bg-danger-soft/20 border border-danger/20 rounded-md text-danger text-xs">
                  {error}
                </div>
              )}

              <div className="space-y-1.5">
                <label className="font-semibold text-ink">Tên sổ tay *</label>
                <input
                  type="text"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="Ví dụ: Nghiên cứu AI, Ghi chú dự án A..."
                  className="w-full px-3 py-2 border border-line rounded-md bg-white focus:outline-none focus:ring-1 focus:ring-accent"
                  autoFocus
                />
              </div>

              <div className="space-y-1.5">
                <label className="font-semibold text-ink">Mô tả (tùy chọn)</label>
                <textarea
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  placeholder="Mô tả mục đích hoặc nội dung của sổ tay này..."
                  rows={3}
                  className="w-full px-3 py-2 border border-line rounded-md bg-white focus:outline-none focus:ring-1 focus:ring-accent resize-none"
                />
              </div>

              <div className="flex justify-end gap-2 pt-2 border-t border-line">
                <button
                  type="button"
                  onClick={() => setShowModal(false)}
                  className="px-4 py-2 border border-line rounded-md text-muted hover:bg-gray-50 transition-colors font-medium"
                >
                  Hủy
                </button>
                <button
                  type="submit"
                  disabled={creating}
                  className="flex items-center gap-1.5 px-4 py-2 bg-accent hover:bg-accent/90 text-white rounded-md font-medium shadow-sm transition-all disabled:opacity-50"
                >
                  {creating && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
                  <span>{creating ? "Đang tạo..." : "Tạo Sổ tay"}</span>
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
