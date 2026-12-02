# Product Requirement Document (PRD)
# i-see-u — Sistem Penyaring Rekaman CCTV (Offline CCTV Footage Filter)

## 1. Overview & Goal
**i-see-u** adalah sistem *command-line interface* (CLI) berbasis *Computer Vision* untuk **menyaring rekaman video CCTV berdurasi panjang secara offline/batch**. Sistem memindai rekaman secara otomatis untuk menyaring momen-momen yang berpotensi penting — seperti pemindahan kendaraan/barang (`THEFT_REMOVAL`), aktivitas mondar-mandir dalam durasi lama (`LOITERING`), dan pelanggaran area terlarang (`INTRUSION`) — lalu menghasilkan daftar waktu kejadian (`HH:MM:SS`), bukti snapshot, dan laporan HTML interaktif.

**Peran Sistem (*Decision-Support / Pre-Screening*):**
Berawal dari kebutuhan meninjau rekaman CCTV berjam-jam hingga berhari-hari secara cepat, **i-see-u** diposisikan sebagai **alat bantu penyaringan awal (*pre-screening tool*)**, bukan penentu hukum otomatis antara pemilik sah dan pelaku kejahatan. Sistem mempersempit ratusan ribu frame rekaman menjadi daftar titik waktu kritis agar pengguna dapat melakukan verifikasi visual dalam hitungan detik.

---

## 2. Scope & Target Penyaringan

### In-Scope (MVP)
- **Zero-Wait Sequential Ingestion (`streamer.py`):** Pembacaan berkas video secara langsung dan bertahap dari disk via OpenCV (`cv2.VideoCapture`) tanpa memuat seluruh video ke memori.
- **Input CLI Fleksibel (`main.py`):** Mendukung argumen posisional (`i-see-u <video_atau_folder>`) maupun flag kompatibilitas lama (`--video`, `--input-dir`), untuk format `.mp4`, `.avi`, `.mkv`, dan `.mov`.
- **Cheap Motion Gating (`streamer.py`):** Evaluasi perbedaan piksel grayscale (`cv2.absdiff`, ambang perubahan piksel $\ge 1\%$) untuk melewati frame statis/kosong tanpa memicu inferensi model AI.
- **Frame Sampling:** Pengambilan sampel frame berkala (default `3 FPS`, dapat diatur melalui `--fps`).
- **Deteksi Objek Multi-Kelas Pretrained COCO (`tracker.py`):** Mendeteksi entitas area parkir yang tersedia pada bobot *pretrained* `YOLOv8n` (`yolov8n.pt`, tersimpan otomatis di `~/.cache/i-see-u/yolov8n.pt`): `person`, `motorcycle`, `car`, `bicycle`, dan `backpack`.
- **Pelacakan Multi-Objek (`tracker.py`):** Mempertahankan konsistensi identitas objek antar-frame (`track_id`) menggunakan ByteTrack bawaan Ultralytics (`persist=True`).
- **Mesin Aturan Spasial-Temporal (`rules.py`):**
  1. **Pemindahan Aset / Kendaraan (`THEFT_REMOVAL`):** Perpindahan tas tertambat bersama orang atau perpindahan kendaraan yang sebelumnya terparkir statis (ditampilkan di HTML sebagai **Indikasi Pencurian**).
  2. **Aktivitas Mondar-Mandir (`LOITERING`):** Seseorang bertahan di area sempit melampaui ambang waktu tertentu (ditampilkan di HTML sebagai **Mondar-Mandir Mencurigakan**).
  3. **Penyusupan Area Terlarang (`INTRUSION`):** Seseorang memasuki batas polygon sensitif pada rentang jam terlarang (ditampilkan di HTML sebagai **Penyusupan Area Terlarang**).
  4. **Deduplikasi & Pembersihan State:** Mekanisme *cooldown* (default `60` detik per kejadian/ID) serta *TTL cleaner* (`20` detik) agar memori tetap stabil.
- **Pelaporan Real-Time & Dashboard HTML Mandiri (`reporter.py`):**
  - Menyimpan hasil secara default ke `~/Downloads/hasil_scan/` (dapat diubah melalui `-o`/`--output`).
  - Penulisan `incidents.csv` seketika (*immediate flush*) per kejadian dan penyimpanan `snapshots/*.jpg` dengan penanda kotak (*bounding box*) merah.
  - Pembuatan `report.html` mandiri berbasis Tailwind CSS: gambar snapshot disematkan sebagai Base64, video lokal yang dipindai dimuat otomatis via `file:///` (dengan pemilih berkas manual sebagai cadangan), label jenis kejadian berbahasa Indonesia, serta **pre-roll mundur 5 detik** saat baris kejadian diklik.
- **Progress Terminal & Update Checker:** Progress bar visual (`tqdm`) dengan kecepatan frame dan ETA, serta pengecekan rilis otomatis ke GitHub Releases (`--update`, `--no-update-check`).

