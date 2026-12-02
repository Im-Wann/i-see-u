"""
tests/test_rules.py - Unit Test untuk Paket 4 (rules.py)
Menggunakan kontrak data dari tests/mock_data.py dan skenario pengujian komprehensif.
"""

import unittest
from rules import CrimeRuleEvaluator
from tests.mock_data import MOCK_DETECTIONS, MOCK_INCIDENT


class TestCrimeRuleEvaluator(unittest.TestCase):

    def setUp(self):
        # Default evaluator untuk pengujian terisolasi
        self.evaluator = CrimeRuleEvaluator(config={
            "d_theft": 80.0,
            "max_mapping_distance": 150.0,
            "t_loiter": 30.0,
            "loiter_movement_tolerance": 40.0,
            "ttl_seconds": 15.0,
            "restricted_zones": [[(100.0, 100.0), (300.0, 100.0), (300.0, 300.0), (100.0, 300.0)]],
            "restricted_hours": {"start": "22:00:00", "end": "05:00:00"}
        })

    def test_mock_incident_contract(self):
        """Memastikan format event yang dihasilkan rules.py sesuai dengan MOCK_INCIDENT milik tim."""
        evaluator = CrimeRuleEvaluator(config={"restricted_zones": []})

        # Frame 1: Objek sesuai MOCK_DETECTIONS (motor di 400,525 dan helm di 340,430 -> jarak ~112px, dekat motor)
        evaluator.evaluate(MOCK_DETECTIONS, "02:14:00")
        self.assertIn(2, evaluator.object_mappings, "Helm (id=2) harus terpetakan ke motor (id=1)")

        # Frame 2: Helm dibawa orang menjauh ke koordinat baru (jarak menjauh > Dtheft)
        moved_detections = [
            {"track_id": 1, "class_name": "motorcycle", "bbox": [300, 400, 500, 650], "centroid": (400, 525)},
            {"track_id": 2, "class_name": "helmet", "bbox": [320, 410, 360, 450], "centroid": (650, 520)},
            {"track_id": 8, "class_name": "person", "bbox": [600, 350, 750, 700], "centroid": (675, 525)}
        ]

        events = evaluator.evaluate(moved_detections, MOCK_INCIDENT["timestamp"])
        self.assertEqual(len(events), 1)

        event = events[0]
        # Validasi kecocokan kontrak dengan MOCK_INCIDENT
        self.assertEqual(event["timestamp"], MOCK_INCIDENT["timestamp"])
        self.assertEqual(event["event_type"], MOCK_INCIDENT["event_type"])
        self.assertEqual(event["target_object"], MOCK_INCIDENT["target_object"])
        self.assertEqual(event["target_id"], MOCK_INCIDENT["target_id"])
        self.assertEqual(event["person_id"], MOCK_INCIDENT["person_id"])
        self.assertEqual(event["bbox_highlight"], MOCK_INCIDENT["bbox_highlight"])

    def test_object_mapping_and_theft_removal(self):
        """Uji Aturan 1 (Mapping) dan Aturan 2 (Theft Removal) secara terpisah."""
        evaluator = CrimeRuleEvaluator(config={
            "d_theft": 80.0,
            "max_mapping_distance": 150.0,
            "restricted_zones": []
        })

        # Frame 1: Mapping saat motor diam
        f1 = [
            {"track_id": 10, "class_name": "motorcycle", "bbox": [100, 100, 200, 200], "centroid": (150, 150)},
            {"track_id": 20, "class_name": "helmet", "bbox": [120, 120, 160, 160], "centroid": (140, 140)}
        ]
        events_f1 = evaluator.evaluate(f1, "10:00:00")
        self.assertEqual(len(events_f1), 0)
        self.assertIn(20, evaluator.object_mappings)
        self.assertEqual(evaluator.object_mappings[20]["motorcycle_id"], 10)

        # Frame 2: Helm dijauhkan oleh orang
        f2 = [
            {"track_id": 10, "class_name": "motorcycle", "bbox": [100, 100, 200, 200], "centroid": (150, 150)},
            {"track_id": 20, "class_name": "helmet", "bbox": [280, 280, 320, 320], "centroid": (300, 300)},
            {"track_id": 30, "class_name": "person", "bbox": [270, 260, 330, 380], "centroid": (300, 320)}
        ]
        events_f2 = evaluator.evaluate(f2, "10:00:05")
        self.assertEqual(len(events_f2), 1)
        self.assertEqual(events_f2[0]["event_type"], "THEFT_REMOVAL")
        self.assertEqual(events_f2[0]["target_id"], 20)
        self.assertEqual(events_f2[0]["person_id"], 30)

    def test_loitering(self):
        """Uji Aturan 3 (Loitering) secara terpisah."""
        evaluator = CrimeRuleEvaluator(config={
            "t_loiter": 30.0,
            "loiter_movement_tolerance": 40.0,
            "restricted_zones": []
        })

        p = [{"track_id": 7, "class_name": "person", "bbox": [200, 200, 250, 300], "centroid": (225, 250)}]

        # Detik ke-0
        self.assertEqual(evaluator.evaluate(p, "08:00:00"), [])

        # Detik ke-15 (masih di koordinat yang sama)
        self.assertEqual(evaluator.evaluate(p, "08:00:15"), [])

        # Detik ke-35 (> Tloiter 30s) -> harus memicu event LOITERING
        events = evaluator.evaluate(p, "08:00:35")
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["event_type"], "LOITERING")
        self.assertEqual(events[0]["person_id"], 7)

        # Frame berikutnya (anti-duplicate) -> tidak boleh berulang
        self.assertEqual(evaluator.evaluate(p, "08:00:36"), [])

    def test_intrusion(self):
        """Uji Aturan 4 (Intrusion) pada jam terlarang vs jam aman."""
        evaluator = CrimeRuleEvaluator(config={
            "restricted_zones": [[(100.0, 100.0), (300.0, 100.0), (300.0, 300.0), (100.0, 300.0)]],
            "restricted_hours": {"start": "22:00:00", "end": "05:00:00"}
        })

        inside_person = [{"track_id": 99, "class_name": "person", "bbox": [180, 180, 220, 260], "centroid": (200, 220)}]

        # 1. Jam terlarang (23:30:00) -> INTRUSION terdeteksi
        night_events = evaluator.evaluate(inside_person, "23:30:00")
        self.assertEqual(len(night_events), 1)
        self.assertEqual(night_events[0]["event_type"], "INTRUSION")
        self.assertEqual(night_events[0]["person_id"], 99)

        # 2. Jam siang aman (13:00:00) -> Tidak boleh terdeteksi
        day_evaluator = CrimeRuleEvaluator(config={
            "restricted_zones": [[(100.0, 100.0), (300.0, 100.0), (300.0, 300.0), (100.0, 300.0)]],
            "restricted_hours": {"start": "22:00:00", "end": "05:00:00"}
        })
        day_events = day_evaluator.evaluate(inside_person, "13:00:00")
        self.assertEqual(len(day_events), 0)

    def test_ttl_cleaner(self):
        """Uji Aturan 5 (TTL Cleaner) untuk membersihkan track yang tidak aktif."""
        evaluator = CrimeRuleEvaluator(config={"ttl_seconds": 10.0, "restricted_zones": []})

        d_all = [
            {"track_id": 1, "class_name": "person", "bbox": [10, 10, 30, 30]},
            {"track_id": 2, "class_name": "motorcycle", "bbox": [50, 50, 90, 90]}
        ]
        evaluator.evaluate(d_all, "10:00:00")
        self.assertIn(1, evaluator.last_seen)
        self.assertIn(2, evaluator.last_seen)

        # Setelah 15 detik (> 10s TTL), hanya objek 2 yang masih terdeteksi
        d_active = [{"track_id": 2, "class_name": "motorcycle", "bbox": [50, 50, 90, 90]}]
        evaluator.evaluate(d_active, "10:00:15")

        self.assertNotIn(1, evaluator.last_seen, "Objek 1 harus dibersihkan oleh TTL cleaner")
        self.assertIn(2, evaluator.last_seen, "Objek 2 harus tetap ada karena masih aktif")

    def test_default_config_no_false_intrusion(self):
        """Konfigurasi default (tanpa restricted_zones) tidak boleh memicu INTRUSION palsu."""
        evaluator = CrimeRuleEvaluator()
        person = [{"track_id": 99, "class_name": "person", "bbox": [180, 180, 220, 260], "centroid": (200, 220)}]
        self.assertEqual(evaluator.evaluate(person, "00:00:30"), [])

    def test_intrusion_with_video_start_time_offset(self):
        """video_start_time menggeser stempel waktu relatif video ke jam dinding sebenarnya."""
        zone = [[(100.0, 100.0), (300.0, 100.0), (300.0, 300.0), (100.0, 300.0)]]
        inside_person = [{"track_id": 99, "class_name": "person", "bbox": [180, 180, 220, 260], "centroid": (200, 220)}]

        day_eval = CrimeRuleEvaluator(config={
            "restricted_zones": zone,
            "restricted_hours": {"start": "22:00:00", "end": "05:00:00"},
            "video_start_time": "14:00:00",
        })
        self.assertEqual(day_eval.evaluate(inside_person, "00:01:30"), [])

        night_eval = CrimeRuleEvaluator(config={
            "restricted_zones": zone,
            "restricted_hours": {"start": "22:00:00", "end": "05:00:00"},
            "video_start_time": "23:00:00",
        })
        events = night_eval.evaluate(inside_person, "00:01:30")
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["event_type"], "INTRUSION")

    def test_vehicle_theft_slow_movement_preserves_parked_anchor(self):
        """Kendaraan terparkir yang digeser perlahan (<= tol per frame) tetap memicu THEFT_REMOVAL."""
        evaluator = CrimeRuleEvaluator(config={
            "d_theft": 80.0,
            "motor_static_tolerance": 15.0,
            "theft_person_proximity": 150.0,
            "restricted_zones": [],
        })

        # Parkir stabil selama 4 frame sampling di x=100
        for sec in range(4):
            events = evaluator.evaluate(
                [{"track_id": 5, "class_name": "motorcycle", "bbox": [70, 80, 130, 140], "centroid": (100, 110)}],
                f"10:00:{sec:02d}",
            )
            self.assertEqual(events, [])

        # Bergerak perlahan 10 px per frame (<= 15 px toleransi) selama 9 frame (total +90 px >= 80 px)
        # Disertai 1 orang jauh (x=600) dan 1 pelaku dekat motor
        triggered = []
        for step in range(1, 10):
            x = 100 + step * 10
            dets = [
                {"track_id": 5, "class_name": "motorcycle", "bbox": [x - 30, 80, x + 30, 140], "centroid": (x, 110)},
                {"track_id": 99, "class_name": "person", "bbox": [580, 300, 620, 400], "centroid": (600, 350)},
                {"track_id": 12, "class_name": "person", "bbox": [x - 20, 60, x + 20, 150], "centroid": (x, 105)},
            ]
            triggered.extend(evaluator.evaluate(dets, f"10:00:{10 + step:02d}"))

        self.assertEqual(len(triggered), 1)
        self.assertEqual(triggered[0]["event_type"], "THEFT_REMOVAL")
        self.assertEqual(triggered[0]["target_object"], "motorcycle")
        self.assertEqual(triggered[0]["target_id"], 5)
        self.assertEqual(triggered[0]["person_id"], 12)

    def test_vehicle_theft_passing_vehicle_does_not_trigger(self):
        """Kendaraan yang terus melintas sejak frame awal tidak boleh dianggap dicuri."""
        evaluator = CrimeRuleEvaluator(config={
            "d_theft": 80.0,
            "motor_static_tolerance": 15.0,
            "restricted_zones": [],
        })

        all_events = []
        for step in range(10):
            x = 100 + step * 30
            dets = [{"track_id": 7, "class_name": "motorcycle", "bbox": [x - 20, 100, x + 20, 160], "centroid": (x, 130)}]
            all_events.extend(evaluator.evaluate(dets, f"10:01:{step:02d}"))

        self.assertEqual(all_events, [])

    def test_vehicle_theft_bicycle_and_reanchor_after_repark(self):
        """Sepeda yang diparkir ulang cukup lama akan memindahkan anchor dan bisa memicu alert baru jika dicuri lagi."""
        evaluator = CrimeRuleEvaluator(config={
            "d_theft": 80.0,
            "motor_static_tolerance": 15.0,
            "min_parked_frames": 3,
            "reanchor_static_frames": 4,
            "theft_cooldown_seconds": 60.0,
            "restricted_zones": [],
        })

        # Parkir awal di x=100 selama 3 frame
        for sec in range(3):
            self.assertEqual(
                evaluator.evaluate(
                    [{"track_id": 21, "class_name": "bicycle", "bbox": [80, 80, 120, 140], "centroid": (100, 110)}],
                    f"10:02:{sec:02d}",
                ),
                [],
            )

        # Pindah ke x=220 (+120 px >= 80 px) -> alert pertama
        first_alerts = evaluator.evaluate(
            [{"track_id": 21, "class_name": "bicycle", "bbox": [200, 80, 240, 140], "centroid": (220, 110)}],
            "10:02:05",
        )
        self.assertEqual(len(first_alerts), 1)
        self.assertEqual(first_alerts[0]["target_object"], "bicycle")

        # Diam di posisi baru x=220 selama reanchor_static_frames (4 frame)
        for idx in range(4):
            self.assertEqual(
                evaluator.evaluate(
                    [{"track_id": 21, "class_name": "bicycle", "bbox": [200, 80, 240, 140], "centroid": (220, 110)}],
                    f"10:02:{10 + idx:02d}",
                ),
                [],
            )

        # Pindah lagi dari x=220 ke x=340 (+120 px >= 80 px) -> alert kedua
        second_alerts = evaluator.evaluate(
            [{"track_id": 21, "class_name": "bicycle", "bbox": [320, 80, 360, 140], "centroid": (340, 110)}],
            "10:02:20",
        )
        self.assertEqual(len(second_alerts), 1)
        self.assertEqual(second_alerts[0]["target_id"], 21)


if __name__ == "__main__":
    unittest.main()
