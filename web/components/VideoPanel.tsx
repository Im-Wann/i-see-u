"use client";

import { useRef, useState, type DragEvent, type RefObject } from "react";
import { FolderOpen, Play, Upload, Video } from "lucide-react";
import { formatDuration } from "@/lib/format";
import type { Incident, ScanStatus, VideoInfo } from "@/lib/types";
import { ScanProgress } from "./ScanProgress";

interface VideoPanelProps {
  videoRef: RefObject<HTMLVideoElement | null>;
  videoInfo: VideoInfo | null;
  pathInput: string;
  onPathInputChange: (val: string) => void;
  fps: number;
  onFpsChange: (val: number) => void;
  conf: number;
  onConfChange: (val: number) => void;
  pickingFile: boolean;
  status: ScanStatus;
  incidents: Incident[];
  onPickFromDialog: () => void;
  onLoadPath: () => void;
  onPreviewDroppedFile: (file: File) => void;
  onStartScan: () => void;
  onCancelScan: () => void;
  onInspectIncident: (incident: Incident) => void;
}

export function VideoPanel({
  videoRef,
  videoInfo,
  pathInput,
  onPathInputChange,
  fps,
  onFpsChange,
  conf,
  onConfChange,
  pickingFile,
  status,
  incidents,
  onPickFromDialog,
  onLoadPath,
  onPreviewDroppedFile,
  onStartScan,
  onCancelScan,
  onInspectIncident,
}: VideoPanelProps) {
  const [dragging, setDragging] = useState(false);
  const [loadedDuration, setLoadedDuration] = useState<number>(0);
  const fallbackInputRef = useRef<HTMLInputElement | null>(null);

  const isRunning = status.state === "running";
  const effectiveDuration = videoInfo?.durationSec || loadedDuration || 0;

  const handleDrop = (event: DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    setDragging(false);
    const file = event.dataTransfer.files?.[0];
    if (file) {
      onPreviewDroppedFile(file);
    }
  };

  return (
    <section className="navy-card rounded-2xl p-5 lg:sticky lg:top-5">
      <div className="mb-3 flex items-center justify-between gap-2">
        <h2 className="text-base font-semibold text-fg">Pemutar & Sumber Rekaman</h2>
        {videoInfo && (
          <span className="font-mono text-xs text-muted">
            {effectiveDuration > 0 ? formatDuration(effectiveDuration) : "--:--"}
            {videoInfo.width > 0 && videoInfo.height > 0
              ? ` • ${videoInfo.width}×${videoInfo.height}`
              : ""}
          </span>
        )}
      </div>

      {/* Video Player */}
      <div className="relative aspect-video w-full overflow-hidden rounded-xl border border-border bg-black">
        {videoInfo?.previewUrl ? (
          <video
            ref={videoRef}
            src={videoInfo.previewUrl}
            controls
            onLoadedMetadata={(e) => {
              const dur = e.currentTarget.duration;
              if (Number.isFinite(dur) && dur > 0) {
                setLoadedDuration(dur);
              }
            }}
            className="h-full w-full object-contain"
          >
            Browser Anda tidak mendukung pemutar video HTML5.
          </video>
        ) : (
          <div className="flex h-full flex-col items-center justify-center gap-2.5 px-4 text-center text-muted">
            <div className="flex h-12 w-12 items-center justify-center rounded-xl border border-accent/25 bg-[#0B3B2E] text-accent-bright">
              <Video className="h-6 w-6" aria-hidden="true" />
            </div>
            <p className="text-sm font-medium text-fg">Pilih rekaman CCTV untuk mulai</p>
            <p className="max-w-sm text-xs text-muted">
              Video diputar langsung dari penyimpanan lokal tanpa perlu di-upload.
            </p>
          </div>
        )}
      </div>

      {/* Timeline Marker */}
      <div className="mt-3.5">
        <div className="mb-1.5 flex items-center justify-between text-[11px] text-muted">
          <span>Timeline Kejadian</span>
          <span className="font-mono text-accent-bright">{incidents.length} titik</span>
        </div>
        <div
          className="relative h-2 w-full rounded-full bg-[#1C2E4A]"
          aria-label="Timeline marker kejadian"
        >
          {effectiveDuration > 0 &&
            incidents.map((inc) => {
              const ratio = Math.min(100, Math.max(0, (inc.timestampSec / effectiveDuration) * 100));
              return (
                <button
                  key={inc.id}
                  type="button"
                  onClick={() => onInspectIncident(inc)}
                  title={`${inc.timestamp} — ${inc.eventLabel} (klik: -5 detik)`}
                  aria-label={`Lompat ke ${inc.timestamp} - ${inc.eventLabel}`}
                  style={{ left: `${ratio}%` }}
                  className="group absolute top-1/2 -translate-x-1/2 -translate-y-1/2 p-2"
                >
                  <span className="block h-3 w-3 rounded-full bg-accent-bright ring-2 ring-[#0D1829] transition-transform group-hover:scale-125" />
                </button>
              );
            })}
        </div>
      </div>

      {/* Picker / Path Input */}
      <div
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={handleDrop}
        className={`mt-4 rounded-xl border border-dashed p-3.5 transition ${
          dragging
            ? "border-accent-bright bg-accent/10"
            : "border-border bg-[#091221]/60 hover:border-accent/60"
        }`}
      >
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={onPickFromDialog}
            disabled={pickingFile || isRunning}
            className="inline-flex h-9 flex-1 items-center justify-center gap-2 rounded-lg bg-interactive px-3 text-sm font-semibold text-fg transition hover:bg-interactive-hover disabled:cursor-not-allowed disabled:opacity-50"
          >
            <FolderOpen className="h-4 w-4 shrink-0 text-accent-bright" aria-hidden="true" />
            <span>{pickingFile ? "Membuka Dialog…" : "Pilih Video dari Komputer"}</span>
          </button>

          <button
            type="button"
            onClick={() => fallbackInputRef.current?.click()}
            disabled={isRunning}
            title="Pratinjau cepat via drag & drop atau file picker browser"
            className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-border bg-surface px-3 text-xs font-medium text-muted transition hover:bg-surface-2 hover:text-fg disabled:cursor-not-allowed disabled:opacity-50"
          >
            <Upload className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Pratinjau</span>
          </button>
          <input
            ref={fallbackInputRef}
            type="file"
            accept="video/*"
            className="hidden"
            onChange={(e) => {
              const file = e.target.files?.[0];
              if (file) onPreviewDroppedFile(file);
            }}
          />
        </div>

        <form
          className="mt-2.5 flex items-center gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            onLoadPath();
          }}
        >
          <input
            type="text"
            value={pathInput}
            onChange={(e) => onPathInputChange(e.target.value)}
            placeholder="Atau tempel path lokal, mis. C:\CCTV\parkir.mp4"
            aria-label="Path berkas video lokal"
            className="h-9 min-w-0 flex-1 rounded-lg border border-border bg-surface-2 px-3 font-mono text-xs text-fg placeholder:text-muted"
          />
          <button
            type="submit"
            disabled={isRunning}
            className="inline-flex h-9 shrink-0 items-center rounded-lg border border-border bg-interactive px-3 text-xs font-semibold text-fg transition hover:bg-interactive-hover disabled:cursor-not-allowed disabled:opacity-50"
          >
            Muat
          </button>
        </form>
      </div>

      {/* Scan Parameters */}
      <div className="mt-4 grid grid-cols-2 gap-3">
        <label className="block">
          <span className="mb-1 block text-xs font-medium text-muted">Sampling FPS</span>
          <input
            type="number"
            min={1}
            max={30}
            step={1}
            value={fps}
            disabled={isRunning}
            onChange={(e) => onFpsChange(Math.max(1, Math.min(30, Number(e.target.value) || 3)))}
            className="h-9 w-full rounded-lg border border-border bg-surface-2 px-3 font-mono text-sm text-fg disabled:opacity-50"
          />
        </label>

        <label className="block">
          <span className="mb-1 block text-xs font-medium text-muted">Confidence YOLO</span>
          <input
            type="number"
            min={0.1}
            max={0.95}
            step={0.05}
            value={conf}
            disabled={isRunning}
            onChange={(e) =>
              onConfChange(Math.max(0.1, Math.min(0.95, Number(e.target.value) || 0.25)))
            }
            className="h-9 w-full rounded-lg border border-border bg-surface-2 px-3 font-mono text-sm text-fg disabled:opacity-50"
          />
        </label>
      </div>

      <button
        type="button"
        onClick={onStartScan}
        disabled={isRunning || (!videoInfo?.videoPath && !pathInput.trim())}
        className="btn-emerald mt-4 inline-flex h-12 w-full items-center justify-center gap-2 rounded-xl px-4 text-sm font-semibold text-white transition disabled:cursor-not-allowed disabled:opacity-50"
      >
        <Play className="h-4 w-4" aria-hidden="true" />
        <span>{isRunning ? "Sedang Menganalisis…" : "Mulai Analisis Video"}</span>
      </button>

      <ScanProgress
        status={status}
        incidentCount={incidents.length}
        onCancel={onCancelScan}
      />
    </section>
  );
}
