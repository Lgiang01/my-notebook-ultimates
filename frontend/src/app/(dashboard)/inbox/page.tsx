"use client";

import { InboxTriagePanel } from "@/components/InboxTriagePanel";

export default function InboxPage() {
  return (
    <div className="space-y-6">
      <div className="bg-panel border border-line rounded-lg p-5 flex flex-col gap-1.5 shadow-sm">
        <h2 className="text-base font-bold text-ink">Thu nhận & Phân loại tài liệu (Triage)</h2>
        <p className="text-xs text-muted">Duyệt qua các file tài liệu thô hoặc bài viết mới được tải lên hệ thống. Gán nhãn bảo mật, phân vào Notebook thích hợp trước khi lập chỉ mục AI.</p>
      </div>
      
      <InboxTriagePanel />
    </div>
  );
}
