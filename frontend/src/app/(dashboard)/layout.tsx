"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import { 
  BackendHealth, 
  fetchBackendHealth, 
  healthStatusLabel 
} from "@/lib/api/health";
import { PrivacyIndicator } from "@/components/PrivacyIndicator";
import { 
  Inbox, 
  BookOpen, 
  Sparkles, 
  Download, 
  Settings as SettingsIcon,
  ShieldCheck
} from "lucide-react";

export default function DashboardLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const pathname = usePathname();
  const [health, setHealth] = useState<BackendHealth>({
    state: "loading",
    detail: "Checking API health"
  });

  useEffect(() => {
    let isMounted = true;

    fetchBackendHealth().then((result) => {
      if (isMounted) {
        setHealth(result);
      }
    });

    // Setup polling for health check every 15 seconds
    const interval = setInterval(() => {
      fetchBackendHealth().then((result) => {
        if (isMounted) {
          setHealth(result);
        }
      });
    }, 15000);

    return () => {
      isMounted = false;
      clearInterval(interval);
    };
  }, []);

  const navItems = [
    { href: "/inbox", label: "Hộp thư (Inbox)", icon: Inbox },
    { href: "/notebooks", label: "Sổ tay (Notebooks)", icon: BookOpen },
    { href: "/studio", label: "Xưởng viết (Studio)", icon: Sparkles },
    { href: "/exports", label: "Xuất dữ liệu (Exports)", icon: Download },
    { href: "/settings", label: "Cài đặt (Settings)", icon: SettingsIcon },
  ];

  const getPageTitle = () => {
    if (pathname.startsWith("/inbox")) return "Hộp thư thu nhận";
    if (pathname.startsWith("/notebooks")) return "Không gian Notebook";
    if (pathname.startsWith("/studio")) return "Xưởng soạn thảo Recipe";
    if (pathname.startsWith("/exports")) return "Xuất bản và Làm sạch Metadata";
    if (pathname.startsWith("/settings")) return "Cấu hình bảo mật hệ thống";
    return "Bảng điều khiển";
  };

  return (
    <div className="min-h-screen grid grid-cols-1 md:grid-cols-[260px_1fr]">
      {/* Sidebar Navigation */}
      <aside className="border-r border-line bg-[#eeeee8] p-5 flex flex-col justify-between h-screen sticky top-0">
        <div className="flex flex-col gap-6">
          {/* Logo brand */}
          <Link href="/notebooks" className="flex flex-col gap-1 hover:opacity-90">
            <div className="text-xl font-bold flex items-center gap-1.5 text-accent">
              <ShieldCheck className="h-6 w-6" />
              <span>My Notebook</span>
            </div>
            <span className="text-[10px] uppercase tracking-wider text-muted font-semibold">
              Personal Knowledge Cockpit
            </span>
          </Link>

          {/* Navigation Links */}
          <nav className="flex flex-col gap-1.5" aria-label="Menu điều hướng">
            {navItems.map((item) => {
              const Icon = item.icon;
              const isActive = pathname.startsWith(item.href);
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  className={`flex items-center gap-3.5 px-3 py-2 rounded-lg text-xs font-semibold transition-all border ${
                    isActive
                      ? "bg-white text-ink border-line shadow-sm"
                      : "text-muted hover:text-ink hover:bg-white/40 border-transparent"
                  }`}
                >
                  <Icon className={`h-4.5 w-4.5 shrink-0 ${isActive ? "text-accent" : "text-muted"}`} />
                  <span>{item.label}</span>
                </Link>
              );
            })}
          </nav>
        </div>

        {/* Privacy Indicator in Sidebar Footer */}
        <div className="mt-auto pt-6 border-t border-line/60">
          <PrivacyIndicator />
        </div>
      </aside>

      {/* Main Content Area */}
      <div className="flex flex-col min-h-screen bg-[#f7f7f4]">
        {/* Top Header */}
        <header className="px-6 py-4 border-b border-line bg-white flex items-center justify-between sticky top-0 z-20 shadow-sm">
          <div>
            <h1 className="text-base font-bold text-ink">{getPageTitle()}</h1>
            <p className="text-[10px] text-muted font-semibold uppercase mt-0.5 tracking-wider">
              {pathname}
            </p>
          </div>

          {/* API Health state */}
          <div className={`status-pill status-${health.state}`} role="status">
            <span className="status-dot animate-pulse" aria-hidden="true" />
            <span className="font-semibold text-xs text-ink">{healthStatusLabel(health.state)}</span>
          </div>
        </header>

        {/* Page children */}
        <main className="flex-1 p-6 overflow-y-auto">
          {children}
        </main>
      </div>
    </div>
  );
}
