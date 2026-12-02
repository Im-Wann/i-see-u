"use client";

import { useCallback, useRef, useState } from "react";
import { AlertTriangle, RefreshCw, WifiOff } from "lucide-react";
import { Header } from "@/components/Header";
import { IncidentTable } from "@/components/IncidentTable";
import { SnapshotModal } from "@/components/SnapshotModal";
import { ToastStack } from "@/components/Toast";
import { VideoPanel } from "@/components/VideoPanel";
import { useScan } from "@/hooks/useScan";
import { computePreRollSec } from "@/lib/format";
import type { Incident } from "@/lib/types";

export default function DashboardPage() {
  const {
    backendOnline,
    pickingFile,
    videoInfo,
    pathInput,
    setPathInput,
    fps,
    setFps,
    conf,
    setConf,
    status,
    incidents,
    reviewedIds,
    markIncidentReviewed,
    toasts,
    pushToast,
    dismissToast,
    refreshHealth,
    handlePickFromDialog,
    handleLoadPath,
    handlePreviewDroppedFile,
    handleStartScan,
    handleCancelScan,
  } = useScan();

  const videoRef = useRef<HTMLVideoElement | null>(null);
  const modalTriggerRef = useRef<HTMLElement | null>(null);
  const [selectedIncident, setSelectedIncident] = useState<Incident | null>(null);

  const seekToIncident = useCallback(
    (timestampSec: number) => {
      const player = videoRef.current;
      if (!player || !videoInfo?.previewUrl) {
        pushToast(
          "Video belum dimuat. Pilih berkas video terlebih dahulu untuk memutar bukti.",
          "warning",
        );
        return false;
      }

      const targetTime = computePreRollSec(timestampSec, 5);
      const applySeek = () => {
        player.currentTime = targetTime;
        void player.play().catch(() => {
          // Browser autoplay policy may require direct user interaction
        });
      };

      if (player.readyState >= 1) {
        applySeek();
      } else {
        const onLoaded = () => {
          player.removeEventListener("loadedmetadata", onLoaded);
          applySeek();
        };
        player.addEventListener("loadedmetadata", onLoaded);
      }
      return true;
    },
    [pushToast, videoInfo?.previewUrl],
  );

  const handleInspectIncident = useCallback(
    (incident: Incident) => {
      if (seekToIncident(incident.timestampSec)) {
        markIncidentReviewed(incident.id);
      }
    },
    [markIncidentReviewed, seekToIncident],
  );

  const handleCloseModal = useCallback(() => {
    setSelectedIncident(null);
    window.setTimeout(() => {
      modalTriggerRef.current?.focus();
    }, 0);
  }, []);

  return (
    <div className="flex min-h-screen w-full flex-col bg-bg text-fg">
      <Header
        fileName={videoInfo?.fileName ?? null}
        status={status}
        backendOnline={backendOnline}
      />

      <main className="w-full flex-1 px-5 py-5 sm:px-6">
        {!backendOnline && (
          <div
            role="alert"
            className="mb-5 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-warning/40 bg-warning/10 px-4 py-3 text-sm text-warning"
          >
            <div className="flex items-center gap-2.5">
              <WifiOff className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span>
                Tidak dapat terhubung ke server lokal (<span className="font-mono">127.0.0.1:8000</span>).
                Jalankan <span className="font-mono">python web_api.py</span> terlebih dahulu.
              </span>
            </div>
            <button
              type="button"
              onClick={() => void refreshHealth()}
              className="inline-flex h-9 items-center gap-1.5 rounded-lg bg-interactive px-3 text-xs font-semibold text-fg transition hover:bg-interactive-hover"
            >
              <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Coba Hubungkan</span>
            </button>
          </div>
        )}

        {status.state === "error" && status.error && (
          <div
            role="alert"
            className="mb-5 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-danger/40 bg-danger/10 px-4 py-3 text-sm text-danger"
          >
            <div className="flex items-center gap-2.5">
              <AlertTriangle className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span>{status.error}</span>
            </div>
            <button
              type="button"
              onClick={handleStartScan}
              className="inline-flex h-9 items-center gap-1.5 rounded-lg bg-danger px-3 text-xs font-semibold text-fg transition hover:bg-danger/90"
            >
              <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Coba Lagi</span>
            </button>
          </div>
        )}

        <div className="grid w-full grid-cols-1 items-start gap-5 lg:grid-cols-[minmax(460px,46%)_1fr]">
          <VideoPanel
            videoRef={videoRef}
            videoInfo={videoInfo}
            pathInput={pathInput}
            onPathInputChange={setPathInput}
            fps={fps}
            onFpsChange={setFps}
            conf={conf}
            onConfChange={setConf}
            pickingFile={pickingFile}
            status={status}
            incidents={incidents}
            onPickFromDialog={handlePickFromDialog}
            onLoadPath={() => void handleLoadPath()}
            onPreviewDroppedFile={handlePreviewDroppedFile}
            onStartScan={() => void handleStartScan()}
            onCancelScan={() => void handleCancelScan()}
            onInspectIncident={handleInspectIncident}
          />

          <IncidentTable
            incidents={incidents}
            reviewedIds={reviewedIds}
            status={status}
            onInspectIncident={handleInspectIncident}
            onSelectSnapshot={(inc, triggerEl) => {
              modalTriggerRef.current = triggerEl;
              markIncidentReviewed(inc.id);
              setSelectedIncident(inc);
            }}
          />
        </div>
      </main>

      <SnapshotModal
        incident={selectedIncident}
        reviewed={selectedIncident ? reviewedIds.has(selectedIncident.id) : false}
        onClose={handleCloseModal}
        onInspectIncident={handleInspectIncident}
      />

      <ToastStack toasts={toasts} onDismiss={dismissToast} />
    </div>
  );
}
