# design_web.md — i-see-u (Sistem Penyaring Rekaman CCTV)

Panduan desain untuk dashboard web lokal sistem penyaring rekaman CCTV (YOLO + ByteTrack).
Frontend: **Next.js + TypeScript + Tailwind CSS**. Backend: **FastAPI** (pipeline Python yang sudah ada).

---

## 1. Prinsip Desain

1. **Gelap, tenang, fokus ke bukti.** Operator menatap rekaman dan snapshot, jadi UI tidak boleh berebut perhatian dengan video.
2. **Warna = makna.** Merah hanya untuk insiden/bahaya. Jangan dipakai untuk dekorasi.
3. **Satu klik ke bukti (-5 detik).** Dari baris insiden ke momen video harus langsung (`Math.max(0, timestampSec - 5)` + play) agar konteks sebelum kejadian langsung terlihat.
4. **Lokal-first (tanpa upload).** Video tidak diunggah ke server luar. Pengguna cukup memilih berkas satu kali via dialog lokal FastAPI (`POST /api/pick-file`) atau paste path lokal; FastAPI memproses langsung dari disk dan browser memutarnya via streaming HTTP Range lokal (`GET /api/video?path=...`).
5. **Padat tapi terbaca.** Ini alat kerja (dashboard), bukan landing page.

---

## 2. Palet Warna

### 2.1 Warna inti (pilihanmu)

| Token | Hex | Peran |
|---|---|---|
| `--bg` | `#0F172A` | Latar utama (dominan) |
| `--interactive` | `#64748B` | Tombol sekunder, border interaktif, ikon aktif |
| `--text` | `#F8FAFC` | Teks utama |

### 2.2 Tambahan yang disarankan

Warna inti saja kurang untuk membedakan *level*. Ini turunan satu keluarga (Slate/Tailwind) supaya harmonis dengan `#0F172A`.

| Token | Hex | Peran |
|---|---|---|
| `--surface` | `#1E293B` | Kartu / panel (satu tingkat di atas bg) |
| `--surface-2` | `#273449` | Hover baris tabel, input |
| `--border` | `#334155` | Garis pemisah, border kartu |
| `--text-muted` | `#94A3B8` | Teks sekunder, label, timestamp |
| `--accent` | `#38BDF8` | Aksi utama (CTA): "Mulai Pindai", fokus, link, seek |
| `--danger` | `#EF4444` | Insiden pencurian, badge merah |
| `--warning` | `#F59E0B` | Anomali / confidence rendah |
| `--success` | `#22C55E` | Pemindaian selesai, tidak ada insiden |

**Kenapa `--accent` terpisah dari `#64748B`?**
`#64748B` di atas `#0F172A` kontrasnya sekitar 3,7:1. Cukup untuk elemen UI/ikon besar, tapi lemah kalau jadi satu-satunya penanda "ini bisa diklik" dan kurang untuk teks kecil. Jadi:

- **Aksi utama** (1 per layar) → `--accent` `#38BDF8`, teks `#0F172A`.
- **Aksi sekunder** (browse, reset, filter) → `#64748B`, teks `#F8FAFC` (kontras ±4,6:1, lolos AA).
- **Teks kecil** jangan pakai `#64748B`; pakai `--text-muted` `#94A3B8`.

### 2.3 Aturan pemakaian

- Komposisi target: ±70% `--bg`/`--surface`, ±20% teks & border, ±10% warna aksen/status.
- Merah (`--danger`) maksimal pada badge, indikator timeline, dan border baris insiden. Jangan jadi warna tombol biasa.
- Jangan pakai putih murni; tabel **tidak** berlatar putih (di kode lama tabel putih merusak tema). Pakai `--surface`.

---

## 3. Tipografi

| Peran | Font | Catatan |
|---|---|---|
| UI / body | **Inter** (via `next/font`) | Fallback: `system-ui, sans-serif` |
| Timestamp, ID track, angka | **JetBrains Mono** | Angka lebar sama → tabel rapi |

| Gaya | Ukuran / berat |
|---|---|
| Judul halaman | 24px / 700 |
| Judul panel | 16px / 600 |
| Body | 14px / 400 |
| Label / header tabel | 12px / 600, uppercase, letter-spacing 0.05em, `--text-muted` |
| Timestamp | 13px mono |

