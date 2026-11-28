"use client";

import React, { useState, useEffect } from "react";
import { FileText, Download, X, Copy, Check } from "lucide-react";
import { downloadExportFile, isTextExport } from "@/lib/api/exports";
import { getApiBaseUrl } from "@/lib/api/health";

interface ExportViewerModalProps {
  exportPath: string | null;
  onClose: () => void;
}

export function ExportViewerModal({ exportPath, onClose }: ExportViewerModalProps) {
  const [content, setContent] = useState<string>("");
  const [filename, setFilename] = useState<string>("");
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [copied, setCopied] = useState<boolean>(false);
  const [isPreviewable, setIsPreviewable] = useState<boolean>(true);

  useEffect(() => {
    if (!exportPath) return;
    setIsLoading(true);
    const fallbackFilename = exportPath.split(/[\\/]/).pop() || "exported_file";
    if (!isTextExport(exportPath)) {
      setFilename(fallbackFilename);
      setContent("Tệp nhị phân không thể xem trực tiếp. Hãy dùng nút Tải về để mở bằng ứng dụng phù hợp.");
      setIsPreviewable(false);
      setIsLoading(false);
      return;
    }

    setIsPreviewable(true);
    const baseUrl = getApiBaseUrl();
    fetch(`${baseUrl}/api/exports/file?path=${encodeURIComponent(exportPath)}`)
      .then((res) => {
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        return res.json();
      })
      .then((data) => {
        setContent(data.content || "Không có nội dung văn bản.");
        setFilename(data.filename || "exported_file");
      })
      .catch((err) => {
        setContent(`Nội dung đã được xuất thành công tới đường dẫn:\n${exportPath}\n\nLỗi đọc trực tiếp: ${err.message}`);
        setFilename(exportPath.split("/").pop() || "export_file");
      })
      .finally(() => setIsLoading(false));
  }, [exportPath]);

  if (!exportPath) return null;

  const handleCopy = () => {
    navigator.clipboard.writeText(content);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const handleDownload = async () => {
    if (!exportPath) return;
    try {
      const { blob, filename: downloadedFilename } = await downloadExportFile(exportPath);
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = downloadedFilename;
      a.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      setContent(`Không thể tải file: ${err instanceof Error ? err.message : String(err)}`);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/40 backdrop-blur-xs animate-in fade-in">
      <div className="w-full max-w-3xl bg-white rounded-xl shadow-2xl border border-line flex flex-col h-[80vh] overflow-hidden">
        {/* Modal Header */}
        <div className="p-4 border-b border-line bg-gray-50 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <FileText className="w-4.5 h-4.5 text-accent" />
            <h3 className="text-sm font-bold text-ink truncate max-w-md">{filename || "File Export"}</h3>
          </div>
          <div className="flex items-center gap-2">
            {isPreviewable && (
              <button
                onClick={handleCopy}
                className="px-2.5 py-1.5 text-xs font-semibold text-ink bg-white border border-line rounded-md hover:bg-gray-50 transition-colors flex items-center gap-1.5"
              >
                {copied ? <Check className="w-3.5 h-3.5 text-emerald-600" /> : <Copy className="w-3.5 h-3.5" />}
                <span>{copied ? "Đã chép" : "Sao chép"}</span>
              </button>
            )}
            <button
              onClick={handleDownload}
              className="px-2.5 py-1.5 text-xs font-semibold text-white bg-accent rounded-md hover:bg-accent/90 transition-colors flex items-center gap-1.5"
            >
              <Download className="w-3.5 h-3.5" />
              <span>Tải về</span>
            </button>
            <button onClick={onClose} className="p-1 text-muted hover:text-ink rounded">
              <X className="w-4 h-4" />
            </button>
          </div>
        </div>

        {/* Modal Content */}
        <div className="flex-1 p-6 overflow-y-auto font-mono text-xs leading-relaxed text-ink bg-gray-50/30 whitespace-pre-wrap">
          {isLoading ? (
            <div className="flex items-center justify-center h-full text-muted italic">Đang tải nội dung file...</div>
          ) : (
            content
          )}
        </div>
      </div>
    </div>
  );
}
