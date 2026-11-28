"use client";

import { useEffect, useState } from "react";
import { downloadExportFile, triggerExport, ExportFormat, ExportResponse } from "@/lib/api/exports";
import { listNotebooks, Notebook } from "@/lib/api/context-packs";
import { 
  Download, 
  ShieldCheck, 
  FileJson, 
  FileText, 
  FolderIcon,
  CheckCircle,
  Loader2,
  Trash2,
  AlertCircle,
  Eye
} from "lucide-react";
import { ExportViewerModal } from "@/components/ExportViewerModal";

type ExportJob = {
  id: string;
  notebookName: string;
  format: ExportFormat;
  status: "queued" | "completed" | "failed";
  exportPath?: string;
  createdAt: string;
  cleaned: boolean;
};

export function ExportScanner() {
  const [notebooks, setNotebooks] = useState<Notebook[]>([]);
  const [selectedNotebookId, setSelectedNotebookId] = useState("");
  const [format, setFormat] = useState<ExportFormat>("markdown");
  const [cleanMetadata, setCleanMetadata] = useState(true);
  const [targetPath, setTargetPath] = useState("");
  
  // Status & Modal states
  const [exporting, setExporting] = useState(false);
  const [history, setHistory] = useState<ExportJob[]>([]);
  const [viewingExportPath, setViewingExportPath] = useState<string | null>(null);

  const handleDownloadLocal = async (exportPath: string) => {
    try {
      const { blob, filename } = await downloadExportFile(exportPath);
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = filename;
      a.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      console.error("Lỗi khi tải file xuống local máy:", err);
    }
  };

  useEffect(() => {
    async function loadNotebooks() {
      try {
        const nbs = await listNotebooks();
        setNotebooks(nbs);
        if (nbs.length > 0) {
          setSelectedNotebookId(nbs[0].id);
        }
      } catch (err) {
        console.error("Failed to load notebooks for export", err);
      }
    }
    loadNotebooks();
  }, []);

  const handleExport = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedNotebookId) return;

    setExporting(true);
    const selectedNb = notebooks.find(n => n.id === selectedNotebookId);
    const notebookName = selectedNb?.name || "Notebook không tên";

    const jobTempId = `job-${Date.now()}`;
    const newJob: ExportJob = {
      id: jobTempId,
      notebookName,
      format,
      status: "queued",
      createdAt: new Date().toISOString(),
      cleaned: cleanMetadata
    };

    setHistory(prev => [newJob, ...prev]);

    try {
      const response = await triggerExport(selectedNotebookId, format, {
        cleanMetadata,
        targetPath: targetPath || undefined
      });

      setHistory(prev => prev.map(job => 
        job.id === jobTempId 
          ? { ...job, status: response.status, exportPath: response.exportPath }
          : job
      ));
    } catch (err) {
      setHistory(prev => prev.map(job => 
        job.id === jobTempId 
          ? { ...job, status: "failed" }
          : job
      ));
    } finally {
      setExporting(false);
    }
  };

  const handleClearHistory = () => {
    setHistory([]);
  };

  const getFormatIcon = (fmt: ExportFormat) => {
    switch (fmt) {
      case "json":
        return <FileJson className="h-5 w-5 text-warn" />;
      case "docx":
        return <FileText className="h-5 w-5 text-blue-600" />;
      case "obsidian":
        return <FolderIcon className="h-5 w-5 text-indigo-500" />;
      default:
        return <FileText className="h-5 w-5 text-accent" />;
    }
  };

  return (
    <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 h-[calc(100vh-180px)]">
      
      {/* Configuration Form (5 cols) */}
      <form onSubmit={handleExport} className="lg:col-span-5 border border-line rounded-lg bg-panel p-5 shadow-sm flex flex-col gap-6">
        <div>
          <h2 className="text-base font-semibold text-ink">Cấu hình xuất dữ liệu (Export)</h2>
          <p className="text-xs text-muted mt-1">Xuất ghi chú của bạn ra các định dạng chuẩn dùng cho lưu trữ hoặc sử dụng với Obsidian/Logseq.</p>
        </div>

        {/* Notebook Selector */}
        <div className="space-y-2">
          <label htmlFor="notebook-select" className="text-xs font-semibold text-ink">1. Chọn Notebook</label>
          <select
            id="notebook-select"
            value={selectedNotebookId}
            onChange={(e) => setSelectedNotebookId(e.target.value)}
            className="w-full px-3 py-2 border border-line rounded-md text-xs bg-white focus:outline-none focus:ring-1 focus:ring-accent"
          >
            {notebooks.map(nb => (
              <option key={nb.id} value={nb.id}>{nb.name} ({nb.notesCount} ghi chú)</option>
            ))}
          </select>
        </div>

        {/* Export Format Selector */}
        <div className="space-y-2">
          <span className="text-xs font-semibold text-ink block">2. Định dạng xuất bản</span>
          <div className="grid grid-cols-4 gap-2">
            {(["markdown", "docx", "json", "obsidian"] as ExportFormat[]).map(fmt => (
              <button
                key={fmt}
                type="button"
                aria-pressed={format === fmt}
                onClick={() => setFormat(fmt)}
                className={`py-2 px-2 border rounded-md text-xs font-semibold flex flex-col items-center gap-1.5 transition-all ${
                  format === fmt 
                    ? "border-accent bg-accent-soft/20 text-accent ring-1 ring-accent" 
                    : "border-line bg-white hover:bg-gray-50 text-muted"
                }`}
              >
                {getFormatIcon(fmt)}
                <span className="uppercase text-[10px]">{fmt}</span>
              </button>
            ))}
          </div>
        </div>

        {/* Security / Privacy Options */}
        <div className="space-y-3">
          <span className="text-xs font-semibold text-ink block">3. Bảo mật & Trích xuất</span>
          
          <div className="p-3 rounded-lg border border-line bg-gray-50 flex items-start gap-3">
            <input
              type="checkbox"
              id="cleanMetadata"
              checked={true}
              readOnly
              className="mt-0.5 rounded text-accent focus:ring-accent h-4 w-4 cursor-not-allowed opacity-70"
            />
            <div>
              <label htmlFor="cleanMetadata" className="text-xs font-semibold text-ink flex items-center gap-1">
                <ShieldCheck className="h-3.5 w-3.5 text-accent" />
                Lọc bỏ dữ liệu nhạy cảm (Scrub Metadata) [Bắt buộc]
              </label>
              <p className="text-[10px] text-muted mt-0.5 leading-relaxed">
                Tự động xóa sạch API keys, passwords, đường dẫn thư mục cá nhân, session IDs và các internal metadata nhạy cảm trước khi xuất file.
              </p>
            </div>
          </div>
        </div>

        {/* Save Path (Optional) */}
        <div className="space-y-2">
          <label htmlFor="target-path-input" className="text-xs font-semibold text-ink">4. Thư mục đích (Không bắt buộc)</label>
          <input
            id="target-path-input"
            type="text"
            placeholder="Mặc định: /exports/"
            value={targetPath}
            onChange={(e) => setTargetPath(e.target.value)}
            className="w-full px-3 py-2 border border-line rounded-md text-xs focus:outline-none focus:ring-1 focus:ring-accent placeholder-gray-400"
          />
        </div>

        <button
          type="submit"
          disabled={exporting || !selectedNotebookId}
          className="w-full flex items-center justify-center gap-2 py-2.5 bg-accent hover:bg-accent/90 text-white font-medium rounded-md text-xs transition-all shadow-sm disabled:opacity-50"
        >
          {exporting ? (
            <>
              <Loader2 className="h-4 w-4 animate-spin" />
              <span>Đang xuất dữ liệu...</span>
            </>
          ) : (
            <>
              <Download className="h-4 w-4" />
              <span>Bắt đầu xuất file (Export)</span>
            </>
          )}
        </button>
      </form>

      {/* History & Jobs List (7 cols) */}
      <div className="lg:col-span-7 border border-line rounded-lg bg-panel p-5 shadow-sm flex flex-col h-full overflow-hidden">
        <div className="flex items-center justify-between pb-4 border-b border-line">
          <div>
            <h2 className="text-base font-semibold text-ink font-sans">Lịch sử xuất bản</h2>
            <p className="text-xs text-muted">Danh sách các file đã được xuất và vị trí lưu trữ local.</p>
          </div>
          {history.length > 0 && (
            <button
              onClick={handleClearHistory}
              className="text-xs text-danger hover:underline flex items-center gap-1"
            >
              <Trash2 className="h-3.5 w-3.5" /> Xóa lịch sử
            </button>
          )}
        </div>

        <div className="flex-1 overflow-y-auto mt-4 space-y-3">
          {history.length === 0 ? (
            <div className="h-full flex flex-col items-center justify-center text-center text-muted text-xs p-6">
              <FolderIcon className="h-10 w-10 text-muted/30 mb-2" />
              <span>Chưa có dữ liệu xuất bản nào trong phiên này.</span>
            </div>
          ) : (
            history.map(job => (
              <div key={job.id} className="p-3.5 rounded-lg border border-line bg-gray-50 flex items-start justify-between gap-3 text-xs">
                <div className="flex items-start gap-2.5">
                  {getFormatIcon(job.format)}
                  <div>
                    <h3 className="font-semibold text-ink">{job.notebookName}</h3>
                    <div className="flex items-center gap-2 mt-1 text-[10px] text-muted">
                      <span>Định dạng: <strong className="uppercase">{job.format}</strong></span>
                      <span>•</span>
                      <span>{new Date(job.createdAt).toLocaleTimeString("vi-VN")}</span>
                    </div>

                    {job.exportPath && (
                      <div className="mt-2 flex flex-col gap-1.5">
                        <div className="bg-white px-2 py-1 rounded border border-line font-mono text-[9px] text-ink break-all select-all">
                          Path: {job.exportPath}
                        </div>
                        {job.status === "completed" && (
                          <div className="flex items-center gap-2 mt-1">
                            <button
                              type="button"
                              onClick={() => setViewingExportPath(job.exportPath!)}
                              className="px-2.5 py-1 text-[11px] font-semibold text-accent bg-accent-soft/40 hover:bg-accent-soft border border-accent/30 rounded flex items-center gap-1 transition-colors"
                            >
                              <Eye className="w-3.5 h-3.5" />
                              <span>Xem nội dung</span>
                            </button>
                            <button
                              type="button"
                              onClick={() => handleDownloadLocal(job.exportPath!)}
                              className="px-2.5 py-1 text-[11px] font-semibold text-white bg-accent hover:bg-accent/90 border border-accent rounded flex items-center gap-1 transition-colors shadow-xs"
                            >
                              <Download className="w-3.5 h-3.5" />
                              <span>Tải về máy (Local)</span>
                            </button>
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                </div>

                <div className="flex flex-col items-end gap-1">
                  {job.status === "completed" ? (
                    <span className="inline-flex items-center gap-1 text-[10px] font-semibold text-accent bg-accent-soft px-2 py-0.5 rounded-full border border-accent/20">
                      <CheckCircle className="h-3 w-3" /> Thành công
                    </span>
                  ) : job.status === "queued" ? (
                    <span className="inline-flex items-center gap-1 text-[10px] font-semibold text-warn bg-warn-soft px-2 py-0.5 rounded-full border border-warn/20 animate-pulse">
                      <Loader2 className="h-3 w-3 animate-spin" /> Đang chạy
                    </span>
                  ) : (
                    <span className="inline-flex items-center gap-1 text-[10px] font-semibold text-danger bg-danger-soft px-2 py-0.5 rounded-full border border-danger/20">
                      <AlertCircle className="h-3 w-3" /> Lỗi
                    </span>
                  )}

                  {job.cleaned && (
                    <span className="text-[8px] font-semibold text-accent mt-1 uppercase tracking-wide">
                      ✓ Đã lọc bảo mật
                    </span>
                  )}
                </div>
              </div>
            ))
          )}
        </div>
      </div>

      {/* Export Content Preview Modal */}
      <ExportViewerModal
        exportPath={viewingExportPath}
        onClose={() => setViewingExportPath(null)}
      />
    </div>
  );
}
