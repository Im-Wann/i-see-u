# i-see-u (TheftTrace AI)

Sistem *command-line interface* (CLI) cerdas berbasis Computer Vision untuk mendeteksi indikasi tindak pencurian dan anomali pada rekaman CCTV parkiran secara cepat dan efisien.

---

## 📁 Dokumentasi Proyek & Spesifikasi

- **[PRD (Product Requirement Document)](docs/PRD.md):** Spesifikasi teknis, invarian deteksi, arsitektur pipeline, dan format masukan/keluaran.
- **[System Architecture & Design](docs/DESIGN.md):** Detail desain sistem, mitigasi memory leak, normalisasi koordinat, dan strategi debouncing.
- **[Team Execution Plan](docs/EXECUTION_PLAN.md):** Pembagian kerja tim (Paket 1 - 5), kontrak fungsi antarmuka (API contract), alur dependensi tugas, dan panduan branch Git.

---

## 👥 Pembagian Paket Kerja Tim

| Paket | Penanggung Jawab | Berkas Modul | Tanggung Jawab Utama |
| :--- | :--- | :--- | :--- |
| **Paket 1** | **Iwan (Tech Lead)** | `main.py`, `tests/` | CLI Parser, Contract Gatekeeper, Pipeline Integration, & Fault-Tolerance |
| **Paket 2** | **Zaza** | `streamer.py` | Video Stream Ingestion, Frame Sampling (2-4 FPS), & Cheap Motion Gating |
| **Paket 3** | **Ita** | `tracker.py` | YOLOv8/YOLO11 Object Detection & ByteTrack Multi-Object Tracking |
| **Paket 4** | **Yeskiel** | `rules.py` | Spatial Engine, Property Binding, Theft/Loitering/Intrusion Invariant Evaluator |
| **Paket 5** | **Temi** | `reporter.py` | Real-time CSV Logger, Snapshot Evidence Saver, & Terminal Progress (`tqdm`) |

---

## 🚀 Alur Kerja Cepat (Quick Start)

### 1. Instalasi (1 Perintah, Tanpa Clone)

Install langsung sebagai CLI tool dari GitHub:

```bash
pip install git+https://github.com/Im-Wann/i-see-u.git
```

Atau secara terisolasi menggunakan [`uv`](https://docs.astral.sh/uv/) / `pipx`:

```bash
uv tool install git+https://github.com/Im-Wann/i-see-u.git
# atau: pipx install git+https://github.com/Im-Wann/i-see-u.git
```

### 2. Jalankan Pemindaian

Setelah terpasang, perintah `i-see-u` (atau alias singkat `iseeu`) bisa dijalankan dari direktori mana saja:

```bash
# Pindai satu berkas video
i-see-u rekaman_cctv.mp4

# Pindai seluruh video dalam satu folder
i-see-u ./folder_rekaman/

# Dengan opsi kustom (output, fps sampling, confidence threshold)
i-see-u rekaman_cctv.mp4 -o ./hasil_scan --fps 3 --conf 0.25
```

> **Catatan:**
> - Secara default, seluruh hasil pemindaian (`report.html`, `incidents.csv`, dan folder `snapshots/`) disimpan di `~/Downloads/hasil_scan` (bisa diubah dengan `-o`). Berkas `report.html` sudah mandiri (snapshot disematkan sebagai Base64) dan otomatis memuat video lokal yang dipindai saat dibuka, sambil tetap menyediakan pemilih file manual sebagai cadangan jika video dipindah atau dibuka di perangkat lain.
> - Model default (`yolov8n.pt`) akan diunduh otomatis satu kali dan disimpan di `~/.cache/i-see-u/yolov8n.pt`. Flag lama (`--video`, `--input-dir`) serta alur pengembangan lokal (`git clone https://github.com/Im-Wann/i-see-u.git && cd i-see-u && pip install -e .`) tetap didukung penuh.

### 3. Pembaruan (Update)

`i-see-u` memeriksa pembaruan dari **GitHub Releases** secara otomatis di latar belakang (di-cache 24 jam dan aman saat offline). Jika tersedia versi baru, notifikasi akan muncul setelah pemindaian selesai.

Untuk memperbarui ke versi terbaru:

```bash
i-see-u --update
```

Jika diinstal lewat `uv` atau `pipx`, gunakan:

```bash
uv tool upgrade i-see-u
# atau: pipx upgrade i-see-u
```

Untuk menonaktifkan pengecekan otomatis, gunakan flag `--no-update-check` atau set environment variable `ISEEU_NO_UPDATE_CHECK=1`.

> **Catatan Maintainer:** Saat merilis pembaruan, naikkan nilai `version` di `pyproject.toml` lalu buat **GitHub Release** baru (misalnya `v0.2.0`) agar pengguna otomatis mendapat notifikasi.

---

## 🌐 Mode Dashboard Web Lokal (FastAPI + Next.js)

Selain CLI, `i-see-u` kini dilengkapi dashboard web lokal untuk memilih berkas video tanpa upload ulang, melihat progres pemindaian secara *real-time* (SSE), dan melompat mundur 5 detik sebelum momen kejadian.

### Mode Development (2 Terminal)

```bash
# Terminal 1: Jalankan backend FastAPI (127.0.0.1:8000)
python web_api.py

# Terminal 2: Jalankan frontend Next.js (localhost:3000)
cd web
npm install
npm run dev
```

### Mode Demo 1-Port (Single Server)

Build frontend statis sekali, lalu jalankan seluruh aplikasi dari satu server FastAPI di `http://127.0.0.1:8000`:

```bash
cd web
npm install
npm run build
cd ..
python web_api.py
```