Hindari `tracking-wider` pada judul besar (kode lama); sisakan untuk label kecil saja.

---

## 4. Layout

```
┌───────────────────────────────────────────────────────────┐
│ Header: logo • nama berkas • status scan • badge insiden  │
├──────────────────────┬────────────────────────────────────┤
│ Panel Video (sticky) │ Panel Insiden                      │
│  - player 16:9       │  - ringkasan (total, per jenis)    │
│  - timeline marker   │  - filter (jenis kejadian)         │
│  - picker / path     │  - tabel / daftar kartu insiden    │
└──────────────────────┴────────────────────────────────────┘
```

- Grid `lg:grid-cols-[minmax(360px,5fr)_7fr]`, gap 24px, container `max-w-7xl`.
- Panel video `lg:sticky lg:top-6` supaya tetap terlihat saat tabel di-scroll.
- Mobile: satu kolom, video di atas.
- Radius kartu 12px, tombol/input 8px. Shadow minimal; pemisah utama pakai border `--border`.

---

## 5. Komponen

### 5.1 Header
- Nama: **i-see-u** (`--text`, 700) + subjudul "Sistem Penyaring Rekaman CCTV" (`--text-muted`).
- Badge insiden kanan: `0` → hijau ("Aman"), `>0` → merah ("N Insiden"). Jangan merah saat 0 (kode lama merah walau 0).

### 5.2 Tombol

| Varian | Latar | Teks | Hover | Fokus |
|---|---|---|---|---|
| Primary | `#38BDF8` | `#0F172A` | `#7DD3FC` | ring 2px `#38BDF8` offset 2 |
| Secondary | `#64748B` | `#F8FAFC` | `#748399` | ring sama |
| Ghost | transparan | `#94A3B8` | bg `#1E293B` | ring sama |
| Danger | `#EF4444` | `#F8FAFC` | `#F87171` | ring merah |

Disabled: opacity 50%, `cursor-not-allowed`. Tinggi 36px (default) / 44px (primary).

### 5.3 Pemilih video / Input file
- Kotak dashed `--border`, hover border `--accent`.
- **Alur utama (1× pilih, 0 byte upload):** Tombol **"Pilih Video dari Komputer"** memanggil `POST /api/pick-file` (dialog file asli OS di backend) atau pengguna mengisi/paste **Path lokal** (`C:\...\rekaman.mp4`). Path tersebut langsung dipakai FastAPI untuk memindai **dan** diputar di browser melalui `GET /api/video?path=...`.
- **Fallback preview:** Drag & drop / `<input type="file">` (`URL.createObjectURL`) tetap tersedia jika hanya ingin pratinjau cepat di browser (catatan keamanan browser: `<input type="file">` tidak mengekspos path disk asli ke JS).
- Tampilkan nama berkas, durasi, resolusi setelah dipilih.

### 5.4 Pemutar video + timeline marker
- Wadah `aspect-video`, latar `#000`, border `--border`.
- Di bawah player: bar timeline tipis (6px) dengan titik marker per insiden (merah untuk `THEFT_REMOVAL`, kuning untuk `LOITERING`/`INTRUSION`). Klik marker → seek ke `Math.max(0, timestampSec - 5)` + play. Hover → tooltip timestamp + jenis kejadian.
- Saat belum ada video: placeholder ikon + teks "Pilih rekaman CCTV untuk mulai".

### 5.5 Tabel insiden

| Kolom | Isi |
|---|---|
| Timestamp | mono (`HH:MM:SS`), `--accent`, klik = seek ke `Math.max(0, timestampSec - 5)` & play |
| Jenis Event | badge bahasa Indonesia (lihat 5.6) |
| Target Objek | `class_name` + `#targetId` (jika ada) |
| Pelaku | `Person #ID` (ByteTrack), mono, atau `-` jika `null` |
| Snapshot | thumbnail 96×54, klik → modal besar |

