"use client";

import { useEffect, useRef } from "react";
import { Download, Play, X } from "lucide-react";
import { buildSnapshotUrl } from "@/lib/api";
import type { Incident } from "@/lib/types";
import { EventBadge } from "./EventBadge";

interface SnapshotModalProps {
  incident: Incident | null;
  reviewed: boolean;
  onClose: () => void;
  onInspectIncident: (incident: Incident) => void;
}

export function SnapshotModal({
  incident,
  reviewed,
  onClose,
  onInspectIncident,
}: SnapshotModalProps) {
  const closeButtonRef = useRef<HTMLButtonElement | null>(null);

  useEffect(() => {
    if (!incident) return;
    closeButtonRef.current?.focus();

    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        onClose();
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [incident, onClose]);

  if (!incident) {
    return null;
  }

  const imageSrc = buildSnapshotUrl(incident.snapshotUrl);

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-bg/85 p-4 backdrop-blur-sm"
      role="dialog"
      aria-modal="true"
      aria-labelledby="snapshot-modal-title"
      onClick={onClose}
    >
      <div
        className="navy-card w-full max-w-3xl overflow-hidden rounded-2xl"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between border-b border-border px-5 py-4">
          <div className="flex flex-wrap items-center gap-3">
            <h2
              id="snapshot-modal-title"
              className="font-mono text-base font-semibold text-accent-bright"
            >
              {incident.timestamp}
            </h2>
            <span className="text-sm font-medium text-fg">{incident.eventLabel}</span>
            <EventBadge reviewed={reviewed} />
          </div>

          <button
            ref={closeButtonRef}
            type="button"
            onClick={onClose}
            aria-label="Tutup modal snapshot"
            className="inline-flex h-9 w-9 items-center justify-center rounded-lg text-muted transition hover:bg-surface-2 hover:text-fg"
          >
            <X className="h-5 w-5" aria-hidden="true" />
          </button>
        </div>

        <div className="bg-black p-3">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img
            src={imageSrc}
            alt={`Snapshot insiden pada ${incident.timestamp}`}
            className="mx-auto max-h-[65vh] w-auto rounded-lg object-contain"
          />
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-border px-5 py-4">
          <div className="text-sm text-muted">
            Objek:{" "}
            <span className="font-medium text-fg">
              {incident.targetObject}
              {incident.targetId !== null ? ` #${incident.targetId}` : ""}
            </span>{" "}
            • Pelaku:{" "}
            <span className="font-mono text-fg">
              {incident.personId !== null ? `Person #${incident.personId}` : "-"}
            </span>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <a
              href={imageSrc}
              download={`snapshot_${incident.timestamp.replaceAll(":", "_")}.jpg`}
              className="inline-flex h-9 items-center gap-2 rounded-lg bg-interactive px-4 text-sm font-semibold text-fg transition hover:bg-interactive-hover"
            >
              <Download className="h-4 w-4" aria-hidden="true" />
              <span>Unduh</span>
            </a>

            <button
              type="button"
              onClick={() => {
                onInspectIncident(incident);
                onClose();
              }}
              className="btn-emerald inline-flex h-9 items-center gap-2 rounded-lg px-4 text-sm font-semibold text-white transition"
            >
              <Play className="h-4 w-4" aria-hidden="true" />
              <span>Lompat ke video (-5 detik)</span>
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
