"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { listNotebooks, Notebook } from "@/lib/api/context-packs";
import { 
  BookOpen, 
  FolderClosed, 
  Plus, 
  FileText, 
  Calendar,
  ChevronRight,
  Loader2
} from "lucide-react";

export default function NotebooksPage() {
  const [notebooks, setNotebooks] = useState<Notebook[]>([]);
  const [loading, setLoading] = useState(true);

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
          onClick={() => alert("Chức năng tạo Notebook mới sẽ khả dụng khi có database write support.")}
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
                {nb.createdAt ? new Date(nb.createdAt).toLocaleDateString("vi-VN") : "10/06/2026"}
              </span>
            </div>
          </Link>
        ))}
      </div>
    </div>
  );
}
