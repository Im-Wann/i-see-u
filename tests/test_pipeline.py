import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import cv2
import numpy as np
import main
from reporter import IncidentReporter
import streamer
from tests.mock_data import MOCK_FRAME, MOCK_INCIDENT


class TestPipelineContract(unittest.TestCase):
    def test_mock_data_structure(self):
        self.assertEqual(MOCK_FRAME.shape, (720, 1280, 3))
        self.assertIn("timestamp", MOCK_INCIDENT)
        self.assertIn("event_type", MOCK_INCIDENT)
        self.assertEqual(MOCK_INCIDENT["event_type"], "THEFT_REMOVAL")


class TestCLIAndHelpers(unittest.TestCase):
    def test_build_parser_positional_and_defaults(self):
        parser = main.build_parser()
        args = parser.parse_args(["sample.mp4"])
        self.assertEqual(args.source, "sample.mp4")
        self.assertIsNone(args.video)
        self.assertIsNone(args.input_dir)
        self.assertIsNone(args.model)
        self.assertIsNone(args.output)
        self.assertEqual(args.conf, 0.25)
        self.assertEqual(args.fps, 3)

    def test_build_parser_legacy_and_short_flags(self):
        parser = main.build_parser()

        args_video = parser.parse_args(["--video", "cam01.mp4", "-o", "out_dir", "-m", "custom.pt"])
        self.assertIsNone(args_video.source)
        self.assertEqual(args_video.video, "cam01.mp4")
        self.assertEqual(args_video.output, "out_dir")
        self.assertEqual(args_video.model, "custom.pt")

        args_dir = parser.parse_args(["--input-dir", "./clips"])
        self.assertEqual(args_dir.input_dir, "./clips")

    def test_get_video_files_single_dir_and_missing(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            single_file = os.path.join(tmpdir, "b_clip.mp4")
            other_file = os.path.join(tmpdir, "a_clip.AVI")
            ignored_file = os.path.join(tmpdir, "notes.txt")
            for path in (single_file, other_file, ignored_file):
                with open(path, "wb") as f:
                    f.write(b"")

            self.assertEqual(main.get_video_files(single_file), [single_file])
            self.assertEqual(main.get_video_files(tmpdir), [other_file, single_file])
            self.assertEqual(main.get_video_files(os.path.join(tmpdir, "missing.mp4")), [])

    def test_resolve_model_path_explicit_local_and_cache(self):
        self.assertEqual(main.resolve_model_path("custom/model.pt"), "custom/model.pt")

        orig_cwd = os.getcwd()
        with tempfile.TemporaryDirectory() as cwd_dir, tempfile.TemporaryDirectory() as home_dir:
            try:
                os.chdir(cwd_dir)

                with patch("main.os.path.expanduser", return_value=home_dir):
                    cached_path = main.resolve_model_path(None)
                    expected_cache = os.path.join(home_dir, ".cache", "i-see-u", "yolov8n.pt")
                    self.assertEqual(cached_path, expected_cache)
                    self.assertTrue(os.path.isdir(os.path.dirname(expected_cache)))

                local_model = os.path.join(cwd_dir, "yolov8n.pt")
                with open(local_model, "wb") as f:
                    f.write(b"")
                self.assertEqual(main.resolve_model_path(None), "yolov8n.pt")
            finally:
                os.chdir(orig_cwd)

    def test_resolve_output_dir_explicit_and_downloads_default(self):
        self.assertEqual(main.resolve_output_dir("./custom_out"), "./custom_out")

        with tempfile.TemporaryDirectory() as home_dir:
            with patch("main.os.path.expanduser", return_value=home_dir):
                expected = os.path.join(home_dir, "Downloads", "hasil_scan")
                self.assertEqual(main.resolve_output_dir(None), expected)


class TestStandaloneHtmlReport(unittest.TestCase):
    def test_report_html_embeds_base64_and_keeps_csv_snapshot(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            reporter = IncidentReporter(output_dir=tmpdir, total_frames=1)
            snapshot_path = reporter.record_incident(MOCK_INCIDENT, MOCK_FRAME)
            reporter.finish_summary()

            self.assertTrue(os.path.isfile(snapshot_path))

            html_path = os.path.join(tmpdir, "report.html")
            self.assertTrue(os.path.isfile(html_path))
            with open(html_path, "r", encoding="utf-8") as f:
                html_content = f.read()
            self.assertIn("data:image/jpeg;base64,", html_content)

            csv_path = os.path.join(tmpdir, "incidents.csv")
            self.assertTrue(os.path.isfile(csv_path))
            with open(csv_path, "r", encoding="utf-8") as f:
                csv_content = f.read()
            self.assertIn("snapshots", csv_content)

    def test_report_html_autoloads_video_uri_and_keeps_manual_picker(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            video_path = os.path.join(tmpdir, "cctv parkir 01.mp4")
            with open(video_path, "wb") as f:
                f.write(b"")

            out_dir = os.path.join(tmpdir, "out")
            reporter = IncidentReporter(
                output_dir=out_dir,
                total_frames=1,
                video_sources=[video_path],
            )
            reporter.set_current_video(video_path)
            reporter.record_incident(MOCK_INCIDENT, MOCK_FRAME)
            reporter.finish_summary()

            html_path = os.path.join(out_dir, "report.html")
            with open(html_path, "r", encoding="utf-8") as f:
                html_content = f.read()

            expected_uri = Path(os.path.abspath(video_path)).as_uri()
            self.assertIn("cctv%20parkir%2001.mp4", expected_uri)
            self.assertIn(expected_uri, html_content)
            self.assertIn('id="videoFilePicker"', html_content)
            self.assertIn('id="videoStatus"', html_content)
            self.assertIn("data:image/jpeg;base64,", html_content)

    def test_report_html_indonesian_event_labels_and_five_second_preroll(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            reporter = IncidentReporter(output_dir=tmpdir, total_frames=3)
            reporter.record_incident(MOCK_INCIDENT, MOCK_FRAME)
            reporter.record_incident(
                {
                    "timestamp": "00:00:03",
                    "event_type": "LOITERING",
                    "target_object": "person",
                    "target_id": None,
                    "person_id": 5,
                    "bbox_highlight": [10, 20, 30, 40],
                },
                MOCK_FRAME,
            )
            reporter.record_incident(
                {
                    "timestamp": "00:01:38",
                    "event_type": "INTRUSION",
                    "target_object": "person",
                    "target_id": None,
                    "person_id": 8,
                    "bbox_highlight": [10, 20, 30, 40],
                },
                MOCK_FRAME,
            )
            reporter.finish_summary()

            with open(os.path.join(tmpdir, "report.html"), "r", encoding="utf-8") as f:
                html_content = f.read()

            self.assertIn("Indikasi Pencurian", html_content)
            self.assertIn("seekVideo(8040, this.dataset.videoUri)", html_content)
            self.assertIn("Mondar-Mandir Mencurigakan", html_content)
            self.assertIn("seekVideo(0, this.dataset.videoUri)", html_content)
            self.assertIn("Penyusupan Area Terlarang", html_content)
            self.assertIn("seekVideo(93, this.dataset.videoUri)", html_content)

            with open(os.path.join(tmpdir, "incidents.csv"), "r", encoding="utf-8") as f:
                csv_content = f.read()
            self.assertIn("THEFT_REMOVAL", csv_content)
            self.assertIn("LOITERING", csv_content)
            self.assertIn("INTRUSION", csv_content)


class TestUpdateCheckerAndSelfUpdate(unittest.TestCase):
    def test_parse_and_compare_versions(self):
        self.assertEqual(main._parse_version("v0.2.0"), (0, 2, 0))
        self.assertEqual(main._parse_version("0.1.10"), (0, 1, 10))
        self.assertEqual(main._parse_version("invalid"), ())

        self.assertTrue(main._is_newer_version("v0.2.0", "0.1.0"))
        self.assertTrue(main._is_newer_version("0.1.10", "0.1.2"))
        self.assertFalse(main._is_newer_version("1.0", "1.0.0"))
        self.assertFalse(main._is_newer_version("0.0.9", "0.1.0"))
        self.assertFalse(main._is_newer_version("invalid", "0.1.0"))

    def test_build_parser_update_flags(self):
        parser = main.build_parser()
        default_args = parser.parse_args([])
        self.assertFalse(default_args.update)
        self.assertFalse(default_args.no_update_check)

        update_args = parser.parse_args(["--update", "--no-update-check"])
        self.assertTrue(update_args.update)
        self.assertTrue(update_args.no_update_check)

    def test_check_for_update_caches_and_respects_env(self):
        release_payload = {
            "latest_version": "0.2.0",
            "release_url": "https://github.com/Im-Wann/i-see-u/releases/tag/v0.2.0",
        }

        with tempfile.TemporaryDirectory() as home_dir:
            with patch("main.os.path.expanduser", return_value=home_dir), patch(
                "main.fetch_latest_release", return_value=release_payload
            ) as mock_fetch:
                info = main.check_for_update(current_version="0.1.0")
                self.assertIsNotNone(info)
                self.assertEqual(info["latest_version"], "0.2.0")
                self.assertEqual(info["current_version"], "0.1.0")
                mock_fetch.assert_called_once()

                cache_file = os.path.join(home_dir, ".cache", "i-see-u", "update_check.json")
                self.assertTrue(os.path.isfile(cache_file))

                # Pemanggilan kedua harus memakai cache tanpa request baru
                cached_info = main.check_for_update(current_version="0.1.0")
                self.assertEqual(cached_info, info)
                mock_fetch.assert_called_once()

                # Versi sama dengan cache tidak memunculkan notifikasi
                self.assertIsNone(main.check_for_update(current_version="0.2.0"))

            with patch("main.os.path.expanduser", return_value=home_dir), patch.dict(
                os.environ, {"ISEEU_NO_UPDATE_CHECK": "1"}, clear=False
            ), patch("main.fetch_latest_release") as mock_fetch:
                self.assertIsNone(main.check_for_update(current_version="0.1.0"))
                mock_fetch.assert_not_called()

    def test_check_for_update_offline_silent_fail(self):
        with tempfile.TemporaryDirectory() as home_dir:
            with patch("main.os.path.expanduser", return_value=home_dir), patch(
                "main.fetch_latest_release", return_value=None
            ):
                self.assertIsNone(main.check_for_update(current_version="0.1.0"))

    def test_run_self_update_already_latest_and_upgrade(self):
        with tempfile.TemporaryDirectory() as home_dir:
            with patch("main._get_version", return_value="0.1.0"), patch(
                "main.fetch_latest_release",
                return_value={"latest_version": "0.1.0", "release_url": "https://example.com"},
            ), patch("main.subprocess.run") as mock_run:
                self.assertEqual(main.run_self_update(), 0)
                mock_run.assert_not_called()

            cache_dir = os.path.join(home_dir, ".cache", "i-see-u")
            os.makedirs(cache_dir, exist_ok=True)
            cache_file = os.path.join(cache_dir, "update_check.json")
            with open(cache_file, "w", encoding="utf-8") as f:
                json.dump({"status": "ok"}, f)

            with patch("main.os.path.expanduser", return_value=home_dir), patch(
                "main._get_version", return_value="0.1.0"
            ), patch(
                "main.fetch_latest_release",
                return_value={"latest_version": "0.2.0", "release_url": "https://example.com"},
            ), patch(
                "main.subprocess.run", return_value=SimpleNamespace(returncode=0)
            ) as mock_run:
                self.assertEqual(main.run_self_update(), 0)
                mock_run.assert_called_once_with(
                    [sys.executable, "-m", "pip", "install", "--upgrade", "git+https://github.com/Im-Wann/i-see-u.git"]
                )
                self.assertFalse(os.path.exists(cache_file))

            with patch("main._get_version", return_value="0.1.0"), patch(
                "main.fetch_latest_release",
                return_value={"latest_version": "0.2.0", "release_url": "https://example.com"},
            ), patch("main.subprocess.run", return_value=SimpleNamespace(returncode=1)):
                self.assertEqual(main.run_self_update(), 1)


class TestStreamerMotionGating(unittest.TestCase):
    def _run_synthetic_stream(self, frames: list[np.ndarray], fps: float = 30.0, sample_fps: int = 3):
        class FakeCap:
            def __init__(self):
                self._idx = 0

            def isOpened(self):
                return True

            def get(self, prop):
                if prop == cv2.CAP_PROP_FPS:
                    return fps
                return 0.0

            def read(self):
                if self._idx >= len(frames):
                    return False, None
                frame = frames[self._idx]
                self._idx += 1
                return True, frame

            def release(self):
                pass

        with patch("streamer.cv2.VideoCapture", return_value=FakeCap()):
            return list(streamer.stream_frames("synthetic.mp4", sample_fps=sample_fps))

    def test_static_gradual_and_cumulative_motion(self):
        # Frame 100x100 (= 10.000 piksel). 1% = 100 piksel, 0.5% = 50 piksel.
        base = np.zeros((100, 100, 3), dtype=np.uint8)

        # 1. Frame statis: hanya frame pertama (idx=0) yang has_motion=True
        static_frames = [base.copy() for _ in range(31)]
        static_out = self._run_synthetic_stream(static_frames, fps=30.0, sample_fps=3)
        self.assertEqual([item[0] for item in static_out], [0, 10, 20, 30])
        self.assertEqual([item[3] for item in static_out], [True, False, False, False])

        # 2. Gerakan bertahap antar 10 frame mentah (tiap frame berubah 10 piksel = 0.1%,
        #    sehingga antar frame tersampel berubah 100 piksel = 1.0% >= 0.5%)
        gradual_frames = []
        for i in range(21):
            f = base.copy()
            if i > 0:
                cols = min(10, i)
                rows = (i * 10) // 10
                f[:rows, :10] = 255
            gradual_frames.append(f)
        gradual_out = self._run_synthetic_stream(gradual_frames, fps=30.0, sample_fps=3)
        self.assertTrue(gradual_out[0][3])
        self.assertTrue(gradual_out[1][3])  # idx=10: 100 piksel berubah dibanding idx=0
        self.assertTrue(gradual_out[2][3])  # idx=20: 100 piksel baru dibanding idx=10

        # 3. Gerakan lambat kumulatif antar beberapa frame tersampel:
        #    idx=0: 0 piksel; idx=10: 30 piksel (0.3% < 0.5% -> False, baseline tetap idx=0);
        #    idx=20: 60 piksel (0.6% >= 0.5% -> True karena baseline tidak di-reset pada idx=10)
        cumulative_frames = [base.copy() for _ in range(21)]
        cumulative_frames[10][:3, :10] = 255
        cumulative_frames[20][:6, :10] = 255
        cumulative_out = self._run_synthetic_stream(cumulative_frames, fps=30.0, sample_fps=3)
        self.assertEqual([item[3] for item in cumulative_out], [True, False, True])


if __name__ == "__main__":
    unittest.main()
