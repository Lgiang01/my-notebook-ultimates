"use client";

import { use, useEffect, useState } from "react";
import { Workspace3Cols } from "@/components/Workspace3Cols";
import { getNotebookData, Notebook } from "@/lib/api/context-packs";
import Link from "next/link";
import { ArrowLeft } from "lucide-react";

type NotebookDetailPageProps = {
  params: Promise<{ id: string }>;
};

export default function NotebookDetailPage({ params }: NotebookDetailPageProps) {
  const { id } = use(params);
  const [notebook, setNotebook] = useState<Notebook | null>(null);

  useEffect(() => {
    async function loadNotebook() {
      try {
        const data = await getNotebookData(id);
        setNotebook(data.notebook);
      } catch (err) {
        console.error("Failed to load notebook", err);
      }
    }
    loadNotebook();
  }, [id]);

  return (
    <div className="space-y-4">
      {/* Header breadcrumb */}
      <div className="flex items-center gap-3">
        <Link 
          href="/notebooks" 
          className="p-1.5 hover:bg-gray-200/50 rounded-lg text-muted hover:text-ink transition-all"
        >
          <ArrowLeft className="h-4 w-4" />
        </Link>
        <div className="flex items-center gap-2 text-xs text-muted font-semibold">
          <Link href="/notebooks" className="hover:underline">Sổ tay</Link>
          <span>/</span>
          <span className="text-ink">{notebook?.name || "Chi tiết sổ tay"}</span>
        </div>
      </div>

      <Workspace3Cols notebookId={id} />
    </div>
  );
}
