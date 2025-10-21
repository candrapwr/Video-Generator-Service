from moviepy.editor import ImageClip, AudioFileClip, VideoFileClip, concatenate_videoclips
from PIL import Image
import numpy as np
import os
import sys
import argparse
import moviepy  # Untuk cek versi

# Konstanta filter LANCZOS lintas versi Pillow (>=10 tidak punya Image.ANTIALIAS)
if hasattr(Image, "Resampling"):
    LANCZOS_FILTER = Image.Resampling.LANCZOS
else:
    LANCZOS_FILTER = Image.LANCZOS

# MoviePy 1.x masih mengakses Image.ANTIALIAS yang dihapus di Pillow 10; alias kembali.
if not hasattr(Image, "ANTIALIAS"):
    Image.ANTIALIAS = LANCZOS_FILTER

def resize_image(image_path, resolution=None):
    """Mengubah ukuran gambar ke resolusi tertentu jika diberikan."""
    img = Image.open(image_path)
    if resolution:
        img = img.resize(resolution, LANCZOS_FILTER)
    return img

def create_zoom_effect(clip, duration, zoom_factor=1.2):
    """Membuat efek zoom-in dengan menjaga ukuran frame konstan."""
    original_w, original_h = clip.size

    def apply_zoom(get_frame, t):
        frame = get_frame(t)
        zoom_scale = 1 + (t / duration) * (zoom_factor - 1)
        new_w = max(original_w, int(original_w * zoom_scale))
        new_h = max(original_h, int(original_h * zoom_scale))

        pil_frame = Image.fromarray(frame)
        resized = pil_frame.resize((new_w, new_h), LANCZOS_FILTER)

        left = max(0, (new_w - original_w) // 2)
        top = max(0, (new_h - original_h) // 2)
        cropped = resized.crop((left, top, left + original_w, top + original_h))
        return np.array(cropped)

    return clip.fl(apply_zoom, keep_duration=True)

def adjust_video_duration(clip, target_duration):
    """Menyesuaikan durasi clip video ke target dengan trim atau loop."""
    if clip.duration > target_duration:
        clip = clip.subclip(0, target_duration)
    elif clip.duration < target_duration:
        clip = clip.loop(duration=target_duration)
    return clip.set_duration(target_duration)

def create_video(image_folder, audio_file, output_path, fps=24, resolution=None, no_zoom=False):
    # Cek versi MoviePy
    print(f"MoviePy version: {moviepy.__version__}")
    if moviepy.__version__.startswith('2.'):
        print("MoviePy v2.x terdeteksi. Kode dioptimalkan untuk v1.x, tapi tetap berfungsi.")

    # Load audio dan dapatkan durasi
    try:
        audio = AudioFileClip(audio_file)
        audio_duration = audio.duration
        print(f"Durasi audio: {audio_duration:.2f} detik")
    except Exception as e:
        print(f"Error membaca file audio: {e}")
        sys.exit(1)

    image_exts = (".png", ".jpg", ".jpeg")
    video_exts = (".mp4", ".mov", ".avi", ".mkv", ".webm")
    assets = []
    for entry in sorted(os.listdir(image_folder)):
        path = os.path.join(image_folder, entry)
        if not os.path.isfile(path):
            continue
        lower = entry.lower()
        if lower.endswith(image_exts):
            assets.append({"type": "image", "path": path})
        elif lower.endswith(video_exts):
            assets.append({"type": "video", "path": path})

    if not assets:
        print("Tidak ada gambar/video ditemukan di folder.")
        sys.exit(1)

    num_assets = len(assets)
    print(f"Jumlah media: {num_assets} (gambar/video)")

    # Proses gambar ke resolusi yang diinginkan (jika ada)
    temp_image_files = []
    if resolution:
        print(f"Mengubah ukuran gambar ke resolusi: {resolution}")
        for idx, asset in enumerate(assets):
            if asset["type"] != "image":
                continue
            resized_img = resize_image(asset["path"], resolution)
            temp_path = f"temp_resized_{idx}.jpg"
            resized_img.save(temp_path, quality=95)
            temp_image_files.append(temp_path)
            asset["path"] = temp_path

    # Buat clip video berdasarkan jumlah gambar
    clips = []
    if num_assets == 1:
        asset = assets[0]
        if asset["type"] == "image":
            clip = ImageClip(asset["path"], duration=audio_duration)
            if not no_zoom:
                clip = create_zoom_effect(clip, audio_duration)
            clips.append(clip)
            print("Mode: Satu gambar statis (dengan zoom jika aktif).")
        else:
            clip = VideoFileClip(asset["path"]).without_audio()
            if resolution:
                clip = clip.resize(newsize=resolution)
            clip = adjust_video_duration(clip, audio_duration)
            clips.append(clip)
            print("Mode: Satu video (disesuaikan durasi ke audio).")
    else:
        # Slideshow: Durasi per gambar dibagi rata
        duration_per_asset = audio_duration / num_assets
        print(f"Durasi per media: {duration_per_asset:.2f} detik")
        for asset in assets:
            if asset["type"] == "image":
                subclip = ImageClip(asset["path"], duration=duration_per_asset)
                if not no_zoom:
                    subclip = create_zoom_effect(subclip, duration_per_asset)
            else:
                subclip = VideoFileClip(asset["path"]).without_audio()
                if resolution:
                    subclip = subclip.resize(newsize=resolution)
                subclip = adjust_video_duration(subclip, duration_per_asset)
            clips.append(subclip)
        print("Mode: Slideshow campuran (zoom hanya untuk gambar).")

    # Gabungkan clip (jika lebih dari satu)
    final_clip = concatenate_videoclips(clips, method="compose") if len(clips) > 1 else clips[0]

    # Tambahkan audio
    final_clip = final_clip.set_audio(audio)

    # Simpan video
    try:
        print("Rendering video... (ini bisa memakan waktu 20-60 detik untuk 1 menit video)")
        final_clip.write_videofile(output_path, codec="libx264", fps=fps, audio_codec="aac")
        print(f"Video berhasil disimpan di: {output_path}")
    except Exception as e:
        print(f"Error saat menyimpan video: {e}")
        sys.exit(1)

    # Bersihkan file sementara (jika ada)
    for temp_file in temp_image_files:
        if os.path.exists(temp_file):
            os.remove(temp_file)

    # Tutup clip untuk mengosongkan memori
    final_clip.close()
    audio.close()
    for clip in clips:
        clip.close()

def main():
    parser = argparse.ArgumentParser(description="Buat video dari gambar dan audio MP3 (MoviePy v1.x compatible).")
    parser.add_argument("image_folder", help="Folder berisi gambar (PNG/JPG/JPEG)")
    parser.add_argument("audio_file", help="File audio (MP3)")
    parser.add_argument("output_path", help="Nama file output video (MP4)")
    parser.add_argument("--fps", type=int, default=24, help="Frame rate video (default: 24)")
    parser.add_argument("--resolution", type=str, help="Resolusi output (format: WIDTHxHEIGHT, misal: 1280x720)")
    parser.add_argument("--no-zoom", action="store_true", help="Nonaktifkan animasi zoom-in")

    args = parser.parse_args()

    # Parse resolusi jika diberikan
    resolution = None
    if args.resolution:
        try:
            width, height = map(int, args.resolution.split('x'))
            resolution = (width, height)
        except ValueError:
            print("Error: Resolusi harus dalam format WIDTHxHEIGHT (misal: 1280x720)")
            sys.exit(1)

    # Jalankan pembuatan video
    create_video(args.image_folder, args.audio_file, args.output_path, args.fps, resolution, args.no_zoom)

if __name__ == "__main__":
    main()
