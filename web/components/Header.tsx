"use client";

import { Eye, Film } from "lucide-react";
import type { ScanStatus } from "@/lib/types";

interface HeaderProps {
  fileName: string | null;
  status: ScanStatus;
  backendOnline: boolean;
}

export function Header({ fileName, status, backendOnline }: HeaderProps) {
  const renderSystemPill = () => {
    if (!backendOnline) {
      return (
        <span className="inline-flex items-center gap-2 rounded-full border border-warning/35 bg-warning/15 px-3.5 py-1.5 text-xs font-semibold text-warning">
          <span className="h-2 w-2 rounded-full bg-warning" aria-hidden="true" />
          <span>Server Offline</span>
        </span>
      );
    }

    if (status.state === "running") {
      return (
        <span className="inline-flex items-center gap-2 rounded-full border border-accent/35 bg-[#0B3B2E] px-3.5 py-1.5 text-xs font-semibold text-accent-bright">
          <span className="h-2 w-2 animate-pulse rounded-full bg-accent-bright" aria-hidden="true" />
          <span>Sedang Memindai</span>
        </span>
      );
    }

    if (status.state === "error") {
      return (
        <span className="inline-flex items-center gap-2 rounded-full border border-danger/35 bg-danger/15 px-3.5 py-1.5 text-xs font-semibold text-danger">
          <span className="h-2 w-2 rounded-full bg-danger" aria-hidden="true" />
          <span>Terjadi Kesalahan</span>
        </span>
      );
    }

    return (
      <span className="inline-flex items-center gap-2 rounded-full border border-accent/30 bg-[#0B3B2E] px-3.5 py-1.5 text-xs font-semibold text-accent-bright">
        <span className="h-2 w-2 rounded-full bg-accent-bright" aria-hidden="true" />
        <span>Sistem Aktif</span>
      </span>
    );
  };

  return (
    <header className="w-full border-b border-border bg-[#081224]/90 backdrop-blur-md">
      <div className="flex w-full flex-wrap items-center justify-between gap-4 px-5 py-3.5 sm:px-6">
        <div className="flex items-center gap-3.5">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl border border-accent/30 bg-[#0B3B2E] text-accent-bright shadow-[0_0_20px_rgba(16,185,129,0.18)]">
            <Eye className="h-5 w-5" aria-hidden="true" />
          </div>
          <div>
            <h1 className="text-xl font-bold leading-tight text-fg">i-see-u</h1>
            <p className="text-xs text-muted">Sistem Penyaring Rekaman CCTV</p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          {fileName && (
            <div className="inline-flex max-w-[320px] items-center gap-2 rounded-lg border border-border bg-surface px-3 py-1.5 text-xs text-fg">
              <Film className="h-3.5 w-3.5 shrink-0 text-accent-bright" aria-hidden="true" />
              <span className="truncate font-mono" title={fileName}>
                {fileName}
              </span>
            </div>
          )}

          {renderSystemPill()}
        </div>
      </div>
    </header>
  );
}
