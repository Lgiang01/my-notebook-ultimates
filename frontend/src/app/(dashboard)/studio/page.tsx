"use client";

import Link from "next/link";
import { Radio } from "lucide-react";
import { StudioWorkspace } from "@/components/StudioWorkspace";

export default function StudioPage() {
  return (
    <div className="space-y-6">
      {/* Overview header */}
      <div className="bg-panel border border-line rounded-lg p-5 flex flex-col gap-1.5 shadow-sm">
        <h2 className="text-base font-bold text-ink">Xưởng soạn thảo & Biến đổi Recipe (Studio)</h2>
        <p className="text-xs text-muted">Sử dụng các công thức AI (Recipes) có sẵn để tóm tắt tài liệu thô, trích xuất Q&A hoặc tự động tạo các bản nháp ghi chú có cấu trúc.</p>
      </div>

      {/* Podcast Link Banner */}
      <div className="p-4 bg-indigo-50/40 border border-indigo-200 rounded-xl flex flex-col md:flex-row md:items-center justify-between gap-4 shadow-sm">
        <div className="flex items-center gap-3">
          <div className="p-2 bg-indigo-600 text-white rounded-lg">
            <Radio className="h-5 w-5" />
          </div>
          <div>
            <h3 className="font-bold text-xs text-indigo-950">Audio Learning Mode (Podcast Studio)</h3>
            <p className="text-[10px] text-indigo-900/75 leading-relaxed mt-0.5">Biến các tài liệu nghiên cứu của bạn thành một cuộc thảo luận âm thanh phân vai kịch tính với 2 chuyên gia AI.</p>
          </div>
        </div>
        <Link
          href="/studio/podcast"
          className="inline-flex items-center justify-center gap-1.5 px-4 py-2 bg-indigo-600 hover:bg-indigo-700 text-white font-bold rounded-lg text-xs transition-all shadow-sm shrink-0"
        >
          Trải nghiệm Podcast Studio
        </Link>
      </div>

      <StudioWorkspace />
    </div>
  );
}
