import argparse
from importlib import metadata
import json
import os
import re
import subprocess
import sys
import threading
import time
import urllib.request


DEFAULT_MODEL_NAME = "yolov8n.pt"
GITHUB_REPO = "Im-Wann/i-see-u"
GITHUB_REPO_URL = f"https://github.com/{GITHUB_REPO}.git"
GITHUB_LATEST_RELEASE_API = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
UPDATE_CHECK_TTL_OK = 24 * 60 * 60      # 24 jam untuk hasil cek sukses
UPDATE_CHECK_TTL_ERROR = 60 * 60        # 1 jam untuk hasil cek gagal / belum ada release


def _get_version() -> str:
    """Mengembalikan versi paket i-see-u yang terpasang."""
    try:
        return metadata.version("i-see-u")
    except metadata.PackageNotFoundError:
        return "0.1.0"


def _get_cache_dir() -> str:
    """Mengembalikan direktori cache ~/.cache/i-see-u dan membuatnya jika belum ada."""
    cache_dir = os.path.join(os.path.expanduser("~"), ".cache", "i-see-u")
    os.makedirs(cache_dir, exist_ok=True)
    return cache_dir


def resolve_model_path(model_arg: str | None) -> str:
    """Menentukan path bobot YOLO dengan fallback cache user ~/.cache/i-see-u."""
    if model_arg:
        return model_arg

    if os.path.isfile(DEFAULT_MODEL_NAME):
        return DEFAULT_MODEL_NAME

    return os.path.join(_get_cache_dir(), DEFAULT_MODEL_NAME)


def resolve_output_dir(output_arg: str | None) -> str:
    """Menentukan direktori output hasil scan dengan default ~/Downloads/hasil_scan."""
    if output_arg:
        return output_arg

    return os.path.join(os.path.expanduser("~"), "Downloads", "hasil_scan")


def _parse_version(version_str: str) -> tuple[int, ...]:
    """Mengurai string versi (mis. 'v0.2.0' atau '0.1.10') menjadi tuple integer."""
    if not isinstance(version_str, str):
        return ()

    cleaned = version_str.strip().lstrip("vV")
    if not cleaned:
        return ()

    parts = []
    for part in cleaned.split("."):
        match = re.match(r"(\d+)", part)
        if not match:
            return ()
        parts.append(int(match.group(1)))
    return tuple(parts)


def _is_newer_version(latest: str, current: str) -> bool:
    """Mengembalikan True jika versi latest lebih baru daripada current."""
    latest_tuple = _parse_version(latest)
    current_tuple = _parse_version(current)
    if not latest_tuple or not current_tuple:
        return False

    max_len = max(len(latest_tuple), len(current_tuple))
    latest_padded = latest_tuple + (0,) * (max_len - len(latest_tuple))
    current_padded = current_tuple + (0,) * (max_len - len(current_tuple))
    return latest_padded > current_padded


def fetch_latest_release(timeout: float = 2.0) -> dict | None:
    """Mengambil informasi rilis terbaru dari GitHub Releases API (silent fail saat offline)."""
    try:
        req = urllib.request.Request(
            GITHUB_LATEST_RELEASE_API,
            headers={
                "Accept": "application/vnd.github+json",
                "User-Agent": f"i-see-u/{_get_version()}",
            },
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))

        tag_name = str(data.get("tag_name") or "").strip().lstrip("vV")
        if not tag_name:
            return None

        release_url = str(data.get("html_url") or f"https://github.com/{GITHUB_REPO}/releases")
        return {"latest_version": tag_name, "release_url": release_url}
    except Exception:
        return None