- Header: latar `--surface-2`, teks `--text-muted` uppercase 12px.
- Baris: latar `--surface`, hover `--surface-2`, pemisah `--border`. Baris insiden pencurian diberi garis kiri 3px `--danger`.
- Empty state: ikon centang hijau + "Tidak ada insiden terdeteksi".

### 5.6 Badge jenis event
Bentuk pil, latar warna 15% opasitas + teks warna penuh + border 30%, memetakan langsung kode `rules.py` ke label bahasa Indonesia:
- `THEFT_REMOVAL` → **Indikasi Pencurian** (`--danger` / merah)
- `LOITERING` → **Mondar-Mandir Mencurigakan** (`--warning` / kuning)
- `INTRUSION` → **Penyusupan Area Terlarang** (`--warning` / kuning)
- Lainnya → label info (`--interactive` / slate)

### 5.7 Progress pemindaian
- Bar tipis `--accent` di atas `--border`; teks "Memindai… 42% • 1.280/3.040 frame • 18 FPS".
- Tombol Batalkan (Ghost/Danger). Selesai → hijau + ringkasan.

### 5.8 Modal snapshot
Latar overlay `rgba(15,23,42,.85)` + blur. Gambar besar, tombol **"Lompat ke video (-5 detik)"** (`Math.max(0, timestampSec - 5)` + play), **"Unduh"**, tutup dengan `Esc`.

---

## 6. State & Interaksi

| State | Perilaku |
|---|---|
| Idle | Placeholder video + tombol Pilih berkas |
| Memindai | Progress bar, tabel terisi realtime (SSE/WebSocket) |
| Selesai (ada insiden) | Badge merah, marker muncul di timeline |
| Selesai (0 insiden) | Badge hijau, empty state |
| Error | Banner `--danger` di atas panel: pesan + tombol Coba lagi |
| Backend mati | Banner kuning: "Tidak dapat terhubung ke server lokal (127.0.0.1:8000)" |

- Seek tanpa video: jangan `alert()` (kode lama). Pakai toast non-blocking.
- Animasi: 150–200 ms ease-out untuk hover/fokus. Hormati `prefers-reduced-motion`.
- Fokus keyboard selalu terlihat. Semua baris bisa diakses dengan Tab + Enter.

---

## 7. Arsitektur Singkat

```
Browser (Next.js)
  ├─ pilih file lokal  ──POST /api/pick-file──▶ FastAPI (127.0.0.1:8000)
  ├─ putar video       ◀─GET /api/video (206)──   ├─ baca langsung dari disk (0 upload)
  └─ scan & realtime   ◀─REST + SSE────────────   ├─ YOLO + ByteTrack + rules.py
                                                  └─ /snapshots (StaticFiles)
```

- **Mode Development:** Next.js (`http://localhost:3000`) + FastAPI (`http://127.0.0.1:8000`) dengan CORS dibatasi hanya ke `http://localhost:3000`.
- **Mode Demo / Produksi (1 Port):** Next.js di-build dengan `output: "export"` menjadi berkas statis lalu disajikan langsung oleh FastAPI di `http://127.0.0.1:8000`, sehingga saat demo cukup menjalankan 1 perintah saja.

Endpoint yang disarankan:

| Method | Path | Fungsi |
|---|---|---|
| POST | `/api/pick-file` | Buka dialog pilih video lokal OS → `{ videoPath }` |
| GET | `/api/video?path=...` | Stream video lokal via HTTP Range `206` agar seek/pre-roll mulus |
| POST | `/api/scan` | Mulai scan `{ videoPath, fps?, conf? }` → `{ jobId }` |
| GET | `/api/scan/{jobId}/events` | Stream progres (`processedFrames`, `totalFrames`, `fps`) + insiden (SSE) |
| GET | `/api/scan/{jobId}` | Ringkasan & hasil akhir |
| DELETE | `/api/scan/{jobId}` | Batalkan pemindaian |
| GET | `/snapshots/{file}` | Gambar bukti snapshot |

Tipe TypeScript (selaras dengan kontrak `rules.py` & `reporter.py`):

