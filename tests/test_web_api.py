import os
import tempfile
import threading
import time
import unittest
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from tests.mock_data import MOCK_FRAME, MOCK_INCIDENT
import web_api


class TestWebApi(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(web_api.app)

    def test_health_check(self):
        res = self.client.get("/api/health")
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertEqual(body["status"], "ok")
        self.assertIn("version", body)

    def test_pick_file_cancelled_and_selected(self):
        with patch("web_api._open_file_dialog", return_value=""):
            res = self.client.post("/api/pick-file")
            self.assertEqual(res.status_code, 200)
            self.assertTrue(res.json()["cancelled"])
            self.assertIsNone(res.json()["videoPath"])

        with tempfile.TemporaryDirectory() as tmpdir:
            video_path = os.path.join(tmpdir, "sample.mp4")
            with open(video_path, "wb") as f:
                f.write(b"fake-mp4-bytes")

            fake_meta = {
                "videoPath": os.path.abspath(video_path),
                "fileName": "sample.mp4",
                "durationSec": 12.5,
                "width": 1280,
                "height": 720,
                "fps": 25.0,
            }
            with patch("web_api._open_file_dialog", return_value=video_path), patch(
                "web_api._probe_video_metadata", return_value=fake_meta
            ):
                res = self.client.post("/api/pick-file")
                self.assertEqual(res.status_code, 200)
                body = res.json()
                self.assertFalse(body["cancelled"])
                self.assertEqual(body["fileName"], "sample.mp4")
                self.assertEqual(body["durationSec"], 12.5)

    def test_video_info_validation_and_metadata(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            txt_path = os.path.join(tmpdir, "notes.txt")
            with open(txt_path, "w", encoding="utf-8") as f:
                f.write("not a video")

            res_bad_ext = self.client.post("/api/video-info", json={"videoPath": txt_path})
            self.assertEqual(res_bad_ext.status_code, 400)

            res_missing = self.client.post(
                "/api/video-info", json={"videoPath": os.path.join(tmpdir, "missing.mp4")}
            )
            self.assertEqual(res_missing.status_code, 404)

            video_path = os.path.join(tmpdir, "parkir.mp4")
            with open(video_path, "wb") as f:
                f.write(b"0123456789")

            fake_meta = {
                "videoPath": os.path.abspath(video_path),
                "fileName": "parkir.mp4",
                "durationSec": 5.0,
                "width": 640,
                "height": 360,
                "fps": 30.0,
            }
            with patch("web_api._probe_video_metadata", return_value=fake_meta):
                res_ok = self.client.post("/api/video-info", json={"videoPath": video_path})
                self.assertEqual(res_ok.status_code, 200)
                self.assertEqual(res_ok.json()["fileName"], "parkir.mp4")

    def test_video_streaming_full_range_and_invalid_ext(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            txt_path = os.path.join(tmpdir, "notes.txt")
            with open(txt_path, "w", encoding="utf-8") as f:
                f.write("hello")
            res_txt = self.client.get("/api/video", params={"path": txt_path})
            self.assertEqual(res_txt.status_code, 400)

            video_path = os.path.join(tmpdir, "clip.mp4")
            payload = b"0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
            with open(video_path, "wb") as f:
                f.write(payload)

            res_full = self.client.get("/api/video", params={"path": video_path})
            self.assertEqual(res_full.status_code, 200)
            self.assertEqual(res_full.content, payload)

            res_range = self.client.get(
                "/api/video",
                params={"path": video_path},
                headers={"Range": "bytes=0-9"},
            )
            self.assertEqual(res_range.status_code, 206)
            self.assertEqual(res_range.headers["content-range"], f"bytes 0-9/{len(payload)}")
            self.assertEqual(res_range.content, payload[:10])

    def test_scan_sse_and_snapshot_serving(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            snap_root = os.path.join(tmpdir, "snapshots")
            video_path = os.path.join(tmpdir, "cctv.mp4")
            with open(video_path, "wb") as f:
                f.write(b"fake-video")

            mock_cap = MagicMock()
            mock_cap.isOpened.return_value = True
            mock_cap.get.side_effect = lambda prop: 30 if prop == 7 else 30.0

            def fake_stream(_path, sample_fps=3):
                yield 0, "02:14:05", MOCK_FRAME, True

            mock_tracker = MagicMock()
            mock_tracker.update.return_value = []

            mock_evaluator = MagicMock()
            mock_evaluator.evaluate.return_value = [dict(MOCK_INCIDENT)]

            with patch.dict(os.environ, {"ISEEU_WEB_SNAPSHOTS_DIR": snap_root}, clear=False), patch(
                "web_api.cv2.VideoCapture", return_value=mock_cap
            ), patch("web_api.resolve_model_path", return_value="yolov8n.pt"), patch(
                "web_api.ObjectTracker", return_value=mock_tracker
            ), patch("web_api.CrimeRuleEvaluator", return_value=mock_evaluator), patch(
                "web_api.stream_frames", side_effect=fake_stream
            ):
                res_start = self.client.post(
                    "/api/scan", json={"videoPath": video_path, "fps": 3, "conf": 0.25}
                )
                self.assertEqual(res_start.status_code, 200)
                job_id = res_start.json()["jobId"]

                # Wait briefly for background scan thread completion
                deadline = time.time() + 5.0
                final_data = None
                while time.time() < deadline:
                    poll = self.client.get(f"/api/scan/{job_id}")
                    self.assertEqual(poll.status_code, 200)
                    final_data = poll.json()
                    if final_data["status"]["state"] == "done":
                        break
                    time.sleep(0.05)

                self.assertIsNotNone(final_data)
                self.assertEqual(final_data["status"]["state"], "done")
                self.assertEqual(len(final_data["incidents"]), 1)
                inc = final_data["incidents"][0]
                self.assertEqual(inc["eventType"], "THEFT_REMOVAL")
                self.assertEqual(inc["eventLabel"], "Indikasi Pencurian")
                self.assertEqual(inc["severity"], "danger")

                with self.client.stream("GET", f"/api/scan/{job_id}/events") as sse_res:
                    self.assertEqual(sse_res.status_code, 200)
                    sse_text = "".join(sse_res.iter_text())
                self.assertIn("event: status", sse_text)
                self.assertIn("event: incident", sse_text)
                self.assertIn("Indikasi Pencurian", sse_text)
                self.assertIn("event: done", sse_text)

                snap_res = self.client.get(inc["snapshotUrl"])
                self.assertEqual(snap_res.status_code, 200)
                self.assertGreater(len(snap_res.content), 0)

    def test_cancel_scan(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            video_path = os.path.join(tmpdir, "long.mp4")
            with open(video_path, "wb") as f:
                f.write(b"fake-video")

            started = threading.Event()
            release = threading.Event()

            mock_cap = MagicMock()
            mock_cap.isOpened.return_value = True
            mock_cap.get.side_effect = lambda prop: 300 if prop == 7 else 30.0

            def slow_stream(_path, sample_fps=3):
                started.set()
                release.wait(timeout=3.0)
                yield 0, "00:00:00", MOCK_FRAME, False
                yield 10, "00:00:01", MOCK_FRAME, False

            with patch("web_api.cv2.VideoCapture", return_value=mock_cap), patch(
                "web_api.resolve_model_path", return_value="yolov8n.pt"
            ), patch("web_api.ObjectTracker"), patch("web_api.CrimeRuleEvaluator"), patch(
                "web_api.stream_frames", side_effect=slow_stream
            ):
                res_start = self.client.post("/api/scan", json={"videoPath": video_path})
                self.assertEqual(res_start.status_code, 200)
                job_id = res_start.json()["jobId"]

                self.assertTrue(started.wait(timeout=2.0))
                res_cancel = self.client.delete(f"/api/scan/{job_id}")
                self.assertEqual(res_cancel.status_code, 200)
                self.assertEqual(res_cancel.json()["state"], "cancelling")
                release.set()

                deadline = time.time() + 3.0
                state = None
                while time.time() < deadline:
                    state = self.client.get(f"/api/scan/{job_id}").json()["status"]["state"]
                    if state == "cancelled":
                        break
                    time.sleep(0.05)
                self.assertEqual(state, "cancelled")


if __name__ == "__main__":
    unittest.main()
