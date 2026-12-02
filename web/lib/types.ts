export type RawEventType = "THEFT_REMOVAL" | "LOITERING" | "INTRUSION";

export type EventSeverity = "danger" | "warning" | "info";

export interface Incident {
  id: string;
  timestamp: string;
  timestampSec: number;
  eventType: RawEventType | string;
  eventLabel: string;
  severity: EventSeverity;
  targetObject: string;
  targetId: number | null;
  personId: number | null;
  snapshotUrl: string;
}

export interface ScanStatus {
  jobId: string;
  state: "idle" | "running" | "done" | "error" | "cancelled";
  progress: number;
  processedFrames: number;
  totalFrames: number;
  fps?: number;
  error?: string | null;
}

export interface VideoInfo {
  videoPath: string | null;
  fileName: string;
  durationSec: number;
  width: number;
  height: number;
  fps: number;
  previewUrl: string;
  isLocalPreviewOnly: boolean;
}

export interface ToastMessage {
  id: string;
  title: string;
  type: "info" | "warning" | "error" | "success";
}