def check_for_update(current_version: str | None = None, force: bool = False) -> dict | None:
    """Memeriksa pembaruan GitHub Releases dengan cache lokal 24 jam."""
    if not force and os.environ.get("ISEEU_NO_UPDATE_CHECK", "").strip().lower() in {"1", "true", "yes"}:
        return None

    current = current_version or _get_version()
    cache_path = os.path.join(_get_cache_dir(), "update_check.json")

    if not force and os.path.isfile(cache_path):
        try:
            with open(cache_path, "r", encoding="utf-8") as f:
                cached = json.load(f)
            checked_at = cached.get("checked_at")
            ttl = UPDATE_CHECK_TTL_OK if cached.get("status") == "ok" else UPDATE_CHECK_TTL_ERROR
            if isinstance(checked_at, (int, float)) and (time.time() - checked_at) < ttl:
                latest_version = cached.get("latest_version")
                release_url = cached.get("release_url")
                if latest_version and _is_newer_version(latest_version, current):
                    return {
                        "current_version": current,
                        "latest_version": latest_version,
                        "release_url": release_url,
                    }
                return None
        except Exception:
            pass

    release = fetch_latest_release()
    cache_payload = {
        "checked_at": time.time(),
        "status": "ok" if release else "error",
        "latest_version": release["latest_version"] if release else None,
        "release_url": release["release_url"] if release else None,
    }
    try:
        with open(cache_path, "w", encoding="utf-8") as f:
            json.dump(cache_payload, f)
    except OSError:
        pass

    if release and _is_newer_version(release["latest_version"], current):
        return {
            "current_version": current,
            "latest_version": release["latest_version"],
            "release_url": release["release_url"],
        }
    return None


def print_update_notice(update_info: dict | None) -> None:
    """Menampilkan pemberitahuan versi terbaru di terminal jika tersedia."""
    if not update_info:
        return

    print(
        f"\n[UPDATE] Versi baru i-see-u v{update_info['latest_version']} tersedia "
        f"(terpasang: v{update_info['current_version']}).\n"
        f"         Perbarui dengan : i-see-u --update\n"
        f"         Catatan rilis   : {update_info['release_url']}"
    )


def run_self_update() -> int:
    """Memperbarui instalasi i-see-u ke rilis terbaru dari GitHub."""
    current = _get_version()
    print(f"[INFO] Memeriksa versi terbaru i-see-u di GitHub (terpasang: v{current})...")

    release = fetch_latest_release(timeout=5.0)
    if release:
        latest = release["latest_version"]
        if not _is_newer_version(latest, current):
            print(f"[INFO] i-see-u sudah berada di versi terbaru (v{current}).")
            return 0
        print(f"[INFO] Memperbarui i-see-u dari v{current} ke v{latest}...")
    else:
        print(
            "[INFO] Belum ada rilis GitHub yang ditemukan atau gagal menghubungi GitHub Releases. "
            "Mencoba memperbarui langsung dari branch main..."
        )

    result = subprocess.run(
        [sys.executable, "-m", "pip", "install", "--upgrade", f"git+{GITHUB_REPO_URL}"]
    )
    if result.returncode == 0:
        try:
            cache_path = os.path.join(_get_cache_dir(), "update_check.json")
            if os.path.isfile(cache_path):
                os.remove(cache_path)
        except OSError:
            pass
        print("[INFO] Pembaruan selesai! Jalankan 'i-see-u --version' untuk memverifikasi versi terbaru.")
        return 0

    print(
        "[ERROR] Pembaruan otomatis gagal.\n"
        "Coba perbarui secara manual dengan:\n"
        f"  pip install --upgrade git+{GITHUB_REPO_URL}\n"
        "Atau jika diinstal via uv / pipx:\n"
        "  uv tool upgrade i-see-u\n"
        "  pipx upgrade i-see-u"
    )
    return result.returncode


def get_video_files(source_path: str) -> list[str]:
    """Mengembalikan daftar path file video jika source adalah direktori atau file tunggal."""
    if os.path.isfile(source_path):
        return [source_path]

    if os.path.isdir(source_path):
        supported_exts = {".mp4", ".avi", ".mkv", ".mov"}
        files = []
        for f in sorted(os.listdir(source_path)):
            ext = os.path.splitext(f)[1].lower()
            if ext in supported_exts:
                files.append(os.path.join(source_path, f))
        return files

    return []


