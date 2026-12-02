"use client";

import { CheckCircle2, XCircle } from "lucide-react";
import { formatFrameCount } from "@/lib/format";
import type { ScanStatus } from "@/lib/types";

interface ScanProgressProps {
  status: ScanStatus;
  incidentCount: number;
  onCancel: () => void;
}

export function ScanProgress({ status, incidentCount, onCancel }: ScanProgressProps) {
  if (status.state === "idle") {
    return null;
  }

  const pct = status.state === "done"
    ? 100
    : Math.min(100, Math.max(0, Math.round(status.progress * 100)));
  const isRunning = status.state === "running";
  const isDone = status.state === "done";
  const isCancelled = status.state === "cancelled";

  return (
    <div className="navy-card mt-4 rounded-xl p-4">
      <div className="mb-2.5 flex items-center justify-between gap-2">
        <span className="text-sm font-semibold text-fg">
          {isRunning && "Pemrosesan Video"}
          {isDone && "Pemrosesan Selesai"}
          {isCancelled && "Pemrosesan Dibatalkan"}
          {status.state === "error" && "Pemrosesan Gagal"}
        </span>

        <span className="font-mono text-sm font-semibold text-accent-bright">
          {pct}%
        </span>
      </div>

      <div className="h-2.5 w-full overflow-hidden rounded-full bg-[#1C2E4A]">
        <div
          className={`h-full rounded-full transition-all duration-200 ease-out ${
            status.state === "error"
              ? "bg-danger"
              : "bg-gradient-to-r from-[#059669] to-[#2EE69B] shadow-[0_0_12px_rgba(46,230,155,0.45)]"
          }`}
          style={{ width: `${pct}%` }}
        />
      </div>

      <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2 text-xs text-muted">
        <span className="font-mono">
          {formatFrameCount(status.processedFrames)} / {formatFrameCount(status.totalFrames)} frame diproses
          {typeof status.fps === "number" && status.fps > 0 ? ` • ${status.fps} FPS` : ""}
        </span>

        {isRunning && (
          <button
            type="button"
            onClick={onCancel}
            className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-danger/35 bg-danger/10 px-2.5 text-xs font-semibold text-danger transition hover:bg-danger/20"
          >
            <XCircle className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Batalkan</span>
          </button>
        )}

        {isDone && (
          <span className="inline-flex items-center gap-1.5 font-medium text-accent-bright">
            <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
            <span>{incidentCount} kejadian ditemukan</span>
          </span>
        )}
      </div>
    </div>
  );
}