```ts
export type RawEventType = "THEFT_REMOVAL" | "LOITERING" | "INTRUSION";
export type EventSeverity = "danger" | "warning" | "info";

export interface Incident {
  id: string;
  timestamp: string;        // format "HH:MM:SS"
  timestampSec: number;     // detik dari awal video (seek pakai Math.max(0, timestampSec - 5))
  eventType: RawEventType;
  eventLabel: string;       // mis. "Indikasi Pencurian"
  severity: EventSeverity;
  targetObject: string;     // mis. "motorcycle", "backpack", "person"
  targetId: number | null;
  personId: number | null;
  snapshotUrl: string;
}

export interface ScanStatus {
  jobId: string;
  state: "idle" | "running" | "done" | "error" | "cancelled";
  progress: number;         // 0..1
  processedFrames: number;
  totalFrames: number;
  fps?: number;
  error?: string;
}
```

Catatan: bind FastAPI ke `127.0.0.1` (bukan `0.0.0.0`) agar akses path lokal & `/api/video` tidak terbuka ke jaringan luar.

---

## 8. Design Tokens (Tailwind)

**Tailwind v4** — `app/globals.css`:

```css
@import "tailwindcss";

@theme {
  --color-bg: #0F172A;
  --color-surface: #1E293B;
  --color-surface-2: #273449;
  --color-border: #334155;
  --color-interactive: #64748B;
  --color-interactive-hover: #748399;
  --color-accent: #38BDF8;
  --color-fg: #F8FAFC;
  --color-muted: #94A3B8;
  --color-danger: #EF4444;
  --color-warning: #F59E0B;
  --color-success: #22C55E;

  --font-sans: var(--font-inter), system-ui, sans-serif;
  --font-mono: var(--font-jetbrains), ui-monospace, monospace;
}

body { background: var(--color-bg); color: var(--color-fg); }
```

**Tailwind v3** — `tailwind.config.ts`: taruh nilai yang sama di `theme.extend.colors` (`bg`, `surface`, `border`, `interactive`, `accent`, `fg`, `muted`, `danger`, `warning`, `success`).

Contoh pemakaian: `bg-bg text-fg`, `bg-surface border border-border rounded-xl`, `bg-interactive hover:bg-interactive-hover`.

---

## 9. Struktur Folder (Next.js App Router)

```
web/
├─ app/
│  ├─ layout.tsx          # font, tema
│  ├─ page.tsx            # dashboard
│  └─ globals.css
├─ components/
│  ├─ Header.tsx
│  ├─ VideoPanel.tsx      # player + timeline marker
│  ├─ IncidentTable.tsx
│  ├─ EventBadge.tsx
│  ├─ ScanProgress.tsx
│  └─ SnapshotModal.tsx
├─ lib/
│  ├─ api.ts              # fetch + SSE
│  ├─ format.ts           # detik → mm:ss
│  └─ types.ts
└─ hooks/
   └─ useScan.ts
```

Gunakan satu `videoRef` yang dibagikan (context atau prop) agar tabel & timeline bisa `seek(sec)`.

---

## 10. Aksesibilitas

- Kontras teks minimal 4,5:1 (`#F8FAFC` di `#0F172A` ≈ 17:1; `#94A3B8` di `#0F172A` ≈ 6:1).
- Jangan andalkan warna saja: badge selalu disertai teks/ikon.
- `alt` pada snapshot: "Snapshot insiden pada 00:01:23".
- Modal: focus trap, `Esc` menutup, kembalikan fokus ke pemicu.
- Target klik minimal 36×36 px.

---

## 11. Checklist Implementasi

- [ ] Setup Next.js + TS + Tailwind, pasang token & font
- [ ] Komponen dasar: Button, Badge, Card
- [ ] FastAPI: `/api/pick-file`, `/api/video` (HTTP Range 206), `/api/scan`, SSE, static snapshots, CORS (`127.0.0.1`)
- [ ] VideoPanel + pre-roll seek (`-5 detik`) & fallback preview lokal
- [ ] IncidentTable terhubung ke stream (`Indikasi Pencurian`, `Mondar-Mandir Mencurigakan`, `Penyusupan Area Terlarang`)
- [ ] Timeline marker + modal snapshot
- [ ] State: idle / scanning / done / error / backend mati
- [ ] Uji kontras, navigasi keyboard, & static export 1-port untuk mode demo