def build_parser() -> argparse.ArgumentParser:
    """Membangun parser argumen CLI untuk i-see-u."""
    parser = argparse.ArgumentParser(
        prog="i-see-u",
        description="i-see-u (TheftTrace AI): CCTV Theft & Anomaly Event Indexer",
    )
    parser.add_argument(
        "source",
        nargs="?",
        default=None,
        help="Path ke berkas video CCTV atau folder rekaman",
    )
    parser.add_argument(
        "--video",
        type=str,
        help="(Legacy) Path ke berkas video CCTV tunggal",
    )
    parser.add_argument(
        "--input-dir",
        type=str,
        help="(Legacy) Path ke folder berisi segmen video CCTV",
    )
    parser.add_argument(
        "-m",
        "--model",
        type=str,
        default=None,
        help="Path bobot model YOLO (default: otomatis menggunakan cache ~/.cache/i-see-u/yolov8n.pt)",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=str,
        default=None,
        help="Direktori penyimpanan hasil output, snapshot, dan report.html (default: ~/Downloads/hasil_scan)",
    )
    parser.add_argument(
        "--conf",
        type=float,
        default=0.25,
        help="Confidence threshold deteksi YOLO",
    )
    parser.add_argument(
        "--fps",
        type=int,
        default=3,
        help="Target sampling FPS",
    )
    parser.add_argument(
        "--update",
        action="store_true",
        help="Perbarui i-see-u ke versi terbaru dari GitHub",
    )
    parser.add_argument(
        "--no-update-check",
        action="store_true",
        help="Nonaktifkan pengecekan pembaruan otomatis",
    )
    parser.add_argument(
        "-V",
        "--version",
        action="version",
        version=f"i-see-u {_get_version()}",
    )
    return parser


def main():
    parser = build_parser()
    args = parser.parse_args()

    if args.update:
        sys.exit(run_self_update())

    raw_source = args.source or args.video or args.input_dir
    if not raw_source:
        print(
            "[ERROR] Harap berikan path video atau folder rekaman:\n"
            "  i-see-u <video_atau_folder>\n"
            "  atau gunakan opsi legacy: --video <path> / --input-dir <path>"
        )
        sys.exit(1)

    video_files = get_video_files(raw_source)
    if not video_files:
        print(f"[ERROR] Berkas video tidak ditemukan pada: {raw_source}")
        sys.exit(1)

    model_path = resolve_model_path(args.model)
    output_dir = resolve_output_dir(args.output)

    update_state: dict[str, dict | None] = {"info": None}
    update_thread: threading.Thread | None = None
    if not args.no_update_check:
        def _bg_update_check():
            try:
                update_state["info"] = check_for_update()
            except Exception:
                pass

        update_thread = threading.Thread(target=_bg_update_check, daemon=True)
        update_thread.start()

    import cv2
    from streamer import stream_frames
    from tracker import ObjectTracker
    from rules import CrimeRuleEvaluator
    from reporter import IncidentReporter

    print("[INFO] Memulai TheftTrace AI (i-see-u)")
    print(f"[INFO] Target: {len(video_files)} berkas video")
    print(f"[INFO] Output direktori: {output_dir}")

    # Hitung total frames yang akan diproses (setelah downsampling FPS) untuk progress bar
    total_frames = 0
    for vf in video_files:
        cap = cv2.VideoCapture(vf)
        if cap.isOpened():
            fc = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 0
            fps = cap.get(cv2.CAP_PROP_FPS)
            if fps <= 0 or fps != fps:
                fps = 25.0
            step = max(1, round(fps / args.fps))
            total_frames += fc // step
            cap.release()

    try:
        tracker = ObjectTracker(model_path=model_path, conf_thresh=args.conf)
        evaluator = CrimeRuleEvaluator()
        reporter = IncidentReporter(
            output_dir=output_dir,
            total_frames=total_frames,
            video_sources=video_files,
        )

        for vf in video_files:
            print(f"\n[INFO] Memindai berkas: {os.path.basename(vf)}")
            reporter.set_current_video(vf)
            for frame_idx, timestamp_str, frame, has_motion in stream_frames(vf, sample_fps=args.fps):
                reporter.update_progress(frame_idx)

                # Cheap Motion Gating: Lewati jika tidak ada pergerakan piksel signifikan
                if not has_motion:
                    continue

                detections = tracker.update(frame)
                incidents = evaluator.evaluate(detections, timestamp_str)

                for inc in incidents:
                    reporter.record_incident(inc, frame)

        reporter.finish_summary()

        if update_thread is not None:
            update_thread.join(timeout=0.5)
            print_update_notice(update_state["info"])

    except KeyboardInterrupt:
        print("\n[INFO] Pemindaian dihentikan oleh pengguna (Ctrl+C). Menyimpan progress terakhir...")
        sys.exit(0)
    except Exception as e:
        print(f"\n[ERROR] Terjadi kesalahan sistem pada pipeline: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
