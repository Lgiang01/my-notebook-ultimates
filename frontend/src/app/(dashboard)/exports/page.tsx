"use client";

import { ExportScanner } from "@/components/ExportScanner";

export default function ExportsPage() {
  return (
    <div className="space-y-6">
      {/* Page header */}
      <div className="bg-panel border border-line rounded-lg p-5 flex flex-col gap-1.5 shadow-sm">
        <h2 className="text-base font-bold text-ink">Xuất bản & Quét lọc bảo mật (Exports)</h2>
        <p className="text-xs text-muted">Xuất các ghi chú của bạn sang định dạng Markdown/JSON/Obsidian. Hệ thống sẽ quét qua toàn bộ dữ liệu để làm sạch các thông tin nhạy cảm trước khi lưu file.</p>
      </div>

      <ExportScanner />
    </div>
  );
}
