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
  ArrowRight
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

  useEffect(() => {
    let isMounted = true;

    // Fetch baseline health
    fetchBackendHealth().then((result) => {
      if (isMounted) {
        setHealth(result);
      }
    });

    // Fetch digest and daily summary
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
          console.error("Failed to fetch daily summary", err);
          setSummaryError("Không thể tải tóm tắt hoạt động trong ngày.");
        }
      });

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
      
      // Fetch fresh summary from backend after generating digest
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

        {/* Cockpit Grid layout: Digest + Ingest Activity */}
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
                  <p className="text-xs text-red-700 max-w-md mt-1.5 mb-4 leading-relaxed font-semibold">
                    {securityError}
                  </p>
                  <div className="text-[10px] text-red-500 font-semibold uppercase tracking-wider">
                    Chế độ Local-First được bảo vệ nghiêm ngặt
                  </div>
                </div>
              ) : error ? (
                <div className="flex flex-col items-center justify-center py-8 px-4 text-center bg-amber-50/50 border border-amber-200/85 rounded-xl">
                  <div className="p-3 bg-amber-100 text-amber-600 rounded-full mb-3">
                    <Loader2 className="h-6 w-6" />
                  </div>
                  <h3 className="text-sm font-bold text-amber-950">Lỗi kết nối / Dữ liệu chưa sẵn sàng</h3>
                  <p className="text-xs text-amber-700 max-w-md mt-1.5 mb-4 leading-relaxed font-semibold">
                    {error}
                  </p>
                  <button
                    onClick={handleGenerateDigest}
                    className="px-4 py-2 bg-amber-600 hover:bg-amber-700 text-white text-xs font-semibold rounded-lg shadow-sm transition-all"
                  >
                    Thử lại
                  </button>
                </div>
              ) : digest === null ? (
                <div className="flex flex-col items-center justify-center py-12 px-4 text-center bg-gray-50/50 border border-dashed border-gray-200 rounded-xl">
                  <div className="p-3.5 bg-accent-soft/20 text-accent rounded-full mb-4">
                    <Sparkles className="h-7 w-7" />
                  </div>
                  <h3 className="text-sm font-bold text-ink">Chưa có Daily Digest nào được tạo</h3>
                  <p className="text-xs text-muted max-w-sm mt-1.5 mb-5 leading-relaxed font-medium">
                    Tổng hợp tất cả tài liệu nạp và ghi chú mới trong 24 giờ qua thành một bản tóm tắt tri thức hữu ích.
                  </p>
                  <button
                    onClick={handleGenerateDigest}
                    disabled={generating}
                    className="flex items-center gap-1.5 px-4 py-2.5 bg-accent hover:bg-accent/90 disabled:bg-accent/60 text-white text-xs font-bold rounded-lg transition-all shadow-sm"
                  >
                    {generating ? (
                      <Loader2 className="h-4 w-4 animate-spin" />
                    ) : (
                      <Sparkles className="h-4 w-4" />
                    )}
                    <span>{generating ? "Đang tạo bản tin..." : "Tạo Daily Digest Đầu Tiên"}</span>
                  </button>
                </div>
              ) : (
                <div className="space-y-5">
                  {/* Digest Date & Title */}
                  <div>
                    <h3 className="text-lg font-extrabold text-ink leading-tight">{digest.title}</h3>
                    <p className="text-[11px] text-muted mt-1">
                      Được tạo vào {new Date(digest.createdAt).toLocaleTimeString("vi-VN")} • {new Date(digest.createdAt).toLocaleDateString("vi-VN")}
                    </p>
                  </div>

                  {/* Core Summary Paragraph */}
                  <div className="bg-[#fcfcfa] border border-line/50 rounded-lg p-4 text-sm leading-relaxed text-ink/90 font-serif">
                    {digest.content}
                  </div>

                  {/* Open Questions & Action Items */}
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4 pt-2">
                    
                    {/* Open Questions */}
                    <div className="space-y-2.5">
                      <h4 className="text-xs font-bold text-ink flex items-center gap-1.5 uppercase tracking-wider">
                        <HelpCircle className="h-4 w-4 text-accent" />
                        Câu hỏi mở trong ngày
                      </h4>
                      <ul className="space-y-2">
                        {digest.openQuestions.map((q, idx) => (
                          <li key={idx} className="text-xs text-muted leading-relaxed pl-4 border-l-2 border-accent-soft relative">
                            <span className="absolute left-0 top-0.5 text-accent font-bold">•</span>
                            {q}
                          </li>
                        ))}
                      </ul>
                    </div>

                    {/* Todo list / read next */}
                    <div className="space-y-2.5">
                      <h4 className="text-xs font-bold text-ink flex items-center gap-1.5 uppercase tracking-wider">
                        <ListTodo className="h-4 w-4 text-accent" />
                        Việc cần đọc/xử lý tiếp
                      </h4>
                      <ul className="space-y-2">
                        {digest.todoNext.map((todo, idx) => (
                          <li key={idx} className="text-xs text-muted leading-relaxed flex items-start gap-1.5">
                            <CheckCircle2 className="h-4 w-4 text-accent shrink-0 mt-0.5" />
                            <span>{todo}</span>
                          </li>
                        ))}
                      </ul>
                    </div>

                  </div>

                  {/* Sources used reference */}
                  <div className="pt-4 border-t border-line/60 flex flex-wrap gap-2 items-center text-[11px] text-muted">
                    <span className="font-semibold uppercase tracking-wider text-[10px]">Tài liệu được tổng hợp:</span>
                    {digest.sourcesInDigest.map((src) => (
                      <span key={src.id} className="bg-gray-100 border border-line/80 px-2 py-0.5 rounded text-[10px] text-ink font-medium">
                        {src.title}
                      </span>
                    ))}
                  </div>

                </div>
              )}
            </div>
          </div>

          {/* Column 3: Daily Summary & Baseline Check */}
          <div className="space-y-6">
            
            {/* Daily Ingest Summary Panel */}
            <div className="border border-line rounded-xl bg-panel p-5 shadow-sm space-y-4">
              <h2 className="text-xs font-bold text-ink flex items-center gap-1.5 border-b border-line/60 pb-3 uppercase tracking-wider">
                <FileText className="h-4 w-4 text-accent" />
                Hoạt động hôm nay
              </h2>

              {summary ? (
                <div className="space-y-4">
                  {/* Counts Stats */}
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

                  {/* Recent Sources List */}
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

                  {/* Recent Notes List */}
                  <div className="space-y-2">
                    <div className="text-[10px] font-bold text-ink uppercase tracking-wider">Ghi chú vừa tạo:</div>
                    <div className="space-y-1.5">
                      {summary.recentNotes.slice(0, 3).map((note) => (
                        <div key={note.id} className="flex justify-between items-center bg-gray-50 hover:bg-gray-100/70 p-2 border border-line/40 rounded text-[11px] transition-colors">
                          <span className="truncate max-w-[80%] font-medium text-ink/80">{note.title}</span>
                          <span className="text-[10px] text-muted shrink-0 font-mono">{note.time}</span>
                        </div>
                      ))}
                    </div>
                  </div>

                </div>
              ) : summaryError ? (
                <div className="flex flex-col items-center justify-center py-6 px-3 text-center bg-amber-50/60 border border-amber-200/85 rounded-lg">
                  <HelpCircle className="h-5 w-5 text-amber-600 mb-2" />
                  <p className="text-xs font-semibold text-amber-800 leading-relaxed">{summaryError}</p>
                  <button
                    onClick={async () => {
                      setSummaryError(null);
                      try {
                        const updatedSummary = await fetchDailySummary();
                        setSummary(updatedSummary);
                      } catch (err) {
                        console.error("Failed to retry daily summary", err);
                        setSummaryError("Không thể tải tóm tắt hoạt động trong ngày.");
                      }
                    }}
                    className="mt-3 px-3 py-1.5 bg-amber-600 hover:bg-amber-700 text-white text-[11px] font-semibold rounded-lg shadow-sm transition-all"
                  >
                    Thử lại
                  </button>
                </div>
              ) : (
                <div className="flex items-center justify-center py-6 text-xs text-muted">
                  <Loader2 className="h-4 w-4 animate-spin text-accent mr-1.5" />
                  <span>Đang tải tóm tắt hoạt động...</span>
                </div>
              )}
            </div>

            {/* Baseline Health Check Panel */}
            <div className="border border-line rounded-xl bg-panel p-5 shadow-sm space-y-4">
              <h2 className="text-xs font-bold text-ink flex items-center gap-1.5 border-b border-line/60 pb-3 uppercase tracking-wider">
                <ShieldCheck className="h-4 w-4 text-accent" />
                Kiểm tra Baseline
              </h2>

              <div className="space-y-3">
                {/* API Status */}
                <div className="flex flex-col gap-1.5 bg-gray-50 p-3 border border-line/40 rounded-lg">
                  <div className="flex justify-between items-center text-xs">
                    <span className="font-bold text-ink/85">API Service</span>
                    <span className={`px-1.5 py-0.5 rounded text-[10px] font-bold uppercase ${
                      health.state === "online" ? "bg-accent-soft text-accent" : "bg-warn-soft text-warn"
                    }`}>{health.state}</span>
                  </div>
                  <p className="text-[10px] text-muted leading-relaxed m-0">{health.detail}</p>
                </div>

                {/* Database Status */}
                <div className="flex flex-col gap-1.5 bg-gray-50 p-3 border border-line/40 rounded-lg">
                  <div className="flex justify-between items-center text-xs">
                    <span className="font-bold text-ink/85">Cơ sở dữ liệu (SurrealDB)</span>
                    <span className="px-1.5 py-0.5 rounded text-[10px] font-bold uppercase bg-accent-soft text-accent">Sẵn sàng</span>
                  </div>
                  <p className="text-[10px] text-muted leading-relaxed m-0">SurrealDB kết nối cục bộ qua cổng mặc định và lưu trữ volume an toàn.</p>
                </div>

                {/* Provider Mode Status */}
                <div className="flex flex-col gap-1.5 bg-gray-50 p-3 border border-line/40 rounded-lg">
                  <div className="flex justify-between items-center text-xs">
                    <span className="font-bold text-ink/85">Ranh giới Bảo mật</span>
                    <span className="px-1.5 py-0.5 rounded text-[10px] font-bold uppercase bg-accent-soft text-accent">Cục bộ</span>
                  </div>
                  <p className="text-[10px] text-muted leading-relaxed m-0">Toàn bộ tác vụ AI chạy local (Ollama/LM Studio). Không truyền dữ liệu ra ngoài.</p>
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
              <p className="text-xs text-muted mt-0.5 mb-0">Hệ thống đã sẵn sàng với bộ lọc Metadata bảo mật. Mọi note và source đều được bảo vệ cục bộ.</p>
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


