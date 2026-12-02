import type { Incident, ScanStatus, VideoInfo } from "./types";

export function getApiBase(): string {
  if (typeof window === "undefined") {
    return "http://127.0.0.1:8000";
  }
  if (window.location.port === "8000") {
    return "";
  }
  return process.env.NEXT_PUBLIC_API_BASE ?? "http://127.0.0.1:8000";
}

interface PickFileResponse {
  cancelled: boolean;
  videoPath: string | null;
  fileName?: string;
  durationSec?: number;
  width?: number;
  height?: number;
  fps?: number;
}

interface VideoMetaResponse {
  videoPath: string;
  fileName: string;
  durationSec: number;
  width: number;
  height: number;
  fps: number;
}

async function parseErrorDetail(res: Response, fallback: string): Promise<string> {
  try {
    const body = (await res.json()) as { detail?: string };
    if (body?.detail) {
      return body.detail;
    }
  } catch {
    // ignore non-JSON body
  }
  return fallback;
}

export async function checkHealth(): Promise<boolean> {
  try {
    const res = await fetch(`${getApiBase()}/api/health`, { cache: "no-store" });
    return res.ok;
  } catch {
    return false;
  }
}

export function buildVideoStreamUrl(videoPath: string): string {
  const encoded = encodeURIComponent(videoPath);
  return `${getApiBase()}/api/video?path=${encoded}`;
}

export function buildSnapshotUrl(snapshotUrl: string): string {
  if (snapshotUrl.startsWith("http://") || snapshotUrl.startsWith("https://")) {
    return snapshotUrl;
  }
  return `${getApiBase()}${snapshotUrl}`;
}

export async function pickLocalFile(): Promise<VideoInfo | null> {
  const res = await fetch(`${getApiBase()}/api/pick-file`, { method: "POST" });
  if (!res.ok) {
    throw new Error(await parseErrorDetail(res, "Gagal membuka dialog pilih berkas."));
  }
  const data = (await res.json()) as PickFileResponse;
  if (data.cancelled || !data.videoPath) {
    return null;
  }
  return {
    videoPath: data.videoPath,
    fileName: data.fileName ?? "video.mp4",
    durationSec: data.durationSec ?? 0,
    width: data.width ?? 0,
    height: data.height ?? 0,
    fps: data.fps ?? 0,
    previewUrl: buildVideoStreamUrl(data.videoPath),
    isLocalPreviewOnly: false,
  };
}

export async function fetchVideoInfo(videoPath: string): Promise<VideoInfo> {
  const res = await fetch(`${getApiBase()}/api/video-info`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ videoPath }),
  });
  if (!res.ok) {
    throw new Error(await parseErrorDetail(res, "Path video tidak valid atau tidak ditemukan."));
  }
  const data = (await res.json()) as VideoMetaResponse;
  return {
    videoPath: data.videoPath,
    fileName: data.fileName,
    durationSec: data.durationSec,
    width: data.width,
    height: data.height,
    fps: data.fps,
    previewUrl: buildVideoStreamUrl(data.videoPath),
    isLocalPreviewOnly: false,
  };
}

export async function startScan(videoPath: string, fps: number, conf: number): Promise<string> {
  const res = await fetch(`${getApiBase()}/api/scan`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ videoPath, fps, conf }),
  });
  if (!res.ok) {
    throw new Error(await parseErrorDetail(res, "Gagal memulai pemindaian."));
  }
  const data = (await res.json()) as { jobId: string };
  return data.jobId;
}

export async function cancelScan(jobId: string): Promise<void> {
  const res = await fetch(`${getApiBase()}/api/scan/${jobId}`, { method: "DELETE" });
  if (!res.ok) {
    throw new Error(await parseErrorDetail(res, "Gagal membatalkan pemindaian."));
  }
}

export function openScanEventStream(
  jobId: string,
  handlers: {
    onStatus: (status: ScanStatus) => void;
    onIncident: (incident: Incident) => void;
    onDone: (status: ScanStatus) => void;
    onConnectionError: () => void;
  },
): EventSource {
  const source = new EventSource(`${getApiBase()}/api/scan/${jobId}/events`);
  let finished = false;

  source.addEventListener("status", (event) => {
    const parsed = JSON.parse((event as MessageEvent).data) as ScanStatus;
    handlers.onStatus(parsed);
  });

  source.addEventListener("incident", (event) => {
    const parsed = JSON.parse((event as MessageEvent).data) as Incident;
    handlers.onIncident(parsed);
  });

  source.addEventListener("done", (event) => {
    finished = true;
    const parsed = JSON.parse((event as MessageEvent).data) as ScanStatus;
    handlers.onDone(parsed);
    source.close();
  });

  source.onerror = () => {
    if (!finished) {
      handlers.onConnectionError();
    }
    source.close();
  };

  return source;
}
