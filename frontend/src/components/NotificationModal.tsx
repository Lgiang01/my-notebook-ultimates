"use client";

import React from "react";
import { CheckCircle2, AlertCircle, X } from "lucide-react";

export type NotificationType = "success" | "error";

export type NotificationState = {
  isOpen: boolean;
  type: NotificationType;
  title: string;
  message: string;
  details?: string;
  onConfirm?: () => void;
};

interface NotificationModalProps {
  notification: NotificationState;
  onClose: () => void;
}

export function NotificationModal({ notification, onClose }: NotificationModalProps) {
  if (!notification.isOpen) return null;

  const isSuccess = notification.type === "success";

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/40 backdrop-blur-xs animate-in fade-in duration-200">
      <div
        className={`w-full max-w-md bg-white rounded-xl shadow-xl border overflow-hidden transform transition-all animate-in zoom-in-95 duration-200 ${
          isSuccess ? "border-emerald-200" : "border-rose-200"
        }`}
      >
        {/* Top Accent Line */}
        <div
          className={`h-1.5 w-full ${
            isSuccess ? "bg-gradient-to-r from-emerald-500 to-teal-500" : "bg-gradient-to-r from-rose-500 to-red-500"
          }`}
        />

        <div className="p-5 space-y-4">
          <div className="flex items-start gap-3.5">
            <div
              className={`p-2.5 rounded-full shrink-0 ${
                isSuccess ? "bg-emerald-50 text-emerald-600" : "bg-rose-50 text-rose-600"
              }`}
            >
              {isSuccess ? <CheckCircle2 className="w-6 h-6" /> : <AlertCircle className="w-6 h-6" />}
            </div>

            <div className="flex-1 min-w-0 pt-0.5">
              <h3 className="text-sm font-bold text-gray-900 leading-tight">
                {notification.title}
              </h3>
              <p className="text-xs text-gray-600 mt-1 leading-relaxed whitespace-pre-wrap">
                {notification.message}
              </p>
              {notification.details && (
                <div className="mt-2.5 p-2 bg-gray-50 border border-gray-100 rounded text-[11px] font-mono text-gray-600 break-all max-h-28 overflow-y-auto">
                  {notification.details}
                </div>
              )}
            </div>

            <button
              onClick={onClose}
              className="text-gray-400 hover:text-gray-600 p-1 rounded-md transition-colors"
            >
              <X className="w-4 h-4" />
            </button>
          </div>

          <div className="flex justify-end gap-2 pt-2 border-t border-gray-100">
            <button
              onClick={() => {
                if (notification.onConfirm) notification.onConfirm();
                onClose();
              }}
              className={`px-4 py-2 text-xs font-semibold text-white rounded-lg shadow-xs transition-all ${
                isSuccess
                  ? "bg-emerald-600 hover:bg-emerald-700 active:bg-emerald-800"
                  : "bg-rose-600 hover:bg-rose-700 active:bg-rose-800"
              }`}
            >
              Đồng ý
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
