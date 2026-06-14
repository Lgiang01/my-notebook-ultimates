"use client";

import { useEffect, useState } from "react";
import { Shield, ShieldAlert, ShieldCheck, Globe, Wifi } from "lucide-react";
import { checkPrivacy, PrivacyCheckResult } from "@/lib/api/privacy";
import { getApiBaseUrl } from "@/lib/api/health";

export type PrivacyMode = "local" | "private-lan" | "external";

export function PrivacyIndicator() {
  const [mode, setMode] = useState<PrivacyMode>("local");
  const [checkResult, setCheckResult] = useState<PrivacyCheckResult>({
    status: "PASS",
    warnings: []
  });
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    // Determine provider mode from window or backend config mock
    // In local-first, the environment variable determines this.
    const fetchPrivacyData = async () => {
      setLoading(true);
      const result = await checkPrivacy();
      setCheckResult(result);
      
      // Simulating loading the actual active mode from a backend configuration
      try {
        const response = await fetch(`${getApiBaseUrl()}/api/config`);
        if (response.ok) {
          const config = await response.json();
          if (config.provider_mode) {
            setMode(config.provider_mode);
          }
        }
      } catch (err) {
        // Fallback to default local mode
      } finally {
        setLoading(false);
      }
    };

    fetchPrivacyData();
  }, []);

  const getModeDetails = (currentMode: PrivacyMode) => {
    switch (currentMode) {
      case "local":
        return {
          label: "Chỉ chạy Local",
          description: "Mô hình và dữ liệu chạy hoàn toàn trên máy của bạn.",
          icon: ShieldCheck,
          variantClass: "bg-accent-soft text-accent border-accent/20",
          dotClass: "bg-accent"
        };
      case "private-lan":
        return {
          label: "Mạng LAN nội bộ",
          description: "Ứng dụng mở cho các thiết bị cùng mạng LAN có password.",
          icon: Wifi,
          variantClass: "bg-warn-soft text-warn border-warn/20",
          dotClass: "bg-warn"
        };
      case "external":
        return {
          label: "External Cloud AI (Đã vô hiệu hóa)",
          description: "Dữ liệu có thể được gửi ra ngoài cho các bên thứ ba (OpenAI, Anthropic...). Chế độ này hiện đã bị vô hiệu hóa hoàn toàn bởi chính sách bảo mật cục bộ (100% Local AI).",
          icon: Globe,
          variantClass: "bg-danger-soft text-danger border-danger/20 opacity-60",
          dotClass: "bg-danger"
        };
    }
  };

  const details = getModeDetails(mode);
  const Icon = details.icon;

  return (
    <div className={`p-4 rounded-lg border bg-panel shadow-sm flex flex-col gap-3`}>
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Icon className="h-5 w-5" />
          <span className="font-semibold text-sm">{details.label}</span>
        </div>
        <div className="flex items-center gap-1.5 text-xs font-medium">
          <span className={`h-2.5 w-2.5 rounded-full ${details.dotClass} animate-pulse`} />
          {mode.toUpperCase()} MODE
        </div>
      </div>
      
      <p className="text-xs text-muted-foreground leading-relaxed">
        {details.description}
      </p>

      {checkResult.status !== "PASS" && (
        <div className="mt-2 p-2.5 rounded border border-danger/20 bg-danger-soft/30 text-xs text-danger flex items-start gap-2">
          <ShieldAlert className="h-4 w-4 shrink-0 mt-0.5" />
          <div>
            <div className="font-semibold">Cảnh báo bảo mật:</div>
            <ul className="list-disc list-inside mt-1 space-y-1">
              {checkResult.warnings.map((warning, i) => (
                <li key={i}>{warning}</li>
              ))}
            </ul>
          </div>
        </div>
      )}

      <div className="text-[10px] text-muted text-right">
        Data integrity engine: {checkResult.status === "PASS" ? "SECURE" : "WARNING"}
      </div>
    </div>
  );
}
