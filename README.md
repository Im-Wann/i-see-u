# i-see-u

**i-see-u** adalah sistem penyaring rekaman CCTV berbasis Computer Vision (YOLOv8 + ByteTrack + OpenCV) untuk memindai video berdurasi panjang secara lokal. Sistem melewati bagian video yang sepi, mendeteksi objek penting (orang, kendaraan, tas), menyaring momen kejadian, dan menyajikannya lengkap dengan bukti snapshot serta pemutar video interaktif.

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
cd i-see-u
cd web
npm install
npm run build
cd ..
python web_api.py
```