### Out-of-Scope
- Deteksi `helmet` maupun kelas objek khusus non-COCO (membutuhkan *fine-tuning* model pada tahap pengembangan selanjutnya).
- Klasifikasi otomatis pemilik sah vs pencuri, pengenalan wajah (*Face Recognition*), dan pengenalan plat nomor (*ANPR*).
- Antarmuka web server penuh atau aplikasi GUI desktop (direncanakan untuk pengembangan lanjutan).
- Integrasi alarm fisik/sirine perangkat keras dan kontrol kamera bergerak (PTZ *auto-pan*).

---

## 3. Logika & Aturan Penyaringan (`rules.py`)

Modul evaluasi menerapkan empat mekanisme utama pada data deteksi per frame:

1. **Object Mapping (Penambatan Properti):**
   Objek `backpack` yang berada di dekat `motorcycle` atau `bicycle` saat kendaraan berstatus statis (perpindahan antar-frame $\le 15\text{ px}$) dalam jarak $\le D_{\text{map}}$ ($150\text{ px}$) ditautkan ke kendaraan tersebut sebagai aset tertambat:
   $$\text{Distance}(C_{\text{item}}, C_{\text{vehicle}}) \le 150\text{ px}$$

2. **Asset & Vehicle Displacement (`THEFT_REMOVAL`):**
   Kejadian ditandai untuk ditinjau pengguna apabila memenuhi salah satu kondisi berikut (dengan *cooldown* `60` detik per ID target):
   - *Pemindahan Properti:* `backpack` yang tertambat pada kendaraan statis menjauh $\ge D_{\text{theft}}$ ($80\text{ px}$) dari posisi referensi kendaraan dan terdapat `person` di sekitarnya ($\le 150\text{ px}$) yang turut menjauh dari kendaraan.
   - *Pemindahan Kendaraan:* `motorcycle` atau `bicycle` yang telah terdeteksi parkir statis minimal $3$ frame sampling berpindah posisi $\ge D_{\text{theft}}$ ($80\text{ px}$) dari titik parkir awalnya.

3. **Suspicious Loitering (`LOITERING`):**
   `person` bertahan dalam radius toleransi $\le 40\text{ px}$ dari titik jangkarnya selama durasi $\ge T_{\text{loiter}}$ ($30\text{ detik}$), dengan *cooldown* `60` detik per `person_id`.

4. **Zone Intrusion (`INTRUSION`) & State Maintenance:**
   - *Intrusion:* Titik tengah (`centroid`) `person` berada di dalam polygon zona terlarang pada rentang jam terlarang yang dikonfigurasi (default `22:00:00`–`05:00:00`), dengan *cooldown* `60` detik.
   - *TTL Cleaner:* Menghapus state objek yang tidak lagi terlihat melewati batas `ttl_seconds` ($20\text{ detik}$) untuk mencegah pembengkakan memori pada video berdurasi panjang.

---

## 4. Pipeline Architecture & Modular Boundary

```text
[Paket 1: CLI & Orchestrator] (main.py)
      │ Mengatur argumen, validasi sumber video, cache model & update checker
      ▼
[Paket 2: Video Streamer] (streamer.py)
      │ Mengeluarkan: (frame_idx, timestamp_str, frame_bgr, has_motion)
      ▼
[Paket 3: Detection & Tracking] (tracker.py)
      │ Mengeluarkan: List[{track_id, class_name, bbox, centroid}]
      ▼
[Paket 4: Spatial & Filtering Rules] (rules.py)
      │ Mengeluarkan: List[{timestamp, event_type, target_object, target_id, person_id, bbox_highlight}]
      ▼
[Paket 5: Storage & Reporting] (reporter.py)
      │ Menghasilkan: incidents.csv, snapshots/*.jpg, report.html, & ringkasan terminal
```

---

## 5. Functional Requirements

| ID | Modul | Deskripsi |
| :--- | :--- | :--- |
| **FR-01** | CLI & Orchestrator (`main.py`) | Menyediakan CLI `i-see-u` / `iseeu` dengan argumen posisional & legacy, resolusi cache model/output, serta integrasi pipeline berurutan dengan penanganan interupsi (`Ctrl+C`). |
| **FR-02** | Video Streamer (`streamer.py`) | Membaca stream video sekuensial hemat memori, melakukan sampling FPS, menghitung stempel waktu `HH:MM:SS`, dan melakukan *cheap motion gating*. |
| **FR-03** | Detection & Tracking (`tracker.py`) | Menjalankan inferensi YOLO + ByteTrack untuk menghasilkan daftar objek kelas target beserta `track_id`, `bbox`, dan `centroid`. |
| **FR-04** | Filtering Engine (`rules.py`) | Mengevaluasi aturan penambatan objek, pemindahan aset/kendaraan, *loitering*, dan *intrusion* secara spasial-temporal serta membersihkan state lama. |
| **FR-05** | Reporter (`reporter.py`) | Menulis `incidents.csv` secara langsung (*flush*), menyimpan bukti `snapshots/*.jpg`, menampilkan progres `tqdm`, serta menghasilkan `report.html` mandiri dengan pemutar video lokal dan *pre-roll* mundur 5 detik. |
| **FR-06** | Deduplikasi | Menerapkan jeda *cooldown* per jenis kejadian dan ID objek agar peristiwa yang sama tidak tercatat berulang kali dalam rentang waktu singkat. |

