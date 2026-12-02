export function formatDuration(totalSeconds: number): string {
  if (!Number.isFinite(totalSeconds) || totalSeconds < 0) {
    return "00:00";
  }
  const rounded = Math.floor(totalSeconds);
  const hours = Math.floor(rounded / 3600);
  const minutes = Math.floor((rounded % 3600) / 60);
  const seconds = rounded % 60;

  if (hours > 0) {
    return `${String(hours).padStart(2, "0")}:${String(minutes).padStart(2, "0")}:${String(seconds).padStart(2, "0")}`;
  }
  return `${String(minutes).padStart(2, "0")}:${String(seconds).padStart(2, "0")}`;
}

export function formatFrameCount(count: number): string {
  return new Intl.NumberFormat("id-ID").format(Math.max(0, Math.round(count)));
}

export function computePreRollSec(timestampSec: number, preRollSeconds = 5): number {
  if (!Number.isFinite(timestampSec)) {
    return 0;
  }
  return Math.max(0, timestampSec - preRollSeconds);
}
