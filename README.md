<div align="center">

# 🎬 Video Generator Service

**Buat video slideshow dinamis dari campuran gambar & video, gabungkan dengan audio latar MP3.**

REST API modern + antarmuka web gaya SPA. Dibangun dengan MoviePy + FastAPI, melayani banyak request paralel dengan nama keluaran MP4 yang diacak (UUID).

[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](./LICENSE)
[![Python](https://img.shields.io/badge/python-3.10+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-REST-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![MoviePy](https://img.shields.io/badge/MoviePy-video-FF6B6B.svg)](https://zulko.github.io/moviepy/)
[![FFmpeg](https://img.shields.io/badge/FFmpeg-required-007808?logo=ffmpeg&logoColor=white)](#menjalankan-api-server)
[![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](#)
[![Status](https://img.shields.io/badge/status-aktif_maintained-success.svg)](#)
[![Stars](https://img.shields.io/github/stars/candrapwr/Video-Generator-Service?style=social&label=Star)](https://github.com/candrapwr/Video-Generator-Service/stargazers)

</div>

---

> 🌐 Bagian dari **Ekosistem Siber** — dibangun & dirawat oleh **dataSiberLab**.

Buat video slideshow dinamis dari campuran gambar dan video, gabungkan dengan audio latar MP3, dan akses seluruh proses melalui REST API modern serta antarmuka web gaya SPA. Proyek ini memanfaatkan MoviePy untuk pemrosesan media dan FastAPI untuk orkestrasi, sehingga cocok melayani banyak request secara paralel dengan nama keluaran MP4 yang diacak.

## Fitur
- Menangani gambar (PNG/JPG) dan video (MP4/MOV/AVI/MKV/WEBM) dalam satu timeline.
- Efek zoom ala Ken Burns otomatis untuk gambar diam (bisa dimatikan).
- Klip video dipotong atau di-loop agar panjangnya mengikuti pembagian durasi audio.
- Sinkronisasi audio MP3 dengan deteksi durasi otomatis.
- RESTful API menerima unggahan, mengantrikan proses, dan menyediakan status serta tautan unduhan.
- Antarmuka web satu halaman dengan drag-and-drop, status job real-time, dan tombol unduh.
- Nama file keluaran berupa UUID acak untuk menghindari benturan ketika banyak request bersamaan.

## Prasyarat
- Python 3.10 atau lebih baru
- FFmpeg (MoviePy menggunakannya untuk encoding/decoding)

Instal dependensi Python di dalam virtual environment:

```bash
python -m pip install -r requirements.txt
```

## Penggunaan CLI
Masih bisa menjalankan generator via command line untuk kebutuhan lokal:

```bash
python make_video.py <folder_media> <file_audio> <video_output> [--fps FPS] [--resolution WIDTHxHEIGHT] [--no-zoom]
```

- `folder_media` – folder berisi gambar/video (akan diurutkan alfabetis).
- `file_audio` – jalur file MP3.
- `video_output` – nama file MP4 hasil render.
- `--fps` – frame rate, default 24.
- `--resolution` – ubah ukuran semua media ke resolusi tertentu (misal `1280x720`).
- `--no-zoom` – matikan efek zoom untuk gambar.

## Menjalankan API Server
1. Pastikan dependensi terpasang (`pip install -r requirements.txt`).
2. Jalankan FastAPI (sudah termasuk penyajian UI statis):

   ```bash
   uvicorn api_server:app --host 0.0.0.0 --port 8000
   ```

3. Buka `http://127.0.0.1:8000` di browser.

## Ringkasan REST API

### `POST /generate`
Terima unggahan multipart dan mengantrikan proses render video.

| Field         | Tipe             | Wajib | Deskripsi                                        |
| ------------- | ---------------- | ----- | ------------------------------------------------ |
| `media_files` | file (multiple)  | ya    | Gambar/video yang akan dirangkai                 |
| `audio_file`  | file             | ya    | Audio MP3 sebagai latar                          |
| `fps`         | number           | tidak | Frame rate (default 24, min 10, maks 60)         |
| `resolution`  | string           | tidak | Resolusi target `WIDTHxHEIGHT`                   |
| `no_zoom`     | boolean          | tidak | Matikan efek zoom ketika mencentang opsi         |

**Respons**
- `202 Accepted` → `{ "job_id": "<uuid>", "status": "queued" }`
- `400 Bad Request` → validasi gagal atau tipe file tidak didukung

### `GET /status/{job_id}`
Mengembalikan status job saat ini (`queued`, `processing`, `completed`, `failed`). Jika selesai, disertai `download_url`.

### `GET /download/{filename}`
Mengunduh file MP4 hasil render berdasarkan nama UUID.

### `GET /jobs`
Menampilkan semua job yang sedang dipantau (disimpan sementara di memori).

## Antarmuka Web
- Drag-and-drop banyak media + satu audio MP3.
- Atur FPS, resolusi opsional, dan toggle efek zoom.
- Pantau progres dengan badge status dan tautan unduh otomatis ketika selesai.
- Menggunakan endpoint REST yang sama, bagus sebagai contoh integrasi front-end kustom.

## Struktur Proyek
```
├── api_server.py      # FastAPI + penyajian UI statis
├── make_video.py      # Pipeline pemrosesan media (juga tersedia via CLI)
├── static/            # Asset SPA (HTML, CSS, JS)
├── outputs/           # Hasil video (nama UUID)
├── jobs_tmp/          # Folder kerja sementara per job (dibersihkan otomatis)
├── img/, sound.mp3    # Contoh aset
└── requirements.txt   # Dependensi Python
```

## Catatan Teknis
- Kompatibilitas MoviePy 1.x + Pillow ≥10 dijaga dengan shim khusus agar resize/zoom tetap berfungsi.
- Efek zoom: frame diperbesar >100%, lalu dicrop kembali ke ukuran asli supaya dimensi konsisten.
- Klip video dipotong atau diulang sehingga durasinya pas dengan slot yang dibagi dari durasi audio.
- Job berjalan di latar menggunakan `BackgroundTasks` FastAPI. Untuk skala besar, pertimbangkan worker queue (RQ/Celery) dan storage job yang persisten.
- Output disimpan di `outputs/<uuid>.mp4`, diunduh lewat `FileResponse`.
- Input sementara berada di `jobs_tmp/<job_id>/` dan dihapus setelah proses selesai.

## Lisensi

Dirilis di bawah **MIT License**. Lihat [LICENSE](./LICENSE).

---

<div align="center">

**Dibuat dengan ❤️ oleh [dataSiberLab](https://datasiber.com)**

📧 [candrapwr@datasiber.com](mailto:candrapwr@datasiber.com) · 🌐 [datasiber.com](https://datasiber.com)

Video Generator Service berguna? ⭐ Star repo-nya!

</div>

<!-- repo: Video-Generator-Service · dataSiberLab · 2026 -->

<!-- updated: 2026-07-28T13:50:48Z -->
