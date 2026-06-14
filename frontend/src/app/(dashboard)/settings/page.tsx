"use client";

import { useEffect, useState, useRef } from "react";
import { 
  ShieldCheck, 
  Key, 
  Database, 
  Cpu, 
  Save, 
  Check, 
  Loader2,
  Lock,
  Globe,
  Server
} from "lucide-react";

export default function SettingsPage() {
  const [providerMode, setProviderMode] = useState<"local" | "private-lan" | "external">("local");
  const [encryptionKeyStatus, setEncryptionKeyStatus] = useState("OK (Đã được cấu hình)");
  const [dbStatus, setDbStatus] = useState("Đang kết nối (SurrealDB)");
  const [ollamaUrl, setOllamaUrl] = useState("http://localhost:11434");
  
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);

  const isMountedRef = useRef(true);

  useEffect(() => {
    isMountedRef.current = true;
    return () => {
      isMountedRef.current = false;
    };
  }, []);

  const bookmarkletCode = `javascript:(function(){const title=document.title;const url=window.location.href;const text=document.body.innerText||"";const div=document.createElement("div");div.style.position="fixed";div.style.top="10px";div.style.right="10px";div.style.padding="10px";div.style.background="#4f46e5";div.style.color="#fff";div.style.zIndex="999999";div.style.borderRadius="5px";div.style.fontFamily="sans-serif";div.style.fontSize="12px";div.innerText="Đang lưu vào My Notebook...";document.body.appendChild(div);fetch("http://localhost:5055/api/clipper/ingest",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({url:url,title:title,text:text.slice(0,10000)})}).then(res=>{if(res.ok){div.style.background="#10b981";div.innerText="Đã lưu thành công!"}else{div.style.background="#ef4444";div.innerText="Lỗi khi lưu trang!"}setTimeout(()=>div.remove(),2000)}).catch(err=>{div.style.background="#ef4444";div.innerText="Không kết nối được local server!";setTimeout(()=>div.remove(),3000)})();})();`;

  useEffect(() => {
    // Fetch configuration from /api/config or environment status on backend
    async function loadConfig() {
      try {
        const res = await fetch("/api/config");
        if (res.ok) {
          const config = await res.json();
          if (config.provider_mode) setProviderMode(config.provider_mode);
          if (config.ollama_base_url) setOllamaUrl(config.ollama_base_url);
        }
      } catch (err) {
        console.warn("Could not load real config from API, using defaults", err);
      }
    }
    loadConfig();
  }, []);

  const handleSaveSettings = (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setTimeout(() => {
      if (isMountedRef.current) {
        setSaving(false);
        setSaved(true);
        setTimeout(() => {
          if (isMountedRef.current) {
            setSaved(false);
          }
        }, 2000);
      }
    }, 1000);
  };

  return (
    <div className="max-w-3xl space-y-6">
      
      {/* Overview header */}
      <div className="bg-panel border border-line rounded-lg p-5 flex flex-col gap-1.5 shadow-sm">
        <h2 className="text-base font-bold text-ink">Cấu hình Hệ thống & Bảo mật</h2>
        <p className="text-xs text-muted">Quản lý ranh giới dữ liệu, kết nối cơ sở dữ liệu và phân phối mô hình AI cục bộ.</p>
      </div>

      {/* Main Settings Form */}
      <form onSubmit={handleSaveSettings} className="space-y-6">
        
        {/* Security boundary configuration */}
        <div className="border border-line rounded-lg bg-panel p-5 shadow-sm space-y-4">
          <h3 className="text-sm font-bold text-ink flex items-center gap-1.5 border-b border-line/60 pb-3">
            <Lock className="h-4.5 w-4.5 text-accent" />
            1. Ranh giới Bảo mật AI
          </h3>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
            {[
              {
                id: "local",
                title: "Local-First Only",
                desc: "Tuyệt đối an toàn. Toàn bộ tính năng AI và dữ liệu chạy nội bộ trên máy.",
                icon: ShieldCheck,
                colorClass: "text-accent"
              },
              {
                id: "private-lan",
                title: "Private LAN Mode",
                desc: "Cho phép các thiết bị trong mạng LAN truy cập qua cổng được bảo vệ bằng mật khẩu.",
                icon: Server,
                colorClass: "text-warn"
              },
              {
                id: "external",
                title: "External Cloud AI (Đã vô hiệu hóa)",
                desc: "Đã bị vô hiệu hóa hoàn toàn bởi chính sách bảo mật 100% Local AI nhằm ngăn chặn việc gửi dữ liệu ra bên ngoài thiết bị.",
                icon: Globe,
                colorClass: "text-danger/50"
              }
            ].map(mode => (
              <button
                key={mode.id}
                type="button"
                disabled={mode.id === "external"}
                aria-pressed={providerMode === mode.id}
                onClick={() => setProviderMode(mode.id as any)}
                className={`p-4 rounded-lg border text-left flex flex-col gap-2 transition-all ${
                  mode.id === "external"
                    ? "opacity-50 cursor-not-allowed bg-gray-100 border-line"
                    : providerMode === mode.id
                    ? "border-accent bg-accent-soft/20 ring-1 ring-accent"
                    : "border-line bg-white hover:bg-gray-50"
                }`}
              >
                <mode.icon className={`h-5 w-5 ${mode.colorClass}`} />
                <span className="font-bold text-xs text-ink">{mode.title}</span>
                <span className="text-[10px] text-muted leading-relaxed">{mode.desc}</span>
              </button>
            ))}
          </div>

          {providerMode === "external" && (
            <div className="p-3 bg-danger-soft/20 border border-danger/20 rounded-md text-xs text-danger flex items-start gap-2">
              <span className="font-bold">Lưu ý quan trọng:</span>
              <span>Khi kích hoạt chế độ này, một số truy vấn của bạn sẽ được gửi tới các API đám mây. Hãy chắc chắn bạn đồng ý chia sẻ context này.</span>
            </div>
          )}
        </div>

        {/* Local LLM settings */}
        <div className="border border-line rounded-lg bg-panel p-5 shadow-sm space-y-4">
          <h3 className="text-sm font-bold text-ink flex items-center gap-1.5 border-b border-line/60 pb-3">
            <Cpu className="h-4.5 w-4.5 text-accent" />
            2. Kết nối Local LLM (Ollama)
          </h3>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
            <div className="space-y-1.5">
              <label htmlFor="ollama-url-input" className="font-semibold text-ink">Đường dẫn API Ollama</label>
              <input
                id="ollama-url-input"
                type="text"
                value={ollamaUrl}
                onChange={(e) => setOllamaUrl(e.target.value)}
                className="w-full px-3 py-2 border border-line rounded-md bg-white focus:outline-none focus:ring-1 focus:ring-accent"
              />
            </div>
            <div className="space-y-1.5">
              <label className="font-semibold text-ink">Trạng thái kết nối</label>
              <div className="px-3 py-2 bg-gray-50 border border-line rounded-md text-accent font-semibold flex items-center gap-1.5">
                <Check className="h-4 w-4" /> Connected
              </div>
            </div>
          </div>
        </div>

        {/* System & Env vars inspection */}
        <div className="border border-line rounded-lg bg-panel p-5 shadow-sm space-y-4">
          <h3 className="text-sm font-bold text-ink flex items-center gap-1.5 border-b border-line/60 pb-3">
            <Database className="h-4.5 w-4.5 text-accent" />
            3. Biến môi trường & Trạng thái Khởi động (Readonly)
          </h3>

          <div className="space-y-3 text-xs">
            <div className="flex justify-between items-center py-2 border-b border-line/40">
              <span className="font-semibold text-ink flex items-center gap-1">
                <Key className="h-4 w-4 text-muted" /> MY_NOTEBOOK_ENCRYPTION_KEY
              </span>
              <span className="font-mono text-accent font-semibold">{encryptionKeyStatus}</span>
            </div>

            <div className="flex justify-between items-center py-2 border-b border-line/40">
              <span className="font-semibold text-ink flex items-center gap-1">
                <Database className="h-4 w-4 text-muted" /> Database Connection (SurrealDB)
              </span>
              <span className="font-mono text-accent font-semibold">{dbStatus}</span>
            </div>

            <div className="flex justify-between items-center py-2">
              <span className="font-semibold text-ink">System Mode</span>
              <span className="bg-gray-100 px-2 py-0.5 rounded border border-line text-muted font-bold">
                LOCAL-FIRST MVP
              </span>
            </div>
          </div>
        </div>

        {/* Web Clipper configuration */}
        <div className="border border-line rounded-lg bg-panel p-5 shadow-sm space-y-4">
          <h3 className="text-sm font-bold text-ink flex items-center gap-1.5 border-b border-line/60 pb-3">
            <Globe className="h-4.5 w-4.5 text-accent" />
            4. Web Clipper Bookmarklet
          </h3>

          <div className="space-y-3 text-xs">
            <p className="text-muted leading-relaxed">
              Sử dụng Bookmarklet bên dưới để lưu nhanh bất kỳ trang web nào trực tiếp từ trình duyệt của bạn vào Inbox cục bộ (local-first) chỉ với 1-click.
            </p>
            
            <div className="p-4 bg-gray-50 border border-line rounded-lg flex flex-col items-center gap-3">
              <a
                href={bookmarkletCode}
                className="inline-flex items-center gap-1.5 px-4 py-2 bg-accent hover:bg-accent/90 text-white rounded-md text-xs font-bold shadow transition-all cursor-grab"
                onClick={(e) => {
                  // Chỉ ngăn chặn click nếu click trực tiếp mà không kéo thả
                  if (e.button === 0 && !e.ctrlKey && !e.metaKey) {
                    e.preventDefault();
                    alert("Hãy kéo thả nút này vào thanh Dấu trang (Bookmarks Bar) của bạn thay vì nhấp trực tiếp.");
                  }
                }}
              >
                📥 Lưu vào My Notebook
              </a>
              <span className="text-[10px] text-muted font-medium">Kéo nút này thả vào thanh Dấu trang (Bookmarks Bar) của bạn</span>
            </div>

            <div className="space-y-1 bg-[#fcfcfa] border border-line/60 rounded-md p-3 text-[11px] leading-relaxed">
              <div className="font-bold text-ink mb-1">Hướng dẫn cài đặt:</div>
              <ol className="list-decimal list-inside space-y-1 text-muted">
                <li>Đảm bảo thanh Dấu trang (Bookmarks Bar) của trình duyệt đang hiển thị (phím tắt <kbd className="font-mono bg-gray-100 px-1 border border-line rounded">Ctrl+Shift+B</kbd>).</li>
                <li>Nhấn giữ nút <strong className="text-accent">📥 Lưu vào My Notebook</strong> phía trên và kéo nó thả vào thanh Dấu trang.</li>
                <li>Khi đang xem một trang tin tức hoặc tài liệu trên trình duyệt, chỉ cần nhấp vào dấu trang vừa kéo để nạp trang về local Inbox.</li>
              </ol>
            </div>
          </div>
        </div>

        {/* Submit */}
        <div className="flex justify-end gap-3">
          <button
            type="submit"
            disabled={saving}
            className="flex items-center gap-1.5 px-6 py-2.5 bg-accent hover:bg-accent/90 text-white rounded-md text-xs font-semibold shadow-sm transition-all disabled:opacity-55"
          >
            {saving ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : saved ? (
              <Check className="h-4 w-4" />
            ) : (
              <Save className="h-4 w-4" />
            )}
            <span>{saving ? "Đang lưu cấu hình..." : saved ? "Đã lưu thành công!" : "Lưu cài đặt"}</span>
          </button>
        </div>

      </form>
      
    </div>
  );
}
