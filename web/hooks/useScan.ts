"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import {
  cancelScan,
  checkHealth,
  fetchVideoInfo,
  openScanEventStream,
  pickLocalFile,
  startScan,
} from "@/lib/api";
import type { Incident, ScanStatus, ToastMessage, VideoInfo } from "@/lib/types";

const IDLE_STATUS: ScanStatus = {
  jobId: "",
  state: "idle",
  progress: 0,
  processedFrames: 0,
  totalFrames: 0,
  fps: 0,
  error: null,
};

export function useScan() {
  const [backendOnline, setBackendOnline] = useState<boolean>(true);
  const [pickingFile, setPickingFile] = useState<boolean>(false);
  const [videoInfo, setVideoInfo] = useState<VideoInfo | null>(null);
  const [pathInput, setPathInput] = useState<string>("");
  const [fps, setFps] = useState<number>(3);
  const [conf, setConf] = useState<number>(0.25);
  const [status, setStatus] = useState<ScanStatus>(IDLE_STATUS);
  const [incidents, setIncidents] = useState<Incident[]>([]);
  const [reviewedIds, setReviewedIds] = useState<Set<string>>(() => new Set());
  const [toasts, setToasts] = useState<ToastMessage[]>([]);

  const eventSourceRef = useRef<EventSource | null>(null);
  const objectUrlRef = useRef<string | null>(null);

  const pushToast = useCallback((title: string, type: ToastMessage["type"] = "info") => {
    const id = `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
    setToasts((prev) => [...prev, { id, title, type }]);
    window.setTimeout(() => {
      setToasts((prev) => prev.filter((item) => item.id !== id));
    }, 4000);
  }, []);

  const dismissToast = useCallback((id: string) => {
    setToasts((prev) => prev.filter((item) => item.id !== id));
  }, []);

  const markIncidentReviewed = useCallback((incidentId: string) => {
    setReviewedIds((prev) => {
      if (prev.has(incidentId)) return prev;
      const next = new Set(prev);
      next.add(incidentId);
      return next;
    });
  }, []);

  const refreshHealth = useCallback(async () => {
    const ok = await checkHealth();
    setBackendOnline(ok);
    return ok;
  }, []);

  useEffect(() => {
    void refreshHealth();
    const timer = window.setInterval(() => {
      void refreshHealth();
    }, 10000);

    return () => {
      window.clearInterval(timer);
      eventSourceRef.current?.close();
      if (objectUrlRef.current) {
        URL.revokeObjectURL(objectUrlRef.current);
      }
    };
  }, [refreshHealth]);

  const resetResults = useCallback(() => {
    eventSourceRef.current?.close();
    eventSourceRef.current = null;
    setIncidents([]);
    setReviewedIds(new Set());
    setStatus(IDLE_STATUS);
  }, []);

  const applySelectedVideo = useCallback(
    (info: VideoInfo) => {
      if (objectUrlRef.current && objectUrlRef.current !== info.previewUrl) {
        URL.revokeObjectURL(objectUrlRef.current);
        objectUrlRef.current = null;
      }
      setVideoInfo(info);
      if (info.videoPath) {
        setPathInput(info.videoPath);
      }
      resetResults();
    },
    [resetResults],
  );

  const handlePickFromDialog = useCallback(async () => {
    setPickingFile(true);
    try {
      const selected = await pickLocalFile();
      setBackendOnline(true);
      if (selected) {
        applySelectedVideo(selected);
      }
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Gagal memilih berkas video.";
      if (msg.toLowerCase().includes("failed to fetch")) {
        setBackendOnline(false);
      }
      pushToast(msg, "error");
    } finally {
      setPickingFile(false);
    }
  }, [applySelectedVideo, pushToast]);

  const handleLoadPath = useCallback(
    async (rawPath?: string) => {
      const target = (rawPath ?? pathInput).trim();
      if (!target) {
        pushToast("Masukkan path berkas video lokal terlebih dahulu.", "warning");
        return;
      }
      try {
        const info = await fetchVideoInfo(target);
        setBackendOnline(true);
        applySelectedVideo(info);
      } catch (err) {
        const msg = err instanceof Error ? err.message : "Path video tidak dapat dimuat.";
        if (msg.toLowerCase().includes("failed to fetch")) {
          setBackendOnline(false);
        }
        pushToast(msg, "error");
      }
    },
    [applySelectedVideo, pathInput, pushToast],
  );

  const handlePreviewDroppedFile = useCallback(
    (file: File) => {
      if (objectUrlRef.current) {
        URL.revokeObjectURL(objectUrlRef.current);
      }
      const url = URL.createObjectURL(file);
      objectUrlRef.current = url;
      setVideoInfo({
        videoPath: null,
        fileName: file.name,
        durationSec: 0,
        width: 0,
        height: 0,
        fps: 0,
        previewUrl: url,
        isLocalPreviewOnly: true,
      });
      resetResults();
      pushToast(
        "Video dimuat untuk pratinjau. Untuk mulai menganalisis, pilih berkas via 'Pilih Video dari Komputer' atau isi path lokal.",
        "info",
      );
    },
    [pushToast, resetResults],
  );

  const handleStartScan = useCallback(async () => {
    const targetPath = videoInfo?.videoPath || pathInput.trim();
    if (!targetPath) {
      pushToast("Pilih video dari komputer atau masukkan path lokal sebelum menganalisis.", "warning");
      return;
    }

    eventSourceRef.current?.close();
    setIncidents([]);
    setReviewedIds(new Set());
    setStatus({
      jobId: "",
      state: "running",
      progress: 0,
      processedFrames: 0,
      totalFrames: 0,
      fps: 0,
      error: null,
    });

    try {
      const jobId = await startScan(targetPath, fps, conf);
      setBackendOnline(true);
      setStatus((prev) => ({ ...prev, jobId }));

      const seenIds = new Set<string>();
      const source = openScanEventStream(jobId, {
        onStatus: (nextStatus) => setStatus(nextStatus),
        onIncident: (inc) => {
          if (seenIds.has(inc.id)) return;
          seenIds.add(inc.id);
          setIncidents((prev) => [...prev, inc]);
        },
        onDone: (finalStatus) => {
          setStatus(finalStatus);
          if (finalStatus.state === "done") {
            pushToast("Analisis rekaman selesai.", "success");
          } else if (finalStatus.state === "cancelled") {
            pushToast("Analisis dibatalkan.", "info");
          }
        },
        onConnectionError: () => {
          setStatus((prev) => ({
            ...prev,
            state: "error",
            error: "Koneksi aliran pembaruan terputus dari server lokal.",
          }));
          void refreshHealth();
        },
      });
      eventSourceRef.current = source;
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Gagal memulai analisis.";
      if (msg.toLowerCase().includes("failed to fetch")) {
        setBackendOnline(false);
      }
      setStatus({ ...IDLE_STATUS, state: "error", error: msg });
      pushToast(msg, "error");
    }
  }, [conf, fps, pathInput, pushToast, refreshHealth, videoInfo?.videoPath]);

  const handleCancelScan = useCallback(async () => {
    if (!status.jobId) return;
    try {
      await cancelScan(status.jobId);
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Gagal membatalkan analisis.";
      pushToast(msg, "error");
    }
  }, [pushToast, status.jobId]);

  return {
    backendOnline,
    pickingFile,
    videoInfo,
    setVideoInfo,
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
  };
}
