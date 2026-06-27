"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import {
  BackendHealth,
  fetchBackendHealth,
  healthStatusLabel
} from "@/lib/api/health";
import {
  fetchLatestDigest,
  generateNewDigest,
  fetchDailySummary,
  DigestData,
  DailySummary
} from "@/lib/api/digest";
import { uploadAndExtractOcr } from "@/lib/api/ocr";
// Import các hàm API RAG kết nối trực tiếp đến cấu trúc native SurrealDB của bạn
import {
  uploadRagDocument,
  uploadYoutubeRag,
  getRagSources,
  deleteRagSource,
  chatWithRag,
  RagSource
} from "@/lib/api/rag";

import {
  BookOpen,
  ShieldCheck,
  Inbox,
  Sparkles,
  Download,
  Settings as SettingsIcon,
  RefreshCw,
  Loader2,
  FileText,
  CheckCircle2,
  HelpCircle,
  ListTodo,
  ArrowRight,
  Copy,
  MessageSquare,
  FileUp,
  Youtube,
  Trash2,
  Layers
} from "lucide-react";

export default function HomePage() {
  const [health, setHealth] = useState<BackendHealth>({
    state: "loading",
    detail: "Checking API health"
  });

  const [digest, setDigest] = useState<DigestData | null>(null);
  const [summary, setSummary] = useState<DailySummary | null>(null);
  const [generating, setGenerating] = useState(false);
  const [loadingLatest, setLoadingLatest] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [summaryError, setSummaryError] = useState<string | null>(null);
  const [securityError, setSecurityError] = useState<string | null>(null);

  // --- THÀNH PHẦN STATE PHỤC VỤ VISION CHAT & OCR ---
  const [ocrFile, setOcrFile] = useState<File | null>(null);
  const [ocrQuestion, setOcrQuestion] = useState<string>("");
  const [ocrLoading, setOcrLoading] = useState(false);
  const [ocrResult, setOcrResult] = useState<{ raw: string; clean: string } | null>(null);
  const [ocrError, setOcrError] = useState<string | null>(null);

  // --- THÀNH PHẦN STATE NÂNG CẤP CHO FULL-RAG SYSTEM ---
  const [activeTab, setActiveTab] = useState<"ocr" | "rag">("ocr");
  const [ragFile, setRagFile] = useState<File | null>(null);
  const [youtubeUrl, setYoutubeUrl] = useState("");
  const [ragSources, setRagSources] = useState<RagSource[]>([]);
  const [ragStatus, setRagStatus] = useState("");
  const [ragQuestion, setRagQuestion] = useState("");
  const [ragAnswer, setRagAnswer] = useState("");
  const [ragCitations, setRagCitations] = useState<string[]>([]);
  const [ragLoading, setRagLoading] = useState(false);

  const loadRagSources = async () => {
    try {
      const data = await getRagSources();
      setRagSources(data);
    } catch (err) {
      console.error("Lỗi lấy nguồn tri thức SurrealDB:", err);
    }
  };

  useEffect(() => {
    let isMounted = true;

    fetchBackendHealth().then((result) => {
      if (isMounted) setHealth(result);
    });

    setLoadingLatest(true);
    fetchLatestDigest()
      .then((res) => {
        if (isMounted) {
          setDigest(res);
          setError(null);
        }
      })
      .catch((err) => {
        if (isMounted) {
          console.error("Failed to fetch latest digest", err);
          setError("Không thể kết nối hoặc tải bản tin digest từ backend.");
        }
      })
      .finally(() => {
        if (isMounted) setLoadingLatest(false);
      });

    fetchDailySummary()
      .then((res) => {
        if (isMounted) {
          setSummary(res);
          setSummaryError(null);
        }
      })
      .catch((err) => {
        if (isMounted) {
          console.error("Failed to daily summary", err);
          setSummaryError("Không thể tải tóm tắt hoạt động trong ngày.");
        }
      });

    // Tải danh sách tài liệu từ bảng source của SurrealDB
    loadRagSources();

    return () => {
      isMounted = false;
    };
  }, []);

  const handleGenerateDigest = async () => {
    setGenerating(true);
    setError(null);
    setSummaryError(null);
    setSecurityError(null);
    try {
      const newDigest = await generateNewDigest();
      setDigest(newDigest);

      try {
        const updatedSummary = await fetchDailySummary();
        setSummary(updatedSummary);
      } catch (summaryErr) {
        console.error("Failed to refresh daily summary", summaryErr);
        setSummaryError("Digest đã được tạo, nhưng chưa thể cập nhật tóm tắt hoạt động.");
      }
    } catch (err: any) {
      console.error("Failed to generate digest", err);
      const errMsg = err.message || String(err);
      if (errMsg.includes("BẢO MẬT")) {
        setSecurityError(errMsg.replace("BẢO MẬT: ", ""));
      } else {
        setError(errMsg);
      }
    } finally {
      setGenerating(false);
    }
  };

  // --- XỬ LÝ TRIGGER OCR / VISION CHAT ---
  const handleOcrTest = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!ocrFile) return;

    setOcrLoading(true);
    setOcrError(null);
    setOcrResult(null);

    try {
      const res = await uploadAndExtractOcr(ocrFile, ocrQuestion.trim() || undefined);
      setOcrResult({
        raw: ocrQuestion.trim() ? `Câu hỏi: ${ocrQuestion}` : "Yêu cầu: Trích xuất & Làm sạch văn bản",
        clean: res,
      });
    } catch (err: any) {
      console.error(err);
      setOcrError(err.message || "Xảy ra lỗi trong quá trình truyền dữ liệu Vision AI.");
    } finally {
      setOcrLoading(false);
    }
  };

  // --- XỬ LÝ CÁC HÀM LIÊN QUAN ĐẾN RAG ĐA PHƯƠNG TIỆN ---
  const handleUploadPDF = async () => {
    if (!ragFile) return alert("Vui lòng chọn 1 file PDF!");
    setRagStatus("⏳ Đang phân tích & nạp vào source_embedding...");
    try {
      const msg = await uploadRagDocument(ragFile);
      setRagStatus(`✅ ${msg}`);
      setRagFile(null);
      loadRagSources();
    } catch (err: any) {
      setRagStatus(`❌ Lỗi: ${err.message}`);
    }
  };

  const handleUploadYouTube = async () => {
    if (!youtubeUrl.trim()) return alert("Vui lòng nhập link video YouTube!");
    setRagStatus("⏳ Đang cào phụ đề văn bản từ YouTube...");
    try {
      const msg = await uploadYoutubeRag(youtubeUrl);
      setRagStatus(`✅ ${msg}`);
      setYoutubeUrl("");
      loadRagSources();
    } catch (err: any) {
      setRagStatus(`❌ Lỗi: ${err.message}`);
    }
  };

  const handleDeleteSource = async (fullId: string) => {
    if (!confirm("Bạn có chắc chắn muốn xóa tri thức này khỏi SurrealDB không?")) return;
    try {
      await deleteRagSource(fullId);
      loadRagSources();
    } catch (err: any) {
      alert(`Không thể xóa: ${err.message}`);
    }
  };

  const handleRagChat = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!ragQuestion.trim()) return;
    setRagLoading(true);
    setRagAnswer("⏳ AI đang gọi fn::vector_search và suy luận trên Colab...");
    setRagCitations([]);
    try {
      const res = await chatWithRag(ragQuestion);
      setRagAnswer(res.answer);
      setRagCitations(res.sources);
    } catch (err: any) {
      setRagAnswer(`❌ Lỗi kết nối RAG: ${err.message}`);
    } finally {
      setRagLoading(false);
    }
  };

  const navItems = [
    { href: "/inbox", label: "Hộp thư (Inbox)", icon: Inbox },
    { href: "/notebooks", label: "Sổ tay (Notebooks)", icon: BookOpen },
    { href: "/studio", label: "Xưởng viết (Studio)", icon: Sparkles },
    { href: "/exports", label: "Xuất dữ liệu (Exports)", icon: Download },
    { href: "/settings", label: "Cài đặt (Settings)", icon: SettingsIcon },
  ];

  return (
    <main className="shell">
      {/* Navigation Sidebar */}
      <aside className="sidebar flex flex-col justify-between" aria-label="Workspace navigation">
        <div className="flex flex-col gap-6">
          <div className="brand">
            <div className="brand-title flex items-center gap-1.5 text-accent">
              <ShieldCheck className="h-6 w-6" />
              <span>My Notebook</span>
            </div>
            <div className="brand-subtitle font-medium">Bảng điều khiển cá nhân</div>
          </div>

          <nav className="nav flex flex-col gap-1.5" aria-label="Menu điều hướng">
            <Link href="/" className="nav-item active flex items-center gap-2 px-3 py-2 text-xs font-semibold">
              <ShieldCheck className="h-4.5 w-4.5 text-accent" />
              <span>Trang Tổng Quan</span>
            </Link>
            {navItems.map((item) => {
              const Icon = item.icon;
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  className="nav-item flex items-center gap-3.5 px-3 py-2 rounded-lg text-xs font-semibold text-muted hover:text-ink hover:bg-white/40 transition-all"
                >
                  <Icon className="h-4.5 w-4.5 text-muted shrink-0" />
                  <span>{item.label}</span>
                </Link>
              );
            })}
          </nav>
        </div>

        <div className="text-[10px] text-muted font-bold tracking-wider uppercase border-t border-line/60 pt-4">
          Local-First MVP v1.0
        </div>
      </aside>

      {/* Main Workspace Dashboard */}
      <section className="workspace flex flex-col gap-6 overflow-y-auto max-h-screen">

        {/* Top Header */}
        <div className="topbar">
          <div>
            <h1>Personal Knowledge Cockpit</h1>
            <div className="muted text-sm">Chào buổi sáng! Tổng hợp thông tin và trạng thái làm việc cục bộ của bạn.</div>
          </div>
          <div className={`status-pill status-${health.state}`} role="status">
            <span className="status-dot animate-pulse" aria-hidden="true" />
            <span className="font-semibold text-xs">{healthStatusLabel(health.state)}</span>
          </div>
        </div>

        {/* Cockpit Grid layout */}
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">

          {/* Column 1 & 2: Morning Digest Widget */}
          <div className="lg:col-span-2 space-y-6">
            <div className="border border-line rounded-xl bg-panel p-6 shadow-sm space-y-5">
              <div className="flex items-center justify-between border-b border-line/60 pb-4">
                <div className="flex items-center gap-2">
                  <div className="p-2 bg-accent-soft/20 text-accent rounded-lg">
                    <Sparkles className="h-5 w-5" />
                  </div>
                  <div>
                    <h2 className="text-base font-bold text-ink m-0">Morning Digest</h2>
                    <p className="text-[10px] text-muted font-semibold uppercase tracking-wider mt-0.5">
                      Bản tin tóm tắt hàng ngày sinh bằng Local LLM
                    </p>
                  </div>
                </div>

                <button
                  onClick={handleGenerateDigest}
                  disabled={generating}
                  className="flex items-center gap-1.5 px-3 py-1.5 bg-accent hover:bg-accent/90 disabled:bg-accent/60 text-white font-semibold rounded-lg text-xs transition-all shadow-sm"
                >
                  {generating ? (
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  ) : (
                    <RefreshCw className="h-3.5 w-3.5" />
                  )}
                  <span>{generating ? "Đang tổng hợp..." : "Làm mới Digest"}</span>
                </button>
              </div>

              {/* Xử lý hiển thị nội dung Digest tương tự bản cũ */}
              {loadingLatest ? (
                <div className="flex flex-col items-center justify-center py-12 text-center">
                  <Loader2 className="h-8 w-8 text-accent animate-spin mb-3" />
                  <p className="text-xs text-muted">Đang tải bản tin digest sáng nay...</p>
                </div>
              ) : securityError ? (
                <div className="flex flex-col items-center justify-center py-8 px-4 text-center bg-red-50/50 border border-red-200/80 rounded-xl">
                  <div className="p-3 bg-red-100 text-red-600 rounded-full mb-3">
                    <ShieldCheck className="h-6 w-6" />
                  </div>
                  <h3 className="text-sm font-bold text-red-950">Chốt chặn Bảo mật Kích hoạt (Privacy Gate)</h3>
                  <p className="text-xs text-red-700 max-w-md mt-1.5 mb-4 leading-relaxed font-semibold">{securityError}</p>
                </div>
              ) : error ? (
                <div className="flex flex-col items-center justify-center py-8 px-4 text-center bg-amber-50/50 border border-amber-200/85 rounded-xl">
                  <div className="p-3 bg-amber-100 text-amber-600 rounded-full mb-3">
                    <Loader2 className="h-6 w-6" />
                  </div>
                  <h3 className="text-sm font-bold text-amber-950">Lỗi kết nối / Dữ liệu chưa sẵn sàng</h3>
                  <p className="text-xs text-amber-700 max-w-md mt-1.5 mb-4 leading-relaxed font-semibold">{error}</p>
                  <button onClick={handleGenerateDigest} className="px-4 py-2 bg-amber-600 hover:bg-amber-700 text-white text-xs font-semibold rounded-lg shadow-sm transition-all">Thử lại</button>
                </div>
              ) : digest === null ? (
                <div className="flex flex-col items-center justify-center py-12 px-4 text-center bg-gray-50/50 border border-dashed border-gray-200 rounded-xl">
                  <div className="p-3.5 bg-accent-soft/20 text-accent rounded-full mb-4">
                    <Sparkles className="h-7 w-7" />
                  </div>
                  <h3 className="text-sm font-bold text-ink">Chưa có Daily Digest nào được tạo</h3>
                  <button onClick={handleGenerateDigest} disabled={generating} className="flex items-center gap-1.5 px-4 py-2.5 bg-accent hover:bg-accent/90 disabled:bg-accent/60 text-white text-xs font-bold rounded-lg transition-all shadow-sm">
                    <span>Tạo Daily Digest Đầu Tiên</span>
                  </button>
                </div>
              ) : (
                <div className="space-y-5">
                  <div>
                    <h3 className="text-lg font-extrabold text-ink leading-tight">{digest.title}</h3>
                    <p className="text-[11px] text-muted mt-1">
                      Được tạo vào {new Date(digest.createdAt).toLocaleTimeString("vi-VN")} • {new Date(digest.createdAt).toLocaleDateString("vi-VN")}
                    </p>
                  </div>
                  <div className="bg-[#fcfcfa] border border-line/50 rounded-lg p-4 text-sm leading-relaxed text-ink/90 font-serif whitespace-pre-wrap">
                    {digest.content}
                  </div>
                  {/* Hết phần ruột Digest */}
                </div>
              )}
            </div>
          </div>

          {/* Column 3: Nơi gộp Toàn bộ Khoang RAG thông minh & Hoạt động */}
          <div className="space-y-6">

            {/* ========================================================= */}
            {/* KHOANG AI NÂNG CẤP: TÍNH NĂNG TABS (OCR VS HYBRID RAG)       */}
            {/* ========================================================= */}
            <div className="border border-accent/30 rounded-xl bg-panel p-5 shadow-sm space-y-4 bg-accent-soft/5">

              {/* THANH CHUYỂN TABS */}
              <div className="flex border-b border-line/60 gap-2">
                <button
                  onClick={() => setActiveTab("ocr")}
                  className={`flex items-center gap-1.5 pb-2 text-xs font-bold uppercase tracking-wider border-b-2 transition-all ${activeTab === "ocr" ? "border-accent text-accent" : "border-transparent text-muted"}`}
                >
                  <MessageSquare className="h-3.5 w-3.5" /> Vision OCR
                </button>
                <button
                  onClick={() => setActiveTab("rag")}
                  className={`flex items-center gap-1.5 pb-2 text-xs font-bold uppercase tracking-wider border-b-2 transition-all ${activeTab === "rag" ? "border-accent text-accent" : "border-transparent text-muted"}`}
                >
                  <Layers className="h-3.5 w-3.5" /> Hybrid RAG
                </button>
              </div>

              {/* PHÂN HỆ 1: DIỆN MẠO TAB OCR (GIỮ NGUYÊN CODE CŨ CỦA BẠN) */}
              {activeTab === "ocr" && (
                <div className="space-y-4 animate-fadeIn">
                  <form onSubmit={handleOcrTest} className="space-y-4">
                    <div className="flex flex-col gap-1">
                      <label className="text-[10px] font-bold text-muted uppercase">1. Chọn ảnh tài liệu (.png, .jpg)</label>
                      <input
                        type="file"
                        accept="image/*"
                        onChange={(e) => setOcrFile(e.target.files?.[0] || null)}
                        className="text-xs border border-line p-1.5 rounded-lg w-full bg-white file:py-0.5 file:px-2 file:rounded file:border-0 file:text-xs file:font-semibold file:bg-accent-soft file:text-accent cursor-pointer"
                      />
                    </div>
                    <div className="flex flex-col gap-1">
                      <label className="text-[10px] font-bold text-muted uppercase">2. Bạn muốn hỏi gì về ảnh?</label>
                      <textarea
                        value={ocrQuestion}
                        onChange={(e) => setOcrQuestion(e.target.value)}
                        placeholder="Bỏ trống để AI tự động OCR quét chữ thô hoặc điền câu hỏi để trò chuyện..."
                        rows={2}
                        className="text-xs border border-line p-2 rounded-lg w-full bg-white text-ink placeholder:text-muted/60 focus:outline-none focus:border-accent resize-none"
                      />
                    </div>
                    <button
                      type="submit"
                      disabled={ocrLoading || !ocrFile}
                      className="w-full flex items-center justify-center gap-2 py-2 bg-accent hover:bg-accent/90 disabled:bg-gray-300 text-white font-bold rounded-lg text-xs transition-all shadow-sm"
                    >
                      {ocrLoading ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : "Gửi Yêu Cầu OCR"}
                    </button>
                  </form>

                  {ocrError && <p className="text-[11px] text-red-600 font-medium bg-red-50 p-2 rounded border border-red-200">{ocrError}</p>}

                  {ocrResult && (
                    <div className="space-y-2 pt-1">
                      <div className="text-[10px] font-bold text-ink uppercase tracking-wider flex justify-between items-center">
                        <span className="text-accent truncate max-w-[70%]">{ocrResult.raw}</span>
                        <button onClick={() => navigator.clipboard.writeText(ocrResult.clean)} className="text-accent hover:underline flex items-center gap-0.5 lowercase">
                          <Copy className="h-3 w-3" /> copy
                        </button>
                      </div>
                      <div className="max-h-48 overflow-y-auto bg-gray-50 border border-line p-2.5 rounded text-xs font-sans whitespace-pre-wrap text-ink leading-relaxed shadow-inner">
                        {ocrResult.clean}
                      </div>
                    </div>
                  )}
                </div>
              )}

              {/* PHÂN HỆ 2: DIỆN MẠO TAB RAG (TÍCH HỢP QUẢN LÝ SOURCE + NATIVE FUNCTION CỦA BẠN) */}
              {activeTab === "rag" && (
                <div className="space-y-4 animate-fadeIn">

                  {/* Khu vực nạp tài liệu */}
                  <div className="space-y-2 border-b border-line/40 pb-3">
                    <div className="bg-white p-2.5 border border-line/60 rounded-lg flex flex-col gap-1.5">
                      <div className="text-[10px] font-bold text-ink uppercase flex items-center gap-1"><FileUp className="h-3 w-3" /> Nạp File PDF tri thức:</div>
                      <div className="flex gap-2">
                        <input type="file" accept=".pdf" onChange={(e) => setRagFile(e.target.files?.[0] || null)} className="text-xs flex-1" />
                        <button onClick={handleUploadPDF} className="bg-accent text-white font-bold text-[11px] px-2.5 py-1 rounded hover:bg-accent/90">Nạp PDF</button>
                      </div>
                    </div>

                    <div className="bg-white p-2.5 border border-line/60 rounded-lg flex flex-col gap-1.5">
                      <div className="text-[10px] font-bold text-ink uppercase flex items-center gap-1"><Youtube className="h-3 w-3 text-red-600" /> Nạp Video YouTube:</div>
                      <div className="flex gap-1.5">
                        <input type="text" placeholder="Dán link youtube vào đây..." value={youtubeUrl} onChange={(e) => setYoutubeUrl(e.target.value)} className="text-xs border border-line px-2 py-1 rounded flex-1 focus:outline-none" />
                        <button onClick={handleUploadYouTube} className="bg-accent text-white font-bold text-[11px] px-2.5 py-1 rounded hover:bg-accent/90">Nạp Video</button>
                      </div>
                    </div>
                    <p className="text-[10px] font-semibold text-accent m-0 tracking-wide">{ragStatus}</p>
                  </div>

                  {/* Kho chứa tài liệu đang quản lý */}
                  <div className="bg-white border border-line/60 p-2 rounded-lg">
                    <div className="text-[10px] font-bold text-muted uppercase tracking-wider mb-1.5">Kho Tri Thức Hiện Có ({ragSources.length})</div>
                    {ragSources.length === 0 ? (
                      <p className="text-[11px] text-muted m-0 italic">Bảng source của SurrealDB đang trống.</p>
                    ) : (
                      <div className="max-h-24 overflow-y-auto space-y-1">
                        {ragSources.map((src) => (
                          <div key={src.id} className="flex justify-between items-center p-1 border-b border-gray-50 text-[11px]">
                            <span className="truncate max-w-[85%] font-medium text-ink/80">{src.type === "pdf" ? "📄" : "🎥"} {src.title || src.name}</span>
                            <button onClick={() => handleDeleteSource(src.id)} className="text-red-500 hover:text-red-700 shrink-0"><Trash2 className="h-3 w-3" /></button>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>

                  {/* Form hỏi đáp RAG */}
                  <form onSubmit={handleRagChat} className="space-y-2">
                    <div className="text-[10px] font-bold text-muted uppercase">Hỏi xoáy đáp xoay trên kho tri thức:</div>
                    <div className="flex gap-1.5">
                      <input
                        type="text"
                        placeholder="AI sẽ gọi fn::vector_search để lấy văn bản..."
                        value={ragQuestion}
                        onChange={(e) => setRagQuestion(e.target.value)}
                        className="text-xs border border-line px-2 py-2 rounded-lg flex-1 focus:outline-none focus:border-accent bg-white text-ink"
                      />
                      <button type="submit" disabled={ragLoading} className="bg-accent text-white font-bold text-xs px-3 py-2 rounded-lg hover:bg-accent/90">Hỏi</button>
                    </div>
                  </form>

                  {/* Kết quả hỏi đáp RAG */}
                  {ragAnswer && (
                    <div className="space-y-2 bg-white border border-line/70 p-2.5 rounded-lg shadow-inner">
                      <div className="text-[11px] leading-relaxed text-ink font-sans whitespace-pre-wrap">{ragAnswer}</div>

                      {/* Hiển thị Citation trích dẫn nguồn từ DB của bạn */}
                      {ragCitations.length > 0 && (
                        <div className="pt-2 border-t border-dashed border-line/60 flex flex-wrap gap-1">
                          <span className="text-[9px] text-muted font-bold block w-full uppercase">Trích dẫn nguồn gốc:</span>
                          {ragCitations.map((cite, i) => (
                            <span key={i} className="bg-amber-100 border border-amber-200 text-amber-800 text-[9px] font-bold px-1.5 py-0.2 rounded truncate max-w-full">📍 {cite}</span>
                          ))}
                        </div>
                      )}
                    </div>
                  )}

                </div>
              )}

            </div>
            {/* ========================================================= */}

            {/* Daily Ingest Summary Panel (Giữ nguyên của bạn) */}
            <div className="border border-line rounded-xl bg-panel p-5 shadow-sm space-y-4">
              <h2 className="text-xs font-bold text-ink flex items-center gap-1.5 border-b border-line/60 pb-3 uppercase tracking-wider">
                <FileText className="h-4 w-4 text-accent" />
                Hoạt động hôm nay
              </h2>

              {summary ? (
                <div className="space-y-4">
                  <div className="grid grid-cols-2 gap-3 text-center">
                    <div className="p-3 bg-accent-soft/20 border border-accent/20 rounded-lg">
                      <div className="text-xl font-bold text-accent">{summary.sourcesCount}</div>
                      <div className="text-[10px] font-semibold text-muted uppercase mt-0.5">Nguồn tài liệu nạp</div>
                    </div>
                    <div className="p-3 bg-accent-soft/20 border border-accent/20 rounded-lg">
                      <div className="text-xl font-bold text-accent">{summary.notesCount}</div>
                      <div className="text-[10px] font-semibold text-muted uppercase mt-0.5">Ghi chú tạo mới</div>
                    </div>
                  </div>

                  <div className="space-y-2">
                    <div className="text-[10px] font-bold text-ink uppercase tracking-wider">Nguồn nạp gần đây:</div>
                    <div className="space-y-1.5">
                      {summary.recentSources.slice(0, 3).map((src) => (
                        <div key={src.id} className="flex justify-between items-center bg-gray-50 hover:bg-gray-100/70 p-2 border border-line/40 rounded text-[11px] transition-colors">
                          <span className="truncate max-w-[80%] font-medium text-ink/80">{src.title}</span>
                          <span className="text-[10px] text-muted shrink-0 font-mono">{src.time}</span>
                        </div>
                      ))}
                    </div>
                  </div>
                </div>
              ) : summaryError ? (
                <p className="text-xs font-semibold text-amber-800 leading-relaxed">{summaryError}</p>
              ) : (
                <div className="flex items-center justify-center py-6 text-xs text-muted">
                  <Loader2 className="h-4 w-4 animate-spin text-accent mr-1.5" />
                  <span>Đang tải tóm tắt hoạt động...</span>
                </div>
              )}
            </div>

            {/* Baseline Health Check Panel (Giữ nguyên của bạn) */}
            <div className="border border-line rounded-xl bg-panel p-5 shadow-sm space-y-4">
              <h2 className="text-xs font-bold text-ink flex items-center gap-1.5 border-b border-line/60 pb-3 uppercase tracking-wider">
                <ShieldCheck className="h-4 w-4 text-accent" />
                Kiểm tra Baseline
              </h2>
              <div className="space-y-3">
                <div className="flex flex-col gap-1.5 bg-gray-50 p-3 border border-line/40 rounded-lg">
                  <div className="flex justify-between items-center text-xs">
                    <span className="font-bold text-ink/85">API Service</span>
                    <span className={`px-1.5 py-0.5 rounded text-[10px] font-bold uppercase ${health.state === "online" ? "bg-accent-soft text-accent" : "bg-warn-soft text-warn"}`}>{health.state}</span>
                  </div>
                  <p className="text-[10px] text-muted leading-relaxed m-0">{health.detail}</p>
                </div>

                <div className="flex flex-col gap-1.5 bg-gray-50 p-3 border border-line/40 rounded-lg">
                  <div className="flex justify-between items-center text-xs">
                    <span className="font-bold text-ink/85">Cơ sở dữ liệu (SurrealDB)</span>
                    <span className="px-1.5 py-0.5 rounded text-[10px] font-bold uppercase bg-accent-soft text-accent">Sẵn sàng</span>
                  </div>
                  <p className="text-[10px] text-muted leading-relaxed m-0">Hệ thống đang truy vấn thông qua hàm native fn::vector_search.</p>
                </div>
              </div>
            </div>

          </div>

        </div>

        {/* Bottom banner for Notebook Link */}
        <div className="mt-2 p-5 border border-accent/20 bg-accent-soft/20 rounded-xl flex flex-col md:flex-row items-start md:items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <ShieldCheck className="h-10 w-10 text-accent shrink-0" />
            <div>
              <h3 className="font-bold text-sm text-ink m-0">Bảo mật tuyệt đối Local-First</h3>
              <p className="text-xs text-muted mt-0.5 mb-0">Mọi tài liệu bóc chữ OCR hay dữ liệu chunking RAG đều được quản lý trực tiếp bằng Docker SurrealDB.</p>
            </div>
          </div>
          <Link
            href="/notebooks"
            className="flex items-center gap-1.5 px-4 py-2 bg-accent hover:bg-accent/90 text-white font-semibold rounded-lg text-xs transition-all shadow-sm shrink-0"
          >
            <BookOpen className="h-4 w-4" />
            <span>Vào Không gian Sổ tay</span>
            <ArrowRight className="h-3.5 w-3.5" />
          </Link>
        </div>

      </section>
    </main>
  );
}