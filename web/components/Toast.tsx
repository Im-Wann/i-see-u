"use client";

import { AlertCircle, CheckCircle2, Info, X } from "lucide-react";
import type { ToastMessage } from "@/lib/types";

interface ToastStackProps {
  toasts: ToastMessage[];
  onDismiss: (id: string) => void;
}

const TOAST_STYLES: Record<ToastMessage["type"], string> = {
  info: "border-border",
  success: "border-accent/40",
  warning: "border-warning/40",
  error: "border-danger/40",
};

export function ToastStack({ toasts, onDismiss }: ToastStackProps) {
  if (toasts.length === 0) return null;

  return (
    <div
      className="fixed right-4 bottom-4 z-50 flex w-full max-w-sm flex-col gap-2"
      aria-live="polite"
    >
      {toasts.map((toast) => {
        const Icon =
          toast.type === "success"
            ? CheckCircle2
            : toast.type === "error" || toast.type === "warning"
              ? AlertCircle
              : Info;
        const iconColor =
          toast.type === "success"
            ? "text-accent-bright"
            : toast.type === "error"
              ? "text-danger"
              : toast.type === "warning"
                ? "text-warning"
                : "text-accent-bright";

        return (
          <div
            key={toast.id}
            className={`navy-card flex items-start gap-2.5 rounded-xl p-3.5 text-sm text-fg ${TOAST_STYLES[toast.type]}`}
          >
            <Icon className={`mt-0.5 h-4 w-4 shrink-0 ${iconColor}`} aria-hidden="true" />
            <p className="flex-1 leading-snug">{toast.title}</p>
            <button
              type="button"
              onClick={() => onDismiss(toast.id)}
              aria-label="Tutup notifikasi"
              className="inline-flex h-7 w-7 shrink-0 items-center justify-center rounded-md text-muted transition hover:bg-surface-2 hover:text-fg"
            >
              <X className="h-4 w-4" aria-hidden="true" />
            </button>
          </div>
        );
      })}
    </div>
  );
}
