"use client";

import { CheckCircle2, ScanSearch } from "lucide-react";

interface EventBadgeProps {
  reviewed: boolean;
}

export function EventBadge({ reviewed }: EventBadgeProps) {
  if (reviewed) {
    return (
      <span className="inline-flex items-center gap-1.5 rounded-full border border-border bg-surface-2 px-2.5 py-1 text-xs font-medium text-muted">
        <CheckCircle2 className="h-3.5 w-3.5 shrink-0 text-accent-bright" aria-hidden="true" />
        <span>Ditinjau</span>
      </span>
    );
  }

  return (
    <span className="inline-flex items-center gap-1.5 rounded-full border border-accent/30 bg-[#0B3B2E] px-2.5 py-1 text-xs font-semibold text-accent-bright">
      <ScanSearch className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
      <span>Terdeteksi</span>
    </span>
  );
}