---

## 6. Non-Functional Requirements & Batasan Sistem

### Non-Functional Requirements
- **Memory Efficiency:** Pembacaan video bersifat *streaming* per frame dan state tracking dibersihkan berkala lewat mekanisme TTL agar konsumsi memori tetap terkendali sepanjang pemindaian.
- **Throughput Optimization:** *Frame sampling* (default `3 FPS`) dan *motion gating* menghindari inferensi YOLO pada frame yang statis.
- **Maintainability:** Pemisahan modul tegas per file tanpa ketergantungan melingkar (*no circular imports*) serta didukung *unit test* pada `tests/`.
- **Fault Tolerance:** Mendukung penghentian aman via `Ctrl+C` serta menjaga laporan tetap tertulis hingga kejadian terakhir sebelum interupsi.

### Batasan Sistem Saat Ini (Known Limitations)
1. **Cakupan Kelas Model Pretrained:** `yolov8n.pt` (dataset COCO) belum mencakup kelas khusus seperti `helmet`, sehingga penyaringan tahap MVP berfokus pada `person`, `motorcycle`, `car`, `bicycle`, dan `backpack`. Dukungan kelas `helmet` memerlukan *fine-tuning* model pada pengembangan lanjutan.
2. **Threshold Berbasis Piksel:** Parameter jarak pada `rules.py` (`80 px`, `150 px`, `40 px`) dan koordinat `restricted_zones` masih menggunakan satuan piksel absolut sehingga sensitif terhadap perubahan resolusi dan sudut kamera.
3. **Stempel Waktu Relatif Video:** `streamer.py` menghitung timestamp relatif dari awal berkas video (`00:00:00`), sehingga aturan `restricted_hours` pada `INTRUSION` akan membaca awal pemutaran video sebagai jam `00:00:00` apabila belum dihubungkan dengan waktu jam rekaman CCTV sebenarnya.
4. **Verifikasi Pengguna Tetap Diperlukan:** Pemindahan kendaraan oleh pemilik sah maupun aktivitas parkir normal tetap dapat tercatat sebagai kejadian tersaring (`Indikasi Pencurian` / `Penyusupan Area Terlarang`) dan perlu dikonfirmasi melalui `report.html`.

---

## 7. Format Keluaran

Lokasi default keluaran berada di `~/Downloads/hasil_scan/` (atau direktori sesuai opsi `-o`/`--output`):

### Berkas Log (`incidents.csv`)
```csv
timestamp,event_type,target_object,target_id,person_id,snapshot_path
00:01:38,THEFT_REMOVAL,motorcycle,15,17,snapshots/00_01_38_THEFT_REMOVAL_15.jpg
00:02:15,LOITERING,person,9,9,snapshots/00_02_15_LOITERING_9.jpg
00:02:42,INTRUSION,person,13,13,snapshots/00_02_42_INTRUSION_13.jpg
```

### Dashboard Interaktif (`report.html`)
- Menampilkan tabel ringkasan kejadian dengan label berbahasa Indonesia (**Indikasi Pencurian**, **Mondar-Mandir Mencurigakan**, **Penyusupan Area Terlarang**) dan pratinjau snapshot ber-embed Base64.
- Otomatis memuat berkas video lokal yang dipindai (beserta pemilih manual cadangan), dan ketika baris kejadian diklik, pemutar video langsung melompat **5 detik sebelum waktu kejadian** untuk memudahkan peninjauan konteks.

### Tampilan Terminal
```text
[INFO] Memulai TheftTrace AI (i-see-u)
[INFO] Target: 1 berkas video
[INFO] Output direktori: C:\Users\<user>\Downloads\hasil_scan

[INFO] Memindai berkas: rekaman_parkir.mp4
Scanning Video: 100%|██████████████████████████| 326/326 [00:11<00:00, 27.63frame/s]

[ALERT - 00:01:38] THEFT_REMOVAL: Object motorcycle (ID:15) with Person (ID:17). Snapshot saved.

============================================================
PEMINDAIAN SELESAI
Waktu Pemrosesan : 0:00:11
Total Insiden    : 1 Kejadian
Detail log tersimpan di: C:\Users\<user>\Downloads\hasil_scan\incidents.csv
============================================================
[INFO] Laporan HTML interaktif berhasil dirender di: C:\Users\<user>\Downloads\hasil_scan\report.html
```
