"""
MediaTools - MP4 to MP3 converter + YouTube/Spotify playlist downloader.
Strategi: exe utama ringan, tools eksternal (yt-dlp, spotdl, ffmpeg)
didownload otomatis ke AppData/MediaTools/tools saat pertama buka.
"""

import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk, scrolledtext
import threading
import os
import sys
import subprocess
import urllib.request
import urllib.error
import urllib.parse
import base64
import io
import json
import zipfile
import shutil
import re
import webbrowser

import phonesync
import updater

try:
    from mutagen.id3 import (ID3, TIT2, TPE1, TPE2, TALB, TRCK, TDRC, TCON, APIC,
                             ID3NoHeaderError)
    HAS_MUTAGEN = True
except ImportError:
    HAS_MUTAGEN = False

try:
    from PIL import Image, ImageTk
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

# ── Konstanta ────────────────────────────────────────────────────────────────

APP_DIR = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "MediaTools")
TOOLS_DIR = os.path.join(APP_DIR, "tools")
CONFIG_PATH = os.path.join(APP_DIR, "config.json")
os.makedirs(TOOLS_DIR, exist_ok=True)

HEADERS = {"User-Agent": "MediaTools/1.0 (github.com/yt-dlp/yt-dlp)"}

APP_VERSION = "1.5.0"
SAWERIA_URL = "https://saweria.co/sandymind"
WEBSITE_URL = "https://sandymind.my.id"

SM_BG      = "#FFFFFF"
SM_YELLOW  = "#FFE600"
SM_BLACK   = "#111111"
SM_GREY    = "#F5F5F5"
SM_DGREY   = "#CCCCCC"
SM_GREEN   = "#16a34a"
SM_RED     = "#dc2626"
SM_FONT    = "Segoe UI"

# Tanpa CMD window, dan paksa output tools (spotdl/yt-dlp) ke UTF-8: tanpa ini
# judul lagu non-Latin (Korea, Jepang, dll) membuat spotdl crash di encoding cp1252.
PROC_KW: dict = {
    "env": dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8",
                NO_COLOR="1", TERM="dumb"),
    **({"creationflags": subprocess.CREATE_NO_WINDOW} if sys.platform == "win32" else {}),
}

# Jumlah proses yang sedang berjalan; ganti bahasa ditolak selama > 0
BUSY = [0]


def resource_path(name):
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, name)


# ── Bahasa / Language ────────────────────────────────────────────────────────

LANGS = {"en": "English", "id": "Indonesia"}

STRINGS = {
    "en": {
        "by": "by Sandy Mind",
        "about": "About",
        "app_desc": "Convert MP4 to MP3, download videos & playlists\nfrom YouTube and Spotify — right from your desktop.",
        "checking": "Checking connection…",
        "offline": "Offline / no connection",
        "support": "☕  Support via Saweria",
        "support_qris": "▦  Support via QRIS",
        "qris_title": "Support Sandy Mind via QRIS",
        "qris_hint": "Scan with any bank or e-wallet app (GoPay, OVO, DANA, ShopeePay, m-banking).\nAny amount is appreciated — thank you! 🙏",
        "open_app": "Open App →",
        "close": "Close",
        "busy_t": "Task running",
        "busy": "Wait for the current task to finish before changing the language.",
        # phone sync
        "tab_sync": "  Sync  ",
        "sync_heading": "Sync music with your phone and other PCs",
        "sync_sub": "Put MP3, FLAC, WAV, M4A, AAC, OGG or OPUS files in the folder below, then press Sync.\nAll devices must be on the same network.",
        "sync_folder": "Music folder:",
        "sync_none": "(not chosen yet)",
        "sync_on": "Allow my devices to sync",
        "sync_receive": "Accept new songs from them into this folder",
        "sync_pair": "In SkinPlayer: Settings → PC sync → Scan QR.\nOn another PC: MediaTools → Sync → Add PC.\nCode of this PC:",
        "sync_addr": "PC address: {ip}",
        "sync_newcode": "New code (unpairs all devices)",
        "sync_newcode_q": "Phones and PCs already paired will need the new code. Continue?",
        "sync_btn": "⟳  Sync phone",
        "sync_off": "Off. Choose a music folder to start.",
        "sync_count": "{n} songs in the folder",
        "sync_wait_phone": "Waiting for a phone. Open SkinPlayer on the phone.",
        "sync_connected": "✓ Connected: {dev}",
        "sync_sent": "Sync requested. Check your phone.",
        "sync_sent_later": "Sync requested. It starts when SkinPlayer is opened on the phone.",
        "sync_r_asking": "{dev}: waiting for approval on the phone ({n} to the phone, {up} to this PC)",
        "sync_r_running": "{dev}: copying ({n} from this PC, {up} to this PC)…",
        "sync_r_uptodate": "✓ {dev}: already up to date",
        "sync_r_done": "✓ {dev}: {ok} songs copied from this PC, {up} to this PC",
        "sync_r_failed": "{dev}: {ok} songs copied from this PC, {up} to this PC, {fail} failed. Sync again to retry.",
        "sync_r_declined": "{dev}: not now",
        "sync_err": "Sync could not start: {err}\nIs MediaTools already open in another window?",
        "upd_btn": "⬆  Update to v{v}",
        "upd_avail": "⬆ v{v} is available. Click to update",
        "upd_latest": "✓ You have the latest version",
        "upd_ask": "Update MediaTools from v{old} to v{v} ({mb} MB)?\n\nIt downloads, then MediaTools restarts by itself. Settings are kept. Unsaved changes in the Tag Editor are lost.",
        "upd_busy": "Wait for the current task to finish, then update.",
        "upd_title": "Updating MediaTools",
        "upd_down": "Downloading v{v}…  {p}%",
        "upd_restart": "Restarting…",
        "upd_cancel": "Cancel",
        "upd_failed": "The update failed. MediaTools was not changed.\n\n{err}",
        "upd_source": "Running from source: update with git pull.",
        "sync_no_qr": "QR not available; type the code instead.",
        "pc_heading": "Other PCs",
        "pc_add": "+ Add PC",
        "pc_add_t": "Add a PC",
        "pc_none": "None yet. Click Add PC, then type the code shown in MediaTools on the other PC.",
        "pc_add_q": "On the other PC, open MediaTools → Sync and choose a music folder.\nThen type the code shown there:",
        "pc_bad_code": "That isn't a valid code. It has 16 characters, like ABCD-EFGH-JKLM-NPQR.",
        "pc_searching": "Looking for the PC on the network…",
        "pc_ip_q": "Couldn't find that PC automatically. Check the code, or type\nthe PC address shown there (for example 192.168.1.20):",
        "pc_added": "Added. Press Sync to start.",
        "pc_sync": "⟳  Sync",
        "pc_stop": "Stop",
        "pc_remove": "Remove",
        "pc_remove_q": "Remove {name} from the list? No songs are deleted.",
        "pc_need_folder": "Choose a music folder on this PC first.",
        "pc_connecting": "Connecting…",
        "pc_comparing": "Comparing songs…",
        "pc_progress": "{i}/{n}  {name}",
        "pc_done": "✓ {got} songs received, {sent} sent",
        "pc_uptodate": "✓ Already up to date",
        "pc_failed": "{got} received, {sent} sent, {fail} failed. Sync again to retry.",
        "pc_stopped": "Stopped. {got} received, {sent} sent.",
        "pc_blocked": " · that PC doesn't accept songs",
        "pc_e_offline": "Not reachable. Is MediaTools open there, with sync allowed?",
        "pc_e_pairing": "The code was rejected. Remove this PC and add it with the new code.",
        "pc_e_folder": "The music folder on that PC can't be found.",
        "pc_e_nofolder": "The music folder on this PC can't be found.",
        "pc_e_self": "That is this PC's own code. Type the code from the other PC.",
        "pc_e_reply": "Unexpected answer from that PC. Update MediaTools on both PCs.",
        # setup
        "setup_heading": "First-time Setup",
        "setup_desc": "The app will download these tools to:\n{dir}",
        "required": "(required)",
        "optional": "(optional)",
        "installed": "Installed",
        "not_downloaded": "Not downloaded",
        "dl_spotdl": "Also download spotdl (for Spotify playlists)",
        "start_download": "Start Download",
        "continue_ready": "Continue (all set)",
        "done_check": "Done ✓",
        "failed_x": "Failed ✗",
        "dl_tool_failed": "Failed to download {key}:\n{err}",
        "all_ready": "All tools ready!",
        "finding_latest": "Looking for the latest {name}…",
        "downloading_file": "Downloading {name}…",
        "extracting": "Extracting ffmpeg.exe…",
        "desc_ytdlp": "YouTube Downloader",
        "desc_ffmpeg": "Audio/Video Converter",
        "desc_spotdl": "Spotify Downloader",
        # common
        "error": "Error",
        "success": "Success",
        "save_to": "Save to:",
        "change": "Change",
        "done": "Done!",
        "failed": "Failed.",
        "starting": "Starting…",
        "stopped": "Stopped.",
        "ffmpeg_missing_t": "ffmpeg not found",
        "ffmpeg_missing": "ffmpeg is not installed.\nOpen the Setup tab to download it.",
        "ytdlp_missing_t": "yt-dlp not found",
        "ytdlp_missing": "Open the Setup tab to download yt-dlp.",
        "spotdl_missing_t": "spotdl not found",
        "spotdl_missing": "Open the Setup tab → tick spotdl → download.",
        # converter
        "conv_heading": "Convert .mp4 files to .mp3",
        "conv_sub": "Pick an MP4 file from your computer.",
        "no_file": "No file selected.",
        "pick_mp4": "Choose MP4 file",
        "converting": "Converting…",
        "done_path": "Done!\n{path}",
        "saved_to": "Saved to:\n{path}",
        "convert_failed": "Conversion failed.",
        "conv_btn": "Choose MP4 File & Convert",
        # youtube
        "yt_url": "YouTube URL:",
        "format": "Format:",
        "fmt_mp3": "MP3 (audio)",
        "fmt_720": "MP4 720p",
        "fmt_best": "MP4 best",
        "empty_url_t": "Empty URL",
        "empty_url": "Enter a YouTube URL.",
        "dl_failed": "Download failed. Check the URL and try again.",
        "fetching_meta": "Fetching metadata…",
        "done_named": "Done! {name}",
        "saved_file": "Saved:\n{path}",
        "download_btn": "⬇  Download",
        # playlist
        "pl_url": "Paste a playlist URL (YouTube or Spotify):",
        "detected_spotify": "Detected: Spotify Playlist",
        "detected_youtube": "Detected: YouTube Playlist",
        "invalid_url_t": "Invalid URL",
        "invalid_url": "Enter a YouTube or Spotify playlist URL.",
        "stopping": "Stopping…",
        "download_all": "⬇  Download All",
        "stop": "⏹  Stop",
        "reading_pl": "Reading playlist tracks…",
        "no_tracks": "No tracks found.",
        "pl_info": "Playlist: {album}  ({n} tracks)",
        "file_missing": "[{i}/{n}] ✗ File not found: {t}",
        "pl_summary": "Done: {ok} downloaded, {skip} skipped, {err} failed out of {n} tracks.",
        "skipped_line": "[{i}/{n}] ↷ Already exists, skipped: {name}",
        "pl_saved": "\n✓ {ok}/{n} tracks saved to: {folder}",
        "sp_start": "Starting Spotify playlist download…",
        "sp_saved": "\n✓ Saved to: {folder}",
        "failed_header": "✗ {n} song(s) failed to download:",
        "retry_failed": "↻  Retry Failed ({n})",
        "retrying_failed": "Retrying {n} failed song(s)…",
        "all_ok": "✓ All songs are in the folder.",
        "sp_retry": "\n↻ {n} download(s) failed (YouTube rate limit). Retrying in 20 seconds… (pass {a}/{m})",
        # setup tab
        "tools_loc": "Tools location:",
        "available": "Available ✓",
        "missing": "Not installed",
        "update": "Update",
        "install": "Install",
        "preparing": "Preparing {key}…",
        "installed_ok": "{key} installed ✓",
        "fail_prefix": "Failed: {err}",
        "tab_setup": "  ⚙ Setup  ",
        "np_btn": "🎵 Now Playing",
        "np_detecting": "Detecting the song playing on this PC…",
        "np_none": "No song is playing. Play a song in Spotify, YouTube Music or another player, then try again.",
        "np_failed": "Couldn't read the song that's playing: {err}",
        "np_searching": "🎵 {song}  (from {app})\nSearching YouTube Music…",
        "np_found": "🎵 {song}  (from {app})\n✓ Found on YouTube Music: {match} — click Download.",
        "np_not_found": "🎵 {song}  (from {app})\nNot found on YouTube Music. Paste a link manually.",
        "np_exists": "🎵 {song}  (from {app})\n✓ Found on YouTube Music: {match}\nNote: “{name}” is already in the folder — downloading replaces it.",
        "tab_tags": "  Tag Editor  ",
        "tag_add_files": "+ Files",
        "tag_add_folder": "+ Folder",
        "tag_missing_hint": "● = missing tags",
        "tag_title": "Title",
        "tag_artist": "Artist",
        "tag_album": "Album",
        "tag_albumartist": "Album artist",
        "tag_track": "Track #",
        "tag_year": "Year",
        "tag_genre": "Genre",
        "tag_no_cover": "No cover",
        "tag_cover_change": "Change",
        "tag_cover_remove": "Remove",
        "tag_search": "🔍 Search Online",
        "tag_results_hint": "Click a result to fill in all fields (and the cover).",
        "tag_rename": "Rename file to “Artist - Title.mp3”",
        "tag_save": "💾  Save",
        "tag_start_hint": "Add MP3 files or a folder to start.",
        "tag_searching": "Searching online…",
        "tag_auto_filled": "Missing tags filled from iTunes — check them, then click Save.",
        "tag_complete": "Tags are complete.",
        "tag_no_results": "No results online. Edit the search text and try again.",
        "tag_search_failed": "Online search failed: {err}",
        "tag_applied": "Result applied — check the fields, then click Save.",
        "tag_unsaved_status": "Unsaved changes.",
        "tag_saved": "Saved ✓  {name}",
        "tag_unsaved_t": "Unsaved changes",
        "tag_unsaved": "Save the changes to this file first?",
        "tag_save_failed": "Could not save the file:\n{err}\n\nIf it's open in a music player, close it and try again.",
        "tag_read_failed": "Could not read tags: {err}",
        "tag_exists": "A file with that name already exists:\n{name}",
        "tag_pick_image": "Choose cover image",
        "tag_pick_mp3": "Choose MP3 files",
    },
    "id": {
        # phone sync
        "tab_sync": "  Sync  ",
        "sync_heading": "Sync musik dengan HP dan PC lain",
        "sync_sub": "Taruh file MP3, FLAC, WAV, M4A, AAC, OGG atau OPUS di folder ini, lalu tekan Sync.\nSemua perangkat harus di jaringan yang sama.",
        "sync_folder": "Folder musik:",
        "sync_none": "(belum dipilih)",
        "sync_on": "Izinkan perangkat saya sync",
        "sync_receive": "Terima lagu baru dari perangkat itu ke folder ini",
        "sync_pair": "Di SkinPlayer: Setelan → Sync PC → Pindai QR.\nDi PC lain: MediaTools → Sync → Tambah PC.\nKode PC ini:",
        "sync_addr": "Alamat PC: {ip}",
        "sync_newcode": "Kode baru (putuskan semua perangkat)",
        "sync_newcode_q": "HP dan PC yang sudah terhubung harus memakai kode baru. Lanjutkan?",
        "sync_btn": "⟳  Sync HP",
        "sync_off": "Mati. Pilih folder musik untuk mulai.",
        "sync_count": "{n} lagu di folder",
        "sync_wait_phone": "Menunggu HP. Buka SkinPlayer di HP.",
        "sync_connected": "✓ Terhubung: {dev}",
        "sync_sent": "Permintaan sync terkirim. Cek HP Anda.",
        "sync_sent_later": "Permintaan sync disimpan. Mulai saat SkinPlayer dibuka di HP.",
        "sync_r_asking": "{dev}: menunggu persetujuan di HP ({n} lagu ke HP, {up} ke PC ini)",
        "sync_r_running": "{dev}: menyalin ({n} lagu dari PC ini, {up} ke PC ini)…",
        "sync_r_uptodate": "✓ {dev}: sudah sama, tidak ada yang baru",
        "sync_r_done": "✓ {dev}: {ok} lagu disalin dari PC ini, {up} ke PC ini",
        "sync_r_failed": "{dev}: {ok} lagu disalin dari PC ini, {up} ke PC ini, {fail} gagal. Sync lagi untuk mengulang.",
        "sync_r_declined": "{dev}: nanti saja",
        "sync_err": "Sync tidak bisa dimulai: {err}\nApakah MediaTools sudah terbuka di jendela lain?",
        "upd_btn": "⬆  Update ke v{v}",
        "upd_avail": "⬆ v{v} tersedia. Klik untuk update",
        "upd_latest": "✓ Sudah versi terbaru",
        "upd_ask": "Update MediaTools dari v{old} ke v{v} ({mb} MB)?\n\nSetelah diunduh, MediaTools terbuka ulang sendiri. Pengaturan tetap tersimpan. Perubahan di Edit Tag yang belum disimpan akan hilang.",
        "upd_busy": "Tunggu proses yang sedang berjalan selesai, lalu update.",
        "upd_title": "Update MediaTools",
        "upd_down": "Mengunduh v{v}…  {p}%",
        "upd_restart": "Membuka ulang…",
        "upd_cancel": "Batal",
        "upd_failed": "Update gagal. MediaTools tidak berubah.\n\n{err}",
        "upd_source": "Dijalankan dari source: update dengan git pull.",
        "sync_no_qr": "QR tidak tersedia; ketik kodenya saja.",
        "pc_heading": "PC lain",
        "pc_add": "+ Tambah PC",
        "pc_add_t": "Tambah PC",
        "pc_none": "Belum ada. Klik Tambah PC, lalu ketik kode yang tampil di MediaTools PC lain.",
        "pc_add_q": "Di PC lain, buka MediaTools → Sync dan pilih folder musik.\nLalu ketik kode yang tampil di sana:",
        "pc_bad_code": "Kode tidak valid. Kodenya 16 karakter, contoh ABCD-EFGH-JKLM-NPQR.",
        "pc_searching": "Mencari PC di jaringan…",
        "pc_ip_q": "PC itu tidak ditemukan otomatis. Periksa kodenya, atau ketik\nalamat PC yang tampil di sana (contoh 192.168.1.20):",
        "pc_added": "Ditambahkan. Tekan Sync untuk mulai.",
        "pc_sync": "⟳  Sync",
        "pc_stop": "Stop",
        "pc_remove": "Hapus",
        "pc_remove_q": "Hapus {name} dari daftar? Tidak ada lagu yang dihapus.",
        "pc_need_folder": "Pilih folder musik di PC ini dulu.",
        "pc_connecting": "Menghubungkan…",
        "pc_comparing": "Membandingkan lagu…",
        "pc_progress": "{i}/{n}  {name}",
        "pc_done": "✓ {got} lagu diterima, {sent} dikirim",
        "pc_uptodate": "✓ Sudah sama, tidak ada yang baru",
        "pc_failed": "{got} diterima, {sent} dikirim, {fail} gagal. Sync lagi untuk mengulang.",
        "pc_stopped": "Dihentikan. {got} diterima, {sent} dikirim.",
        "pc_blocked": " · PC itu tidak menerima lagu",
        "pc_e_offline": "Tidak terjangkau. Apakah MediaTools terbuka di sana dan sync diizinkan?",
        "pc_e_pairing": "Kode ditolak. Hapus PC ini lalu tambahkan lagi dengan kode baru.",
        "pc_e_folder": "Folder musik di PC itu tidak ditemukan.",
        "pc_e_nofolder": "Folder musik di PC ini tidak ditemukan.",
        "pc_e_self": "Itu kode PC ini sendiri. Ketik kode dari PC lain.",
        "pc_e_reply": "Jawaban PC itu tidak dikenali. Perbarui MediaTools di kedua PC.",
        "by": "by Sandy Mind",
        "about": "Tentang",
        "app_desc": "Konversi MP4 ke MP3, download video & playlist\ndari YouTube dan Spotify — langsung dari desktop.",
        "checking": "Memeriksa koneksi…",
        "offline": "Offline / tidak ada koneksi",
        "support": "☕  Dukung via Saweria",
        "support_qris": "▦  Dukung via QRIS",
        "qris_title": "Dukung Sandy Mind via QRIS",
        "qris_hint": "Scan pakai aplikasi bank atau e-wallet apa saja (GoPay, OVO, DANA, ShopeePay, m-banking).\nBerapa pun nominalnya sangat berarti — terima kasih! 🙏",
        "open_app": "Buka Aplikasi →",
        "close": "Tutup",
        "busy_t": "Proses berjalan",
        "busy": "Tunggu proses yang sedang berjalan selesai sebelum mengganti bahasa.",
        "setup_heading": "Setup Pertama Kali",
        "setup_desc": "App akan mengunduh tools berikut ke:\n{dir}",
        "required": "(wajib)",
        "optional": "(opsional)",
        "installed": "Sudah ada",
        "not_downloaded": "Belum diunduh",
        "dl_spotdl": "Unduh spotdl juga (untuk Spotify playlist)",
        "start_download": "Mulai Download",
        "continue_ready": "Lanjut (sudah lengkap)",
        "done_check": "Selesai ✓",
        "failed_x": "Gagal ✗",
        "dl_tool_failed": "Gagal mengunduh {key}:\n{err}",
        "all_ready": "Semua tools siap!",
        "finding_latest": "Mencari versi terbaru {name}…",
        "downloading_file": "Mengunduh {name}…",
        "extracting": "Mengekstrak ffmpeg.exe…",
        "desc_ytdlp": "YouTube Downloader",
        "desc_ffmpeg": "Konverter Audio/Video",
        "desc_spotdl": "Spotify Downloader",
        "error": "Error",
        "success": "Sukses",
        "save_to": "Simpan ke:",
        "change": "Ubah",
        "done": "Selesai!",
        "failed": "Gagal.",
        "starting": "Memulai…",
        "stopped": "Dihentikan.",
        "ffmpeg_missing_t": "ffmpeg tidak ditemukan",
        "ffmpeg_missing": "ffmpeg belum diinstall.\nBuka tab Setup untuk mengunduhnya.",
        "ytdlp_missing_t": "yt-dlp tidak ditemukan",
        "ytdlp_missing": "Buka tab Setup untuk mengunduh yt-dlp.",
        "spotdl_missing_t": "spotdl tidak ditemukan",
        "spotdl_missing": "Buka tab Setup → centang spotdl → download.",
        "conv_heading": "Konversi file .mp4 menjadi .mp3",
        "conv_sub": "Pilih file MP4 dari komputer kamu.",
        "no_file": "Belum ada file dipilih.",
        "pick_mp4": "Pilih file MP4",
        "converting": "Mengonversi…",
        "done_path": "Selesai!\n{path}",
        "saved_to": "File tersimpan di:\n{path}",
        "convert_failed": "Gagal konversi.",
        "conv_btn": "Pilih File MP4 & Konversi",
        "yt_url": "URL YouTube:",
        "format": "Format:",
        "fmt_mp3": "MP3 (audio)",
        "fmt_720": "MP4 720p",
        "fmt_best": "MP4 terbaik",
        "empty_url_t": "URL kosong",
        "empty_url": "Masukkan URL YouTube.",
        "dl_failed": "Download gagal. Cek URL dan coba lagi.",
        "fetching_meta": "Mengambil metadata…",
        "done_named": "Selesai! {name}",
        "saved_file": "Tersimpan:\n{path}",
        "download_btn": "⬇  Download",
        "pl_url": "Paste URL Playlist (YouTube atau Spotify):",
        "detected_spotify": "Terdeteksi: Spotify Playlist",
        "detected_youtube": "Terdeteksi: YouTube Playlist",
        "invalid_url_t": "URL tidak valid",
        "invalid_url": "Masukkan URL playlist YouTube atau Spotify.",
        "stopping": "Menghentikan…",
        "download_all": "⬇  Download Semua",
        "stop": "⏹  Stop",
        "reading_pl": "Membaca daftar lagu playlist…",
        "no_tracks": "Tidak ada lagu ditemukan.",
        "pl_info": "Playlist: {album}  ({n} lagu)",
        "file_missing": "[{i}/{n}] ✗ File tidak ditemukan: {t}",
        "pl_summary": "Selesai: {ok} diunduh, {skip} dilewati, {err} gagal dari {n} lagu.",
        "skipped_line": "[{i}/{n}] ↷ Sudah ada, dilewati: {name}",
        "pl_saved": "\n✓ {ok}/{n} lagu tersimpan di: {folder}",
        "sp_start": "Memulai download Spotify playlist…",
        "sp_saved": "\n✓ Tersimpan di: {folder}",
        "failed_header": "✗ {n} lagu gagal diunduh:",
        "retry_failed": "↻  Ulangi yang Gagal ({n})",
        "retrying_failed": "Mengulang {n} lagu yang gagal…",
        "all_ok": "✓ Semua lagu sudah ada di folder.",
        "sp_retry": "\n↻ {n} download gagal (dibatasi YouTube). Mencoba lagi dalam 20 detik… (percobaan {a}/{m})",
        "tools_loc": "Lokasi tools:",
        "available": "Tersedia ✓",
        "missing": "Belum ada",
        "update": "Update",
        "install": "Install",
        "preparing": "Menyiapkan {key}…",
        "installed_ok": "{key} berhasil diinstall ✓",
        "fail_prefix": "Gagal: {err}",
        "tab_setup": "  ⚙ Setup  ",
        "np_btn": "🎵 Lagu Diputar",
        "np_detecting": "Mendeteksi lagu yang sedang diputar di PC ini…",
        "np_none": "Tidak ada lagu yang diputar. Putar lagu di Spotify, YouTube Music atau pemutar lain, lalu coba lagi.",
        "np_failed": "Gagal membaca lagu yang diputar: {err}",
        "np_searching": "🎵 {song}  (dari {app})\nMencari di YouTube Music…",
        "np_found": "🎵 {song}  (dari {app})\n✓ Ditemukan di YouTube Music: {match} — klik Download.",
        "np_not_found": "🎵 {song}  (dari {app})\nTidak ditemukan di YouTube Music. Tempel link secara manual.",
        "np_exists": "🎵 {song}  (dari {app})\n✓ Ditemukan di YouTube Music: {match}\nCatatan: “{name}” sudah ada di folder — download akan menggantinya.",
        "tab_tags": "  Edit Tag  ",
        "tag_add_files": "+ File",
        "tag_add_folder": "+ Folder",
        "tag_missing_hint": "● = tag belum lengkap",
        "tag_title": "Judul",
        "tag_artist": "Artis",
        "tag_album": "Album",
        "tag_albumartist": "Artis album",
        "tag_track": "No. track",
        "tag_year": "Tahun",
        "tag_genre": "Genre",
        "tag_no_cover": "Tanpa cover",
        "tag_cover_change": "Ganti",
        "tag_cover_remove": "Hapus",
        "tag_search": "🔍 Cari Online",
        "tag_results_hint": "Klik hasil untuk mengisi semua kolom (dan cover).",
        "tag_rename": "Ganti nama file jadi “Artis - Judul.mp3”",
        "tag_save": "💾  Simpan",
        "tag_start_hint": "Tambahkan file MP3 atau folder untuk mulai.",
        "tag_searching": "Mencari online…",
        "tag_auto_filled": "Tag yang kosong diisi dari iTunes — cek dulu, lalu klik Simpan.",
        "tag_complete": "Tag sudah lengkap.",
        "tag_no_results": "Tidak ada hasil online. Ubah kata kunci lalu coba lagi.",
        "tag_search_failed": "Pencarian online gagal: {err}",
        "tag_applied": "Hasil dipakai — cek kolomnya, lalu klik Simpan.",
        "tag_unsaved_status": "Ada perubahan yang belum disimpan.",
        "tag_saved": "Tersimpan ✓  {name}",
        "tag_unsaved_t": "Perubahan belum disimpan",
        "tag_unsaved": "Simpan perubahan file ini dulu?",
        "tag_save_failed": "File tidak bisa disimpan:\n{err}\n\nKalau sedang dibuka di pemutar musik, tutup dulu lalu coba lagi.",
        "tag_read_failed": "Gagal membaca tag: {err}",
        "tag_exists": "Sudah ada file dengan nama itu:\n{name}",
        "tag_pick_image": "Pilih gambar cover",
        "tag_pick_mp3": "Pilih file MP3",
    },
}


def load_config():
    try:
        with open(CONFIG_PATH, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_config(cfg):
    try:
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2)
    except Exception:
        pass


CONFIG = load_config()
LANG = [CONFIG.get("lang") if CONFIG.get("lang") in STRINGS else "en"]


def T(key, **kw):
    s = STRINGS[LANG[0]].get(key) or STRINGS["en"][key]
    return s.format(**kw) if kw else s


# ── Tool binary helpers ──────────────────────────────────────────────────────

def _tool(name):
    return os.path.join(TOOLS_DIR, name)


def ffmpeg_bin():
    local = _tool("ffmpeg.exe")
    if os.path.isfile(local):
        return local
    return shutil.which("ffmpeg")


def ytdlp_bin():
    return _tool("yt-dlp.exe")


def spotdl_bin():
    return _tool("spotdl.exe")


# ── Metadata helpers ─────────────────────────────────────────────────────────

def _clean_artist(name):
    name = re.sub(r'\s*VEVO$', '', name, flags=re.I)
    name = re.sub(r'\s*-\s*Topic$', '', name, flags=re.I)
    name = re.sub(r'\s*Official$', '', name, flags=re.I)
    name = re.sub(r'\s*Music$', '', name, flags=re.I)
    return name.strip()


def _safe_filename(s):
    s = re.sub(r'[\\/:*?"<>|]', '_', s)
    s = re.sub(r'\s+', ' ', s).strip('. ')
    return s[:180]


def _get_yt_info(url):
    result = subprocess.run(
        [ytdlp_bin(), "--dump-json", "--no-playlist", "--quiet", url],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        **PROC_KW
    )
    if result.returncode != 0 or not result.stdout.strip():
        return {}
    try:
        return json.loads(result.stdout.strip().splitlines()[-1])
    except Exception:
        return {}


def _fetch_thumbnail(url):
    try:
        req = urllib.request.Request(url, headers=HEADERS)
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.read()
    except Exception:
        return None


def _set_mp3_tags(filepath, title, artist, album, track_num=None, track_total=None, thumb_url=None):
    if not HAS_MUTAGEN:
        return
    try:
        try:
            tags = ID3(filepath)
        except ID3NoHeaderError:
            tags = ID3()
        tags.delall("TIT2"); tags.add(TIT2(encoding=3, text=title))
        tags.delall("TPE1"); tags.add(TPE1(encoding=3, text=artist))
        tags.delall("TALB"); tags.add(TALB(encoding=3, text=album))
        if track_num:
            trck = f"{track_num}/{track_total}" if track_total else str(track_num)
            tags.delall("TRCK"); tags.add(TRCK(encoding=3, text=trck))
        if thumb_url:
            img_data = _fetch_thumbnail(thumb_url)
            if img_data:
                mime = "image/jpeg" if thumb_url.lower().endswith((".jpg", ".jpeg")) else "image/png"
                tags.delall("APIC")
                tags.add(APIC(encoding=3, mime=mime, type=3, desc="Cover", data=img_data))
        tags.save(filepath, v2_version=3)
    except Exception:
        pass


# ── Status tools ─────────────────────────────────────────────────────────────

def tools_status():
    ff = ffmpeg_bin()
    return {
        "yt-dlp":  (os.path.isfile(ytdlp_bin()), ytdlp_bin()),
        "ffmpeg":  (ff is not None, ff or _tool("ffmpeg.exe")),
        "spotdl":  (os.path.isfile(spotdl_bin()), spotdl_bin()),
    }


def all_core_ready():
    s = tools_status()
    return s["yt-dlp"][0] and s["ffmpeg"][0]


# ── Download helpers ─────────────────────────────────────────────────────────

def _gh_latest_asset(repo, asset_pattern):
    api = f"https://api.github.com/repos/{repo}/releases/latest"
    req = urllib.request.Request(api, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=20) as r:
        data = json.loads(r.read())
    for asset in data.get("assets", []):
        if re.search(asset_pattern, asset["name"], re.I):
            return asset["browser_download_url"], asset["name"], asset["size"]
    raise RuntimeError(f"Asset '{asset_pattern}' not found in {repo}")


def _download_file(url, dest_path, on_progress=None):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=60) as r:
        total = int(r.headers.get("Content-Length", 0))
        downloaded = 0
        with open(dest_path, "wb") as f:
            while True:
                chunk = r.read(65536)
                if not chunk:
                    break
                f.write(chunk)
                downloaded += len(chunk)
                if on_progress:
                    on_progress(downloaded, total)


def download_ytdlp(on_progress=None, on_status=None):
    if on_status:
        on_status(T("finding_latest", name="yt-dlp"))
    url = "https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp.exe"
    tmp = _tool("yt-dlp.exe.tmp")
    if on_status:
        on_status(T("downloading_file", name="yt-dlp.exe"))
    _download_file(url, tmp, on_progress)
    os.replace(tmp, ytdlp_bin())


def download_ffmpeg(on_progress=None, on_status=None):
    if on_status:
        on_status(T("finding_latest", name="ffmpeg"))
    url, fname, _ = _gh_latest_asset(
        "BtbN/FFmpeg-Builds",
        r"ffmpeg-master-latest-win64-gpl\.zip$"
    )
    tmp_zip = _tool("ffmpeg.zip")
    if on_status:
        on_status(T("downloading_file", name=fname))
    _download_file(url, tmp_zip, on_progress)
    if on_status:
        on_status(T("extracting"))
    with zipfile.ZipFile(tmp_zip) as zf:
        for member in zf.namelist():
            if re.search(r"bin/ffmpeg\.exe$", member):
                with zf.open(member) as src, open(_tool("ffmpeg.exe"), "wb") as dst:
                    shutil.copyfileobj(src, dst)
                break
    os.remove(tmp_zip)


def download_spotdl(on_progress=None, on_status=None):
    if on_status:
        on_status(T("finding_latest", name="spotdl"))
    url, fname, _ = _gh_latest_asset(
        "spotDL/spotify-downloader",
        r"spotdl-\d[\d.]*-win32\.exe$|spotdl\.exe$|spotdl-windows\.exe$"
    )
    tmp = _tool("spotdl.exe.tmp")
    if on_status:
        on_status(T("downloading_file", name=fname))
    _download_file(url, tmp, on_progress)
    os.replace(tmp, spotdl_bin())


TOOL_ROWS = [
    ("yt-dlp", "desc_ytdlp",  "~15 MB", download_ytdlp,  True),
    ("ffmpeg", "desc_ffmpeg", "~50 MB", download_ffmpeg, True),
    ("spotdl", "desc_spotdl", "~35 MB", download_spotdl, False),
]


# ── Sandy Mind theme helper ──────────────────────────────────────────────────

def apply_sm_theme(root):
    style = ttk.Style(root)
    style.theme_use("clam")

    style.configure(".",
                    background=SM_BG,
                    foreground=SM_BLACK,
                    font=(SM_FONT, 10),
                    fieldbackground=SM_BG,
                    troughcolor=SM_GREY,
                    bordercolor=SM_DGREY,
                    lightcolor=SM_BG,
                    darkcolor=SM_BG)

    style.configure("TFrame",   background=SM_BG)
    style.configure("TLabel",   background=SM_BG, foreground=SM_BLACK)
    style.configure("TNotebook", background=SM_BG, tabmargins=[0, 0, 0, 0])
    style.configure("TNotebook.Tab",
                    background=SM_GREY,
                    foreground=SM_BLACK,
                    font=(SM_FONT, 10, "bold"),
                    padding=[14, 6])
    style.map("TNotebook.Tab",
              background=[("selected", SM_YELLOW), ("active", "#FFF5A0")],
              foreground=[("selected", SM_BLACK)])
    style.configure("TProgressbar",
                    troughcolor=SM_GREY,
                    background=SM_YELLOW,
                    thickness=6)


def sm_btn(parent, text, command=None, accent=True, **kw):
    bg = SM_YELLOW if accent else SM_GREY
    kw.setdefault("padx", 14)
    kw.setdefault("pady", 7)
    return tk.Button(
        parent, text=text, command=command,
        bg=bg, fg=SM_BLACK,
        font=(SM_FONT, 10, "bold"),
        relief="flat", bd=0, cursor="hand2",
        activebackground="#FFD000" if accent else SM_DGREY,
        activeforeground=SM_BLACK,
        **kw
    )


def run_task(fn):
    """Jalankan fn di thread, dan tandai app sebagai sibuk selama berjalan."""
    def wrapper():
        BUSY[0] += 1
        try:
            fn()
        finally:
            BUSY[0] -= 1
    threading.Thread(target=wrapper, daemon=True).start()


# ── Update otomatis ──────────────────────────────────────────────────────────

UPDATE = {"state": "", "info": None}    # state: checking / latest / new / offline


def update_check():
    UPDATE["state"] = "checking"

    def run():
        try:
            UPDATE["info"] = updater.check(APP_VERSION, HEADERS)
            UPDATE["state"] = "new" if UPDATE["info"] else "latest"
        except Exception:
            UPDATE["state"] = "offline"
    threading.Thread(target=run, daemon=True).start()


def start_update(parent):
    info, exe = UPDATE["info"], updater.exe_path()
    if not exe:
        messagebox.showinfo("MediaTools", T("upd_source"), parent=parent)
        return
    if BUSY[0] > 0:
        messagebox.showwarning(T("busy_t"), T("upd_busy"), parent=parent)
        return
    if not messagebox.askyesno("MediaTools", T("upd_ask", old=APP_VERSION, v=info["version"],
                                               mb=round(info["size"] / 1048576)), parent=parent):
        return
    root = parent.winfo_toplevel()
    while root.master:
        root = root.master
    win = tk.Toplevel(parent)
    win.title(T("upd_title"))
    win.configure(bg=SM_BG, padx=24, pady=18)
    win.resizable(False, False)
    win.transient(parent.winfo_toplevel())
    win.attributes("-topmost", True)
    label = tk.Label(win, text=T("upd_down", v=info["version"], p=0), bg=SM_BG, fg=SM_BLACK, font=(SM_FONT, 10))
    label.pack(anchor="w")
    bar = ttk.Progressbar(win, length=340, maximum=100)
    bar.pack(pady=12)
    st = {"p": 0, "cancel": False, "part": None, "err": None, "done": False}

    def cancel():
        st["cancel"] = True
    btn = sm_btn(win, T("upd_cancel"), command=cancel, accent=False, padx=14, pady=4)
    btn.pack(anchor="e")
    win.protocol("WM_DELETE_WINDOW", cancel)
    win.update_idletasks()
    win.geometry(f"+{(win.winfo_screenwidth() - win.winfo_reqwidth()) // 2}+{(win.winfo_screenheight() - win.winfo_reqheight()) // 2}")
    win.grab_set()

    def run():
        try:
            st["part"] = updater.download(info, exe, HEADERS,
                                          lambda got, size: st.update(p=int(got * 100 / size)), lambda: st["cancel"])
        except Exception as e:
            st["err"] = e
        st["done"] = True

    def fail(err):
        win.destroy()
        messagebox.showerror("MediaTools", T("upd_failed", err=err), parent=parent)
        if parent.winfo_toplevel() is not root:
            parent.winfo_toplevel().grab_set()

    def tick():
        if not st["done"]:
            bar["value"] = st["p"]
            label.config(text=T("upd_down", v=info["version"], p=st["p"]))
            win.after(150, tick)
        elif st["err"]:
            fail(st["err"])
        elif not st["part"]:
            win.destroy()
            if parent.winfo_toplevel() is not root:
                parent.winfo_toplevel().grab_set()
        else:
            bar["value"] = 100
            label.config(text=T("upd_restart"))
            btn.config(state="disabled")
            win.update()
            if SYNC[0]:         # lepaskan port-nya untuk MediaTools yang baru
                SYNC[0].stop()
                SYNC[0] = None
            try:
                updater.install(st["part"], exe)
            except OSError as e:
                if os.path.exists(st["part"]):
                    os.remove(st["part"])
                sync_apply()
                fail(e)
                return
            root.destroy()
    run_task(run)
    tick()


# ── About Dialog (juga dipakai sebagai splash) ───────────────────────────────

def show_about(parent, is_splash=False, on_close=None):
    win = tk.Toplevel(parent)
    win.title("MediaTools — by Sandy Mind")
    win.geometry("360x580")
    win.resizable(False, False)
    win.configure(bg=SM_BLACK)
    win.grab_set()

    if is_splash:
        win.update_idletasks()
        x = (win.winfo_screenwidth() - 360) // 2
        y = (win.winfo_screenheight() - 580) // 2
        win.geometry(f"360x580+{x}+{y}")
        win.attributes("-topmost", True)
        win.deiconify()
        win.lift()
        win.focus_force()

    logo_card = tk.Frame(win, bg="#FFFFFF", padx=14, pady=10)
    logo_card.pack(pady=(24, 0))
    try:
        logo_img = tk.PhotoImage(file=resource_path("sandymind-logo.png")).subsample(3, 3)
        lbl = tk.Label(logo_card, image=logo_img, bg="#FFFFFF")
        lbl.image = logo_img
        lbl.pack()
    except Exception:
        tk.Label(logo_card, text="SANDY MIND", font=(SM_FONT, 18, "bold"),
                 bg="#FFFFFF", fg=SM_BLACK).pack()

    tk.Label(win, text="MediaTools",
             font=(SM_FONT, 18, "bold"), bg=SM_BLACK, fg=SM_YELLOW).pack(pady=(12, 0))
    tk.Label(win, text=f"v{APP_VERSION}  ·  Sandy Mind",
             font=(SM_FONT, 9), bg=SM_BLACK, fg="#888888").pack()

    ver_var = tk.StringVar(value="")
    ver_lbl = tk.Label(win, textvariable=ver_var, bg=SM_BLACK, font=(SM_FONT, 9))
    ver_lbl.pack(pady=(4, 0))

    def check_version():
        """Status versi: terbaru / ada update (bisa diklik) / offline."""
        if not win.winfo_exists():
            return
        if UPDATE["info"]:
            ver_var.set(T("upd_avail", v=UPDATE["info"]["version"]))
            ver_lbl.config(fg=SM_YELLOW, cursor="hand2", font=(SM_FONT, 9, "bold", "underline"))
            ver_lbl.bind("<Button-1>", lambda _: start_update(win))
            return
        if UPDATE["state"] == "checking":
            ver_var.set(T("checking"))
            ver_lbl.config(fg="#888888")
            win.after(300, check_version)
        elif UPDATE["state"] == "latest":
            ver_var.set(T("upd_latest"))
            ver_lbl.config(fg=SM_YELLOW)
        else:
            ver_var.set(T("offline"))
            ver_lbl.config(fg="#888888")

    if UPDATE["state"] != "checking" and not UPDATE["info"]:
        update_check()
    win.after(300, check_version)

    tk.Label(win, text=T("app_desc"), bg=SM_BLACK, fg="#BBBBBB",
             font=(SM_FONT, 9), justify="center", wraplength=300).pack(pady=(14, 10))

    tk.Frame(win, bg="#333333", height=1).pack(fill="x", padx=24, pady=4)

    web_frame = tk.Frame(win, bg="#1A1A1A", cursor="hand2")
    web_frame.pack(fill="x", padx=24, pady=(8, 4))
    tk.Label(web_frame, text="🌐  Sandy Mind",
             bg="#1A1A1A", fg=SM_YELLOW,
             font=(SM_FONT, 10, "bold"),
             padx=12, pady=8).pack(side="left")
    tk.Label(web_frame, text="sandymind.my.id",
             bg="#1A1A1A", fg="#888888",
             font=(SM_FONT, 9), padx=4, pady=8).pack(side="right", padx=8)
    for w in [web_frame, *web_frame.winfo_children()]:
        w.bind("<Button-1>", lambda _: webbrowser.open(WEBSITE_URL))

    tk.Button(win, text=T("support"),
              command=lambda: webbrowser.open(SAWERIA_URL),
              bg=SM_YELLOW, fg=SM_BLACK,
              font=(SM_FONT, 11, "bold"),
              relief="flat", cursor="hand2",
              padx=16, pady=10, bd=0,
              activebackground="#FFD000", activeforeground=SM_BLACK
              ).pack(fill="x", padx=24, pady=(4, 6))

    tk.Button(win, text=T("support_qris"),
              command=lambda: show_qris(win),
              bg="#FFFFFF", fg=SM_BLACK,
              font=(SM_FONT, 11, "bold"),
              relief="flat", cursor="hand2",
              padx=16, pady=10, bd=0,
              activebackground="#EEEEEE", activeforeground=SM_BLACK
              ).pack(fill="x", padx=24, pady=(0, 10))

    tk.Label(win, text="© 2026 Sandy Mind · Made in Palu",
             bg=SM_BLACK, fg="#444444", font=(SM_FONT, 8)).pack(pady=(0, 4))

    if is_splash:
        def open_app():
            win.destroy()
            if on_close:
                on_close()
            else:
                parent.deiconify()
                parent.focus_force()

        tk.Button(win, text=T("open_app"),
                  command=open_app,
                  bg=SM_YELLOW, fg=SM_BLACK,
                  font=(SM_FONT, 11, "bold"),
                  relief="flat", cursor="hand2",
                  padx=20, pady=8, bd=0,
                  activebackground="#FFD000").pack(pady=(0, 20))
        win.protocol("WM_DELETE_WINDOW", open_app)
    else:
        tk.Button(win, text=T("close"),
                  command=win.destroy,
                  bg="#222222", fg="#FFFFFF",
                  font=(SM_FONT, 10),
                  relief="flat", padx=20, pady=6, cursor="hand2",
                  activebackground="#333333", activeforeground="#FFFFFF").pack(pady=(0, 20))


def show_qris(parent):
    """Tampilkan QRIS Sandy Mind untuk donasi (di-scan dari HP)."""
    win = tk.Toplevel(parent)
    win.title(T("qris_title"))
    win.configure(bg="#FFFFFF")
    win.resizable(False, False)
    win.transient(parent)
    win.attributes("-topmost", True)
    try:
        img = tk.PhotoImage(file=resource_path("sandymind-qris.png"))
        lbl = tk.Label(win, image=img, bg="#FFFFFF")
        lbl.image = img
        lbl.pack(padx=12, pady=(12, 6))
    except Exception:
        tk.Label(win, text="QRIS", font=(SM_FONT, 18, "bold"), bg="#FFFFFF",
                 fg=SM_BLACK).pack(padx=40, pady=40)
    tk.Label(win, text=T("qris_hint"), bg="#FFFFFF", fg="#333333", font=(SM_FONT, 9),
             justify="center", wraplength=420).pack(padx=12)

    def close():
        win.grab_release()
        win.destroy()
        try:
            parent.grab_set()
            parent.focus_force()
        except tk.TclError:
            pass

    sm_btn(win, T("close"), command=close, padx=20, pady=6).pack(pady=(8, 12))
    win.protocol("WM_DELETE_WINDOW", close)
    win.update_idletasks()
    x = parent.winfo_rootx() + (parent.winfo_width() - win.winfo_width()) // 2
    y = max(0, (win.winfo_screenheight() - win.winfo_height()) // 2 - 20)
    win.geometry(f"+{max(0, x)}+{y}")
    win.grab_set()
    win.focus_force()


# ── Setup Window ─────────────────────────────────────────────────────────────

def show_setup_window(parent, on_done):
    win = tk.Toplevel(parent)
    win.title("Setup — MediaTools")
    win.geometry("500x440")
    win.resizable(False, False)
    win.configure(bg=SM_BG)
    win.grab_set()

    tk.Label(win, text=T("setup_heading"),
             font=(SM_FONT, 15, "bold"), bg=SM_BG, fg=SM_BLACK).pack(pady=(20, 4))
    tk.Label(win, text=T("setup_desc", dir=TOOLS_DIR),
             wraplength=460, justify="center", bg=SM_BG, fg="#555555",
             font=(SM_FONT, 9)).pack(pady=(0, 10))

    tk.Frame(win, bg=SM_DGREY, height=1).pack(fill="x", padx=20, pady=(0, 10))

    tbl = tk.Frame(win, bg=SM_BG)
    tbl.pack(padx=24, fill="x")
    status = tools_status()
    labels = {}
    for i, (key, desc_key, size, _fn, required) in enumerate(TOOL_ROWS):
        ada, _ = status[key]
        req_lbl = T("required") if required else T("optional")
        tk.Label(tbl, text=f"{'✓' if ada else '○'}  {key}", width=12,
                 fg=SM_GREEN if ada else "#AAAAAA", anchor="w", bg=SM_BG,
                 font=(SM_FONT, 10, "bold")).grid(row=i, column=0, sticky="w", pady=3)
        tk.Label(tbl, text=f"{T(desc_key)} {req_lbl}", fg="#444444", anchor="w",
                 bg=SM_BG, font=(SM_FONT, 10)).grid(row=i, column=1, sticky="w", padx=8)
        tk.Label(tbl, text=size, fg="#888888", bg=SM_BG,
                 font=(SM_FONT, 9)).grid(row=i, column=2, sticky="e")
        lbl = tk.Label(tbl, text=T("installed") if ada else T("not_downloaded"),
                       fg=SM_GREEN if ada else SM_RED, width=16, bg=SM_BG,
                       font=(SM_FONT, 9))
        lbl.grid(row=i, column=3, sticky="e", padx=4)
        labels[key] = lbl

    prog_lbl = tk.Label(win, text="", fg="#555555", wraplength=460,
                        bg=SM_BG, font=(SM_FONT, 9))
    prog_lbl.pack(pady=(14, 2))
    progress = ttk.Progressbar(win, length=460, mode="determinate", maximum=100)
    progress.pack(padx=20)

    dl_spotdl_var = tk.BooleanVar(value=not status["spotdl"][0])
    chk = tk.Checkbutton(win, text=T("dl_spotdl"),
                         variable=dl_spotdl_var, bg=SM_BG, fg=SM_BLACK,
                         font=(SM_FONT, 10), activebackground=SM_BG,
                         selectcolor=SM_YELLOW)
    chk.pack(pady=(10, 0))

    btn_frame = tk.Frame(win, bg=SM_BG)
    btn_frame.pack(pady=14)

    def run_setup():
        btn_start.config(state="disabled")
        chk.config(state="disabled")

        def worker():
            tasks = []
            if not status["yt-dlp"][0]:
                tasks.append(("yt-dlp", download_ytdlp))
            if not status["ffmpeg"][0]:
                tasks.append(("ffmpeg", download_ffmpeg))
            if dl_spotdl_var.get() and not status["spotdl"][0]:
                tasks.append(("spotdl", download_spotdl))

            if not tasks:
                win.destroy()
                on_done()
                return

            for key, fn in tasks:
                def on_prog(dl, tot):
                    if tot:
                        progress["value"] = dl / tot * 100

                def on_stat(msg):
                    prog_lbl.config(text=msg)

                try:
                    fn(on_progress=on_prog, on_status=on_stat)
                    labels[key].config(text=T("done_check"), fg=SM_GREEN)
                except Exception as e:
                    labels[key].config(text=T("failed_x"), fg=SM_RED)
                    messagebox.showerror(T("error"), T("dl_tool_failed", key=key, err=e), parent=win)
                    btn_start.config(state="normal")
                    return

            progress["value"] = 100
            prog_lbl.config(text=T("all_ready"))
            win.after(800, lambda: (win.destroy(), on_done()))

        run_task(worker)

    btn_start = sm_btn(btn_frame, T("start_download"), command=run_setup)
    btn_start.pack(side="left", padx=6)

    if all_core_ready():
        sm_btn(btn_frame, T("continue_ready"),
               command=lambda: (win.destroy(), on_done()),
               accent=False).pack(side="left", padx=6)

    win.protocol("WM_DELETE_WINDOW", lambda: None)


# ── Folder picker row (dipakai tab YouTube & Playlist) ───────────────────────

def folder_row(parent, wraplength):
    row = tk.Frame(parent, bg=SM_BG)
    tk.Label(row, text=T("save_to"),
             bg=SM_BG, fg=SM_BLACK, font=(SM_FONT, 10)).pack(side="left")
    folder_var = tk.StringVar(value=os.path.expanduser("~/Downloads"))
    tk.Label(row, textvariable=folder_var, fg="#2563eb",
             wraplength=wraplength, anchor="w", bg=SM_BG,
             font=(SM_FONT, 10)).pack(side="left", padx=8)

    def pick_folder():
        d = filedialog.askdirectory()
        if d:
            folder_var.set(d)

    sm_btn(row, T("change"), command=pick_folder, accent=False,
           padx=10, pady=4).pack(side="left")
    return row, folder_var


def url_entry(parent, var, width):
    return tk.Entry(parent, textvariable=var, width=width,
                    font=(SM_FONT, 10), relief="solid",
                    bd=1, bg=SM_BG, fg=SM_BLACK,
                    insertbackground=SM_BLACK)


# ── Tab 1 : MP4 → MP3 ───────────────────────────────────────────────────────

def build_converter_tab(nb):
    frame = ttk.Frame(nb, padding=24)

    tk.Label(frame, text=T("conv_heading"),
             font=(SM_FONT, 12, "bold"), bg=SM_BG, fg=SM_BLACK).pack(pady=(0, 6))
    tk.Label(frame, text=T("conv_sub"),
             font=(SM_FONT, 10), bg=SM_BG, fg="#555555").pack(pady=(0, 16))

    status_var = tk.StringVar(value=T("no_file"))
    tk.Label(frame, textvariable=status_var, wraplength=460,
             justify="center", bg=SM_BG, fg="#555555",
             font=(SM_FONT, 10)).pack(pady=4)

    progress = ttk.Progressbar(frame, mode="indeterminate", length=460)
    progress.pack(pady=10)

    def do_convert():
        ff = ffmpeg_bin()
        if not ff:
            messagebox.showerror(T("ffmpeg_missing_t"), T("ffmpeg_missing"))
            return
        path = filedialog.askopenfilename(
            title=T("pick_mp4"),
            filetypes=[("MP4 files", "*.mp4"), ("All files", "*.*")]
        )
        if not path:
            return
        output = os.path.splitext(path)[0] + ".mp3"
        btn.config(state="disabled")
        progress.start(10)
        status_var.set(T("converting"))

        def run():
            try:
                subprocess.run(
                    [ff, "-y", "-i", path, "-vn", "-ab", "192k", "-ar", "44100",
                     "-acodec", "libmp3lame", output],
                    check=True, capture_output=True,
                    **PROC_KW
                )
                status_var.set(T("done_path", path=output))
                messagebox.showinfo(T("success"), T("saved_to", path=output))
            except subprocess.CalledProcessError as e:
                status_var.set(T("convert_failed"))
                messagebox.showerror(T("error"), e.stderr.decode(errors="replace")[:300])
            except Exception as e:
                status_var.set(T("convert_failed"))
                messagebox.showerror(T("error"), str(e))
            finally:
                progress.stop()
                btn.config(state="normal")

        run_task(run)

    btn = sm_btn(frame, T("conv_btn"), command=do_convert)
    btn.pack(pady=10)

    nb.add(frame, text="  MP4 → MP3  ")


# ── Now Playing (Windows media session) ─────────────────────────────────────

_NP_PS = r"""
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$ProgressPreference = 'SilentlyContinue'
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
function Await($op, [Type]$type) { $t = $asTask.MakeGenericMethod($type).Invoke($null, @($op)); $null = $t.Wait(5000); $t.Result }
$null = [Windows.Media.Control.GlobalSystemMediaTransportControlsSessionManager, Windows.Media.Control, ContentType = WindowsRuntime]
$mgr = Await ([Windows.Media.Control.GlobalSystemMediaTransportControlsSessionManager]::RequestAsync()) ([Windows.Media.Control.GlobalSystemMediaTransportControlsSessionManager])
$cur = $mgr.GetCurrentSession()
$out = @()
foreach ($s in $mgr.GetSessions()) {
  try {
    $p = Await ($s.TryGetMediaPropertiesAsync()) ([Windows.Media.Control.GlobalSystemMediaTransportControlsSessionMediaProperties])
    $out += [pscustomobject]@{ app = $s.SourceAppUserModelId; title = $p.Title; artist = $p.Artist; album = $p.AlbumTitle; status = $s.GetPlaybackInfo().PlaybackStatus.ToString(); current = ($cur -ne $null -and $s.SourceAppUserModelId -eq $cur.SourceAppUserModelId) }
  } catch {}
}
ConvertTo-Json -InputObject @($out) -Compress
"""

_NP_APPS = {"spotify": "Spotify", "chrome": "Chrome", "msedge": "Edge", "firefox": "Firefox",
            "opera": "Opera", "brave": "Brave", "zunemusic": "Media Player", "vlc": "VLC",
            "foobar2000": "foobar2000", "aimp": "AIMP", "musicbee": "MusicBee"}
_BROWSERS = {"Chrome", "Edge", "Firefox", "Opera", "Brave"}


def _np_app_name(aumid):
    low = (aumid or "").lower()
    for key, name in _NP_APPS.items():
        if key in low:
            return name
    base = re.split(r"[\\!]", aumid or "")[-1]
    return re.sub(r"\.exe$", "", base, flags=re.I) or "?"


def _np_clean(title, artist, app):
    """Bersihkan judul dari browser/YouTube: buang (Official MV), pisahkan 'Artis - Judul'."""
    artist = _clean_artist(artist or "")
    title = re.sub(r"\s*[\(\[][^\)\]]*(official|video|m/v|\bmv\b|lyric|audio|visuali[sz]er|"
                   r"performance|teaser|4k|hd)[^\)\]]*[\)\]]", "", title or "", flags=re.I)
    title = re.sub(r"\s*\|.*$", "", title)
    title = re.sub(r"\s+(official\s+)?(m/v|mv|music video|video|audio)\s*$", "", title, flags=re.I)
    quoted = re.search(r"[\"“‘']([^\"”’']{2,})[\"”’']", title)
    if quoted and app in _BROWSERS:
        before = title[:quoted.start()].strip(" -")
        title = quoted.group(1)
        if before:
            artist = before
    elif " - " in title and (app in _BROWSERS or not artist):
        a, t = title.split(" - ", 1)
        artist, title = a, t
    return re.sub(r"\s+", " ", title).strip(" -"), re.sub(r"\s+", " ", artist).strip(" -")


def get_now_playing():
    """Lagu yang sedang diputar menurut Windows (Spotify, YouTube Music di browser, dll).
    Return dict title/artist/album/app, atau None kalau tidak ada."""
    r = subprocess.run(
        ["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
         "-EncodedCommand", base64.b64encode(_NP_PS.encode("utf-16-le")).decode()],
        capture_output=True, timeout=30, **PROC_KW)
    text = r.stdout.decode("utf-8", "replace").strip()
    if r.returncode != 0 or not text:
        err = r.stderr.decode("utf-8", "replace")
        err = re.sub(r"(?s)#< CLIXML.*?</Objs>", "", err).strip()
        raise RuntimeError(err.splitlines()[0] if err else f"exit {r.returncode}")
    sessions = json.loads(text)
    if isinstance(sessions, dict):
        sessions = [sessions]
    sessions = [x for x in sessions if (x.get("title") or "").strip()]
    if not sessions:
        return None
    sessions.sort(key=lambda x: (x.get("status") != "Playing", not x.get("current")))
    best = sessions[0]
    app = _np_app_name(best.get("app"))
    title, artist = _np_clean(best.get("title"), best.get("artist"), app)
    if not title:
        return None
    album = (best.get("album") or "").strip() if app not in _BROWSERS else ""
    return {"title": title, "artist": artist, "album": album, "app": app}


def search_ytmusic(query, limit=3):
    """Cari lagu di YouTube Music (bagian Songs). Return list (url, judul)."""
    url = "https://music.youtube.com/search?q=" + urllib.parse.quote_plus(query) + "#songs"
    r = subprocess.run(
        [ytdlp_bin(), "--flat-playlist", "--dump-single-json", "--playlist-items", f"1:{limit}",
         "--quiet", "--no-warnings", url],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60, **PROC_KW)
    if r.returncode != 0 or not r.stdout.strip():
        return []
    out = []
    for e in json.loads(r.stdout).get("entries") or []:
        vid = e.get("id")
        if vid:
            out.append((f"https://music.youtube.com/watch?v={vid}", e.get("title") or vid))
    return out


def _norm(s):
    return re.sub(r"[^\w]+", "", (s or "").lower())


def _np_full_tags(meta, yt_info):
    """Tag lengkap untuk lagu dari Now Playing: judul/artis dari deteksi, sisanya dari iTunes."""
    data = {k: "" for k, _ in TAG_FIELDS}
    data.update(title=meta["title"], artist=meta["artist"] or "Unknown",
                album=meta.get("album") or "", albumartist=meta["artist"] or "")
    cover = None
    try:
        results = search_itunes(f'{meta["artist"]} {meta["title"]}', limit=8)
    except Exception:
        results = []
    t, a = _norm(meta["title"]), _norm(meta["artist"])
    match = next((x for x in results if _norm(x["title"]).startswith(t[:12])
                  and (not a or a[:6] in _norm(x["artist"]) or _norm(x["artist"])[:6] in a)), None)
    if match:
        for key in ("album", "albumartist", "track", "year", "genre"):
            if match.get(key) and (key != "album" or not data["album"]):
                data[key] = match[key]
        if match.get("cover_url"):
            cover = _fetch_thumbnail(match["cover_url"])
    if not data["album"]:
        data["album"] = yt_info.get("album") or data["artist"]
    if not data["year"]:
        data["year"] = str(yt_info.get("release_year") or "")
    if not cover and yt_info.get("thumbnail"):
        cover = _fetch_thumbnail(yt_info["thumbnail"])
        if cover and cover[:4] == b"RIFF":  # webp tidak didukung tag MP3
            cover = None
    return data, cover


# ── Tab 2 : YouTube Downloader ───────────────────────────────────────────────

def build_youtube_tab(nb):
    frame = ttk.Frame(nb, padding=20)

    tk.Label(frame, text=T("yt_url"),
             anchor="w", bg=SM_BG, fg=SM_BLACK,
             font=(SM_FONT, 10, "bold")).pack(fill="x")
    url_var = tk.StringVar()
    url_row = tk.Frame(frame, bg=SM_BG)
    url_row.pack(fill="x", pady=(2, 4))
    url_entry(url_row, url_var, 62).pack(side="left", fill="x", expand=True, ipady=5)
    btn_np = sm_btn(url_row, T("np_btn"), accent=False, padx=10, pady=4)
    btn_np.pack(side="left", padx=(6, 0))
    np_var = tk.StringVar(value="")
    np_lbl = tk.Label(frame, textvariable=np_var, wraplength=700, justify="left", anchor="w",
                      bg=SM_BG, fg="#2563eb", font=(SM_FONT, 9))
    np_lbl.pack(fill="x", pady=(0, 10))
    np_meta = {}

    def ui(fn):
        try:
            frame.after(0, fn)
        except tk.TclError:
            pass

    def do_now_playing():
        if not os.path.isfile(ytdlp_bin()):
            messagebox.showerror(T("ytdlp_missing_t"), T("ytdlp_missing"))
            return
        btn_np.config(state="disabled")
        np_lbl.config(fg="#555555")
        np_var.set(T("np_detecting"))
        np_meta.clear()

        def run():
            def finish(msg, color):
                def f():
                    btn_np.config(state="normal")
                    np_lbl.config(fg=color)
                    np_var.set(msg)
                ui(f)
            try:
                meta = get_now_playing()
            except Exception as e:
                return finish(T("np_failed", err=e), SM_RED)
            if not meta:
                return finish(T("np_none"), SM_RED)
            song = f'{meta["artist"]} – {meta["title"]}' if meta["artist"] else meta["title"]
            ui(lambda: np_var.set(T("np_searching", song=song, app=meta["app"])))
            try:
                found = search_ytmusic(f'{meta["artist"]} {meta["title"]}'.strip())
            except Exception:
                found = []
            if not found:
                return finish(T("np_not_found", song=song, app=meta["app"]), SM_RED)
            url, match = found[0]
            np_meta.update(meta, url=url)
            name = _safe_filename(f'{meta["artist"] or "Unknown"} - {meta["title"]}') + ".mp3"
            if os.path.exists(os.path.join(folder_var.get(), name)):
                msg = T("np_exists", song=song, app=meta["app"], match=match, name=name)
            else:
                msg = T("np_found", song=song, app=meta["app"], match=match)

            def fill():
                url_var.set(url)
                fmt_var.set("mp3")
            ui(fill)
            finish(msg, SM_GREEN)
        run_task(run)

    btn_np.config(command=do_now_playing)

    fmt_frame = tk.Frame(frame, bg=SM_BG)
    fmt_frame.pack(fill="x", pady=(0, 10))
    tk.Label(fmt_frame, text=T("format"),
             bg=SM_BG, fg=SM_BLACK, font=(SM_FONT, 10, "bold")).pack(side="left")
    fmt_var = tk.StringVar(value="mp3")
    for label_key, val in [("fmt_mp3", "mp3"), ("fmt_720", "mp4"), ("fmt_best", "mp4best")]:
        tk.Radiobutton(fmt_frame, text=T(label_key), variable=fmt_var, value=val,
                       bg=SM_BG, fg=SM_BLACK, font=(SM_FONT, 10),
                       activebackground=SM_BG, selectcolor=SM_YELLOW).pack(side="left", padx=8)

    row, folder_var = folder_row(frame, 300)
    row.pack(fill="x", pady=(0, 10))

    status_var = tk.StringVar(value="")
    tk.Label(frame, textvariable=status_var, wraplength=460,
             justify="left", fg="#555555", anchor="w", bg=SM_BG,
             font=(SM_FONT, 9)).pack(fill="x", pady=4)
    progress = ttk.Progressbar(frame, mode="determinate", length=460, maximum=100)
    progress.pack(pady=4)

    def do_download():
        url = url_var.get().strip()
        if not url:
            messagebox.showwarning(T("empty_url_t"), T("empty_url"))
            return
        if not os.path.isfile(ytdlp_bin()):
            messagebox.showerror(T("ytdlp_missing_t"), T("ytdlp_missing"))
            return
        folder = folder_var.get()
        fmt = fmt_var.get()
        btn.config(state="disabled")
        progress["value"] = 0
        status_var.set(T("starting"))

        def run():
            try:
                ff = ffmpeg_bin()
                is_mp3 = fmt == "mp3"
                tmp_tpl = os.path.join(folder, "_tmp_yt.%(ext)s")

                cmd = [ytdlp_bin(), "--no-playlist"]
                if is_mp3:
                    cmd += ["-x", "--audio-format", "mp3", "--audio-quality", "192K"]
                elif fmt == "mp4":
                    cmd += ["-f", "bestvideo[height<=720][ext=mp4]+bestaudio[ext=m4a]/best[height<=720]",
                            "--merge-output-format", "mp4"]
                else:
                    cmd += ["-f", "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best",
                            "--merge-output-format", "mp4"]
                if ff:
                    cmd += ["--ffmpeg-location", os.path.dirname(ff)]
                cmd += ["-o", tmp_tpl, "--newline", url]

                proc = subprocess.Popen(cmd,
                                        stdout=subprocess.PIPE,
                                        stderr=subprocess.STDOUT,
                                        text=True, encoding="utf-8", errors="replace",
                                        **PROC_KW)
                for line in proc.stdout:
                    line = line.strip()
                    m = re.search(r"(\d+\.\d+)%", line)
                    if m:
                        progress["value"] = float(m.group(1))
                    if line:
                        status_var.set(line[-80:])
                proc.wait()

                if proc.returncode != 0:
                    status_var.set(T("failed"))
                    messagebox.showerror(T("error"), T("dl_failed"))
                    return

                ext = "mp3" if is_mp3 else "mp4"
                tmp_file = os.path.join(folder, f"_tmp_yt.{ext}")

                if is_mp3 and os.path.isfile(tmp_file):
                    status_var.set(T("fetching_meta"))
                    info    = _get_yt_info(url)
                    if np_meta.get("url") == url and HAS_MUTAGEN:
                        data, cover = _np_full_tags(np_meta, info)
                        artist, title = data["artist"], data["title"]
                        write_mp3_tags(tmp_file, data, cover)
                    else:
                        artist  = _clean_artist(info.get("artist") or info.get("uploader") or "Unknown")
                        title   = info.get("title") or "Unknown"
                        album   = info.get("album") or info.get("uploader") or artist
                        thumb   = info.get("thumbnail", "")
                        _set_mp3_tags(tmp_file, title, artist, album, thumb_url=thumb)
                    final_path = os.path.join(folder, _safe_filename(f"{artist} - {title}") + ".mp3")
                    if os.path.exists(final_path):
                        os.remove(final_path)
                    os.rename(tmp_file, final_path)
                    status_var.set(T("done_named", name=f"{artist} - {title}"))
                    messagebox.showinfo(T("success"), T("saved_file", path=final_path))
                else:
                    if os.path.isfile(tmp_file):
                        info   = _get_yt_info(url)
                        artist = _clean_artist(info.get("uploader") or "Unknown")
                        title  = info.get("title") or "Unknown"
                        final_path = os.path.join(folder, _safe_filename(f"{artist} - {title}") + f".{ext}")
                        if os.path.exists(final_path):
                            os.remove(final_path)
                        os.rename(tmp_file, final_path)
                    status_var.set(T("done"))
                    messagebox.showinfo(T("success"), T("saved_to", path=folder))

                progress["value"] = 100
            except Exception as e:
                status_var.set(T("error"))
                messagebox.showerror(T("error"), str(e))
            finally:
                btn.config(state="normal")

        run_task(run)

    btn = sm_btn(frame, T("download_btn"), command=do_download)
    btn.pack(pady=12)

    nb.add(frame, text="  YouTube  ")


# ── Tab 3 : Playlist Downloader ──────────────────────────────────────────────

def detect_playlist_type(url):
    if "spotify.com/playlist" in url or "spotify.com/album" in url:
        return "spotify"
    if "youtube.com/playlist" in url or ("youtu" in url and "list=" in url):
        return "youtube"
    return None


def build_playlist_tab(nb):
    frame = ttk.Frame(nb, padding=16)
    frame.columnconfigure(0, weight=1)

    tk.Label(frame, text=T("pl_url"),
             anchor="w", bg=SM_BG, fg=SM_BLACK,
             font=(SM_FONT, 10, "bold")).grid(row=0, column=0, columnspan=2, sticky="w")

    url_var = tk.StringVar()
    url_entry(frame, url_var, 66).grid(row=1, column=0, columnspan=2, sticky="ew", pady=(3, 4), ipady=5)

    type_var = tk.StringVar(value="")
    tk.Label(frame, textvariable=type_var, fg="#2563eb",
             font=(SM_FONT, 9, "italic"),
             bg=SM_BG).grid(row=2, column=0, sticky="w")

    def on_url_change(*_):
        t = detect_playlist_type(url_var.get().strip())
        type_var.set(T(f"detected_{t}") if t else "")
    url_var.trace_add("write", on_url_change)

    row, folder_var = folder_row(frame, 340)
    row.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(10, 4))

    prog_var = tk.StringVar(value="")
    tk.Label(frame, textvariable=prog_var, anchor="w", fg="#555555",
             bg=SM_BG, font=(SM_FONT, 9)).grid(row=4, column=0, sticky="w", pady=(4, 0))
    progress = ttk.Progressbar(frame, mode="determinate", length=500, maximum=100)
    progress.grid(row=5, column=0, columnspan=2, sticky="ew", pady=(2, 6))

    log = scrolledtext.ScrolledText(frame, height=9, state="disabled",
                                    font=("Courier New", 8), wrap="word",
                                    bg="#F8F8F8", fg=SM_BLACK, relief="solid", bd=1)
    log.grid(row=6, column=0, columnspan=2, sticky="nsew", pady=(0, 6))
    frame.rowconfigure(6, weight=1)
    log.tag_config("ok",   foreground=SM_GREEN)
    log.tag_config("err",  foreground=SM_RED)
    log.tag_config("info", foreground="#2563eb")

    def log_write(msg, tag="normal"):
        log.config(state="normal")
        log.insert("end", msg + "\n", tag)
        log.see("end")
        log.config(state="disabled")

    stop_flag = {"stop": False}
    last_failed = {"res": None}

    def show_failures(res):
        last_failed["res"] = res if res and res["items"] else None
        if last_failed["res"]:
            n = len(res["items"])
            log_write("")
            log_write(T("failed_header", n=n), "err")
            for name in res["names"]:
                log_write(f"   • {name}", "err")
            btn_retry.config(text=T("retry_failed", n=n))
            btn_retry.pack(side="left", padx=6, before=btn_stop)
        else:
            btn_retry.pack_forget()
            if res is not None:
                log_write(T("all_ok"), "ok")

    def start(ptype, url, folder, retry=None):
        os.makedirs(folder, exist_ok=True)
        stop_flag["stop"] = False
        for b in (btn_dl, btn_retry):
            b.config(state="disabled")
        btn_stop.config(state="normal")
        progress["value"] = 0
        prog_var.set("")
        log.config(state="normal"); log.delete("1.0", "end"); log.config(state="disabled")

        def run():
            res = None
            try:
                fn = _dl_yt_playlist if ptype == "youtube" else _dl_spotify_playlist
                res = fn(url, folder, log_write, progress, prog_var, stop_flag, retry=retry)
            except Exception as e:
                log_write(T("fail_prefix", err=e), "err")
            finally:
                def finish():
                    for b in (btn_dl, btn_retry):
                        b.config(state="normal")
                    btn_stop.config(state="disabled")
                    show_failures(res)
                frame.after(0, finish)

        run_task(run)

    def do_download():
        url = url_var.get().strip()
        ptype = detect_playlist_type(url)
        if not url or not ptype:
            messagebox.showwarning(T("invalid_url_t"), T("invalid_url"))
            return
        if ptype == "youtube" and not os.path.isfile(ytdlp_bin()):
            messagebox.showerror(T("ytdlp_missing_t"), T("ytdlp_missing"))
            return
        if ptype == "spotify" and not os.path.isfile(spotdl_bin()):
            messagebox.showerror(T("spotdl_missing_t"), T("spotdl_missing"))
            return
        start(ptype, url, folder_var.get())

    def do_retry():
        res = last_failed["res"]
        if res:
            start(res["kind"], res["url"], res["folder"], retry=res)

    def do_stop():
        stop_flag["stop"] = True
        prog_var.set(T("stopping"))

    btn_row = tk.Frame(frame, bg=SM_BG)
    btn_row.grid(row=7, column=0, columnspan=2, pady=(0, 2))
    btn_dl = sm_btn(btn_row, T("download_all"), command=do_download)
    btn_dl.pack(side="left", padx=6)
    btn_retry = sm_btn(btn_row, "", command=do_retry, accent=False)
    btn_retry.config(bg=SM_BLACK, fg=SM_YELLOW, activebackground="#333333", activeforeground=SM_YELLOW)
    btn_stop = sm_btn(btn_row, T("stop"), command=do_stop, accent=False)
    btn_stop.config(state="disabled", bg="#FFCCCC", fg=SM_RED)
    btn_stop.pack(side="left", padx=6)

    nb.add(frame, text="  Playlist  ")


def _yt_playlist_meta(url):
    result = subprocess.run(
        [ytdlp_bin(), "--flat-playlist", "--dump-json", "--quiet", url],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        **PROC_KW
    )
    entries = [json.loads(l) for l in result.stdout.splitlines() if l.strip()]
    pl_result = subprocess.run(
        [ytdlp_bin(), "--flat-playlist", "--dump-single-json", "--quiet", url],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        **PROC_KW
    )
    try:
        pl_info = json.loads(pl_result.stdout)
        album = pl_info.get("title") or pl_info.get("playlist_title") or "YouTube Playlist"
    except Exception:
        album = "YouTube Playlist"
    return entries, album


def _dl_yt_playlist(url, folder, log_write, progress, prog_var, stop_flag, retry=None):
    """
    Download playlist YouTube (atau hanya item yang gagal kalau `retry` diisi).
    Mengembalikan dict berisi lagu yang gagal, untuk tombol Retry.
    """
    ff = ffmpeg_bin()

    if retry:
        items, album, total = retry["items"], retry["album"], retry["total"]
        log_write(T("retrying_failed", n=len(items)), "info")
    else:
        log_write(T("reading_pl"), "info")
        entries, album = _yt_playlist_meta(url)
        total = len(entries)
        if total == 0:
            log_write(T("no_tracks"), "err")
            return None
        items = list(enumerate(entries, 1))
        log_write(T("pl_info", album=album, n=total), "info")

    done = skipped = 0
    failed, failed_names = [], []
    stopped = False

    for k, (i, entry) in enumerate(items, 1):
        if stop_flag["stop"]:
            log_write(T("stopped"), "err")
            stopped = True
            break

        vid_id  = entry.get("id", "")
        title   = entry.get("title") or vid_id
        vid_url = f"https://www.youtube.com/watch?v={vid_id}"

        prog_var.set(f"({i}/{total}) {title[:60]}")
        progress["value"] = (k - 1) / len(items) * 100

        # Metadata diambil sebelum download supaya nama file akhir diketahui dan bisa di-skip
        info        = _get_yt_info(vid_url)
        artist      = _clean_artist(info.get("artist") or info.get("uploader") or "Unknown")
        track_title = info.get("title") or title
        thumb_url   = info.get("thumbnail", "")
        name        = f"{artist} - {track_title}" if info else title
        final_path  = os.path.join(folder, _safe_filename(f"{artist} - {track_title}") + ".mp3")

        if os.path.exists(final_path):
            log_write(T("skipped_line", i=i, n=total, name=name), "info")
            skipped += 1
            progress["value"] = k / len(items) * 100
            continue

        tmp_tpl = os.path.join(folder, f"_tmp_{vid_id}.%(ext)s")
        tmp_mp3 = os.path.join(folder, f"_tmp_{vid_id}.mp3")

        cmd = [ytdlp_bin(), "-x", "--audio-format", "mp3", "--audio-quality", "192K",
               "-o", tmp_tpl, "--no-playlist", "--quiet"]
        if ff:
            cmd += ["--ffmpeg-location", os.path.dirname(ff)]
        cmd.append(vid_url)

        ok = False
        try:
            subprocess.run(cmd, check=True, capture_output=True, **PROC_KW)
            ok = os.path.isfile(tmp_mp3)
        except subprocess.CalledProcessError:
            pass

        if ok:
            _set_mp3_tags(tmp_mp3, track_title, artist, album,
                          track_num=i, track_total=total, thumb_url=thumb_url)
            os.rename(tmp_mp3, final_path)
            log_write(f"[{i}/{total}] ✓ {name}", "ok")
            done += 1
        else:
            log_write(f"[{i}/{total}] ✗ {name}", "err")
            failed.append((i, entry))
            failed_names.append(name)

        progress["value"] = k / len(items) * 100

    prog_var.set(T("pl_summary", ok=done, skip=skipped, err=len(failed), n=len(items)))
    log_write(T("sp_saved", folder=folder), "info")
    if stopped:
        return None
    return {"kind": "youtube", "url": url, "folder": folder, "items": failed,
            "names": failed_names, "album": album, "total": total}


_SPOTDL_STEPS = re.compile(r": (Searching for song|Getting audio meta|Downloading|"
                           r"Embedding metadata|Converting|Skipped|Done)$")
_SPOTDL_NOISE = ("Traceback", "File \"", "Call stack", "UnicodeEncodeError", "During handling",
                 "Error in sys.excepthook", "Original exception", "[PYI-", "Processing query",
                 "(duplicate)")


def _spotdl_classify(text):
    """Ubah satu baris output spotdl jadi (jenis, teks); jenis None = sembunyikan."""
    m = re.match(r"(\d+)/(\d+) complete", text)
    if m:
        return "progress", (int(m.group(1)), int(m.group(2)))
    if text.startswith("Found "):
        return "info", text
    m = _SPOTDL_STEPS.search(text)
    if m:
        return "step", (text[:m.start()], m.group(1))
    if text.startswith(_SPOTDL_NOISE) or re.fullmatch(r"https?://\S+", text):
        return None, text
    if text.startswith("Downloaded"):
        return "ok", text
    if text.startswith("Skipping"):
        return "info", text
    if re.search(r"error|no results|failed", text, re.I):
        return "err", text
    return "normal", text


def _spotdl_events(lines):
    """
    spotdl.exe (build PyInstaller) menulis log ke pipe pakai cp1252, jadi baris berisi
    huruf non-Latin gagal tercetak dan diganti traceback "--- Logging error ---".
    Pesan aslinya dipulihkan dari baris "Message:" + "Arguments:" di traceback itu.
    """
    import ast
    in_block = False
    template = None
    for raw in lines:
        text = raw.strip()
        if not text:
            continue
        if text.startswith("--- Logging error ---"):
            in_block, template = True, None
            continue
        if in_block:
            if text.startswith("Message: "):
                try:
                    template = ast.literal_eval(text[len("Message: "):])
                except Exception:
                    template = None
            elif text.startswith("Arguments: "):
                in_block = False
                if template is None:
                    continue
                try:
                    args = ast.literal_eval(text[len("Arguments: "):])
                    text = template % args if args else template
                except Exception:
                    if "%" in template:
                        continue
                    text = template
                kind, val = _spotdl_classify(text)
                if kind:
                    yield kind, val
            continue
        kind, val = _spotdl_classify(text)
        if kind:
            yield kind, val


def _dl_spotify_playlist(url, folder, log_write, progress, prog_var, stop_flag, retry=None):
    """
    Download playlist Spotify (atau hanya track yang gagal kalau `retry` diisi).
    Error download dari YouTube biasanya sementara (HTTP 429 rate-limit), jadi track
    yang gagal otomatis dicoba ulang beberapa kali. Mengembalikan dict lagu yang gagal.
    """
    import time

    if retry:
        queries = list(retry["items"])
        log_write(T("retrying_failed", n=len(queries)), "info")
    else:
        queries = [url]
        log_write(T("sp_start"), "info")

    max_passes = 3
    failed_urls, failed_names = set(), []
    stopped = False
    for attempt in range(1, max_passes + 1):
        proc = subprocess.Popen(
            [spotdl_bin(), "--simple-tui", "--print-errors", "--output", folder, *queries],
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, encoding="utf-8", errors="replace",
            **PROC_KW
        )

        failed_urls, started, finished = set(), [], set()
        retryable = False
        for kind, val in _spotdl_events(proc.stdout):
            if stop_flag["stop"]:
                proc.terminate()
                log_write(T("stopped"), "err")
                stopped = True
                break
            if kind == "progress":
                done_n, total = val
                progress["value"] = min(done_n / total * 100, 100)
                prog_var.set(f"({done_n}/{total})")
            elif kind == "step":
                name, status = val
                if status in ("Done", "Skipped"):
                    finished.add(name)
                elif name not in started:
                    started.append(name)
            else:
                # Baris ringkasan --print-errors: "<url track> - <Error>: ..."
                m = re.match(r"(https://open\.spotify\.com/track/\S+) - ", val)
                if m:
                    failed_urls.add(m.group(1))
                    retryable = retryable or "AudioProviderError" in val
                log_write(val, kind)

        proc.wait()
        failed_names = [n for n in started if n not in finished]
        if stopped or not retryable or attempt == max_passes:
            break
        log_write(T("sp_retry", n=len(failed_urls), a=attempt + 1, m=max_passes), "info")
        for _ in range(20):
            if stop_flag["stop"]:
                break
            time.sleep(1)
        queries = sorted(failed_urls)

    if stopped:
        return None
    if not failed_urls:
        progress["value"] = 100
    prog_var.set(T("done"))
    log_write(T("sp_saved", folder=folder), "info")
    return {"kind": "spotify", "url": url, "folder": folder, "items": sorted(failed_urls),
            "names": failed_names if len(failed_names) == len(failed_urls) else sorted(failed_urls)}


# ── Tab 4 : Tag Editor ───────────────────────────────────────────────────────

TAG_FIELDS = [("title", "TIT2"), ("artist", "TPE1"), ("album", "TALB"),
              ("albumartist", "TPE2"), ("track", "TRCK"), ("year", "TDRC"), ("genre", "TCON")]

# Daftar file di tab Tag Editor; disimpan di level modul supaya tidak hilang saat ganti bahasa
TAG_FILES = []


def read_mp3_tags(path):
    data = {k: "" for k, _ in TAG_FIELDS}
    try:
        tags = ID3(path)
    except ID3NoHeaderError:
        return data, None
    for key, fid in TAG_FIELDS:
        frame = tags.get(fid)
        if frame is not None and frame.text:
            data[key] = str(frame.text[0])
    apics = tags.getall("APIC")
    cover = None
    if apics:
        cover = next((a for a in apics if a.type == 3), apics[0]).data
    return data, cover


def write_mp3_tags(path, data, cover):
    try:
        tags = ID3(path)
    except ID3NoHeaderError:
        tags = ID3()
    frames = {"TIT2": TIT2, "TPE1": TPE1, "TALB": TALB, "TPE2": TPE2,
              "TRCK": TRCK, "TDRC": TDRC, "TCON": TCON}
    for key, fid in TAG_FIELDS:
        tags.delall(fid)
        val = data.get(key, "").strip()
        if val:
            tags.add(frames[fid](encoding=3, text=val))
    tags.delall("APIC")
    if cover:
        mime = "image/png" if cover[:4] == b"\x89PNG" else "image/jpeg"
        tags.add(APIC(encoding=3, mime=mime, type=3, desc="Cover", data=cover))
    tags.save(path, v2_version=3)


def tags_incomplete(data, cover):
    return not (data["title"] and data["artist"] and data["album"] and cover)


def search_itunes(term, limit=8):
    q = urllib.parse.urlencode({"term": term, "entity": "song", "limit": limit})
    req = urllib.request.Request(f"https://itunes.apple.com/search?{q}", headers=HEADERS)
    with urllib.request.urlopen(req, timeout=15) as r:
        items = json.loads(r.read().decode("utf-8")).get("results", [])
    out = []
    for it in items:
        num, count = it.get("trackNumber"), it.get("trackCount")
        art = it.get("artworkUrl100", "")
        out.append({
            "title": it.get("trackName", ""),
            "artist": it.get("artistName", ""),
            "album": re.sub(r" - (Single|EP)$", "", it.get("collectionName", "")),
            "albumartist": it.get("collectionArtistName") or it.get("artistName", ""),
            "track": f"{num}/{count}" if num and count else str(num or ""),
            "year": (it.get("releaseDate") or "")[:4],
            "genre": it.get("primaryGenreName", ""),
            "cover_url": art.replace("100x100bb", "600x600bb"),
        })
    return out


def guess_search_term(path, data):
    if data["artist"] and data["title"]:
        return f'{data["artist"]} {data["title"]}'
    name = os.path.splitext(os.path.basename(path))[0]
    name = re.sub(r"[\(\[][^\)\]]*(official|video|mv|m/v|lyric|audio|visuali[sz]er)[^\)\]]*[\)\]]",
                  "", name, flags=re.I)
    name = re.sub(r"[_\-]+", " ", name)
    return re.sub(r"\s+", " ", name).strip()


def build_tag_tab(nb):
    frame = ttk.Frame(nb, padding=12)
    frame.columnconfigure(1, weight=1)
    frame.rowconfigure(0, weight=1)

    st = {"idx": None, "cover": None, "dirty": False, "loading": False,
          "results": [], "photo": None, "complete": {}}

    def ui(fn):
        try:
            frame.after(0, fn)
        except tk.TclError:
            pass

    # ── Kiri: daftar file ──
    left = tk.Frame(frame, bg=SM_BG)
    left.grid(row=0, column=0, sticky="ns", padx=(0, 14))
    bar = tk.Frame(left, bg=SM_BG)
    bar.pack(fill="x")
    btn_files = sm_btn(bar, T("tag_add_files"), accent=False, padx=10, pady=3)
    btn_files.pack(side="left")
    btn_folder = sm_btn(bar, T("tag_add_folder"), accent=False, padx=10, pady=3)
    btn_folder.pack(side="left", padx=6)
    lst = tk.Listbox(left, width=34, activestyle="none", font=(SM_FONT, 9),
                     relief="solid", bd=1, exportselection=False,
                     selectbackground=SM_YELLOW, selectforeground=SM_BLACK)
    lst.pack(fill="both", expand=True, pady=(6, 2))
    tk.Label(left, text=T("tag_missing_hint"), bg=SM_BG, fg="#888888",
             font=(SM_FONT, 8)).pack(anchor="w")

    # ── Kanan: form ──
    right = tk.Frame(frame, bg=SM_BG)
    right.grid(row=0, column=1, sticky="nsew")
    right.columnconfigure(2, weight=1)

    cover_box = tk.Frame(right, width=150, height=150, bg=SM_GREY)
    cover_box.grid(row=0, column=0, rowspan=5, sticky="nw", padx=(0, 12))
    cover_box.pack_propagate(False)
    cover_lbl = tk.Label(cover_box, bg=SM_GREY, fg="#888888", text=T("tag_no_cover"),
                         font=(SM_FONT, 9))
    cover_lbl.pack(fill="both", expand=True)
    cover_info = tk.Label(right, bg=SM_BG, fg="#888888", font=(SM_FONT, 8), text="")
    cover_info.grid(row=5, column=0, sticky="n")
    cover_btns = tk.Frame(right, bg=SM_BG)
    cover_btns.grid(row=6, column=0, sticky="n", pady=(2, 0))
    btn_cover_change = sm_btn(cover_btns, T("tag_cover_change"), accent=False, padx=8, pady=2)
    btn_cover_change.pack(side="left")
    btn_cover_remove = sm_btn(cover_btns, T("tag_cover_remove"), accent=False, padx=8, pady=2)
    btn_cover_remove.pack(side="left", padx=4)

    vars_ = {}
    for r, (key, _fid) in enumerate(TAG_FIELDS):
        tk.Label(right, text=T(f"tag_{key}"), bg=SM_BG, fg=SM_BLACK,
                 font=(SM_FONT, 9, "bold"), anchor="w").grid(row=r, column=1, sticky="w", pady=2)
        v = tk.StringVar()
        url_entry(right, v, 30).grid(row=r, column=2, sticky="ew", pady=2, ipady=2)
        vars_[key] = v

    srow = tk.Frame(right, bg=SM_BG)
    srow.grid(row=7, column=0, columnspan=3, sticky="ew", pady=(12, 4))
    search_var = tk.StringVar()
    url_entry(srow, search_var, 40).pack(side="left", fill="x", expand=True, ipady=3)
    btn_search = sm_btn(srow, T("tag_search"), padx=10, pady=3)
    btn_search.pack(side="left", padx=(6, 0))

    results = tk.Listbox(right, height=5, activestyle="none", font=(SM_FONT, 9),
                         relief="solid", bd=1, exportselection=False,
                         selectbackground=SM_YELLOW, selectforeground=SM_BLACK)
    results.grid(row=8, column=0, columnspan=3, sticky="nsew")
    right.rowconfigure(8, weight=1)
    tk.Label(right, text=T("tag_results_hint"), bg=SM_BG, fg="#888888",
             font=(SM_FONT, 8)).grid(row=9, column=0, columnspan=3, sticky="w")

    bottom = tk.Frame(right, bg=SM_BG)
    bottom.grid(row=10, column=0, columnspan=3, sticky="ew", pady=(8, 0))
    rename_var = tk.BooleanVar(value=False)
    tk.Checkbutton(bottom, text=T("tag_rename"), variable=rename_var, bg=SM_BG, fg=SM_BLACK,
                   font=(SM_FONT, 9), activebackground=SM_BG,
                   selectcolor=SM_BG).pack(side="left")
    btn_save = sm_btn(bottom, T("tag_save"))
    btn_save.pack(side="right")

    status_var = tk.StringVar(value=T("tag_start_hint"))
    status_lbl = tk.Label(right, textvariable=status_var, bg=SM_BG, fg="#555555",
                          font=(SM_FONT, 9), anchor="w", wraplength=520, justify="left")
    status_lbl.grid(row=11, column=0, columnspan=3, sticky="w", pady=(6, 0))

    editables = [btn_cover_change, btn_cover_remove, btn_search, btn_save]

    def set_status(msg, color="#555555"):
        status_var.set(msg)
        status_lbl.config(fg=color)

    def set_enabled(on):
        for b in editables:
            b.config(state="normal" if on else "disabled")

    def mark_dirty(*_):
        if not st["loading"] and st["idx"] is not None:
            st["dirty"] = True

    for v in vars_.values():
        v.trace_add("write", mark_dirty)

    def show_cover(data):
        st["cover"] = data
        if not data:
            cover_lbl.config(image="", text=T("tag_no_cover"))
            cover_info.config(text="")
            st["photo"] = None
            return
        kb = max(1, len(data) // 1024)
        if HAS_PIL:
            try:
                img = Image.open(io.BytesIO(data))
                size = f"{img.width}×{img.height} · "
                img.thumbnail((150, 150))
                st["photo"] = ImageTk.PhotoImage(img)
                cover_lbl.config(image=st["photo"], text="")
                cover_info.config(text=f"{size}{kb} KB")
                return
            except Exception:
                pass
        cover_lbl.config(image="", text="♪")
        cover_info.config(text=f"{kb} KB")

    def refresh_list():
        lst.delete(0, "end")
        for path in TAG_FILES:
            mark = "  " if st["complete"].get(path, True) else "● "
            lst.insert("end", mark + os.path.basename(path))
        if st["idx"] is not None:
            lst.selection_set(st["idx"])
            lst.see(st["idx"])

    def add_paths(paths):
        for p in paths:
            p = os.path.normpath(p)
            if p.lower().endswith(".mp3") and p not in TAG_FILES:
                TAG_FILES.append(p)
                try:
                    st["complete"][p] = not tags_incomplete(*read_mp3_tags(p))
                except Exception:
                    st["complete"][p] = False
        refresh_list()
        if st["idx"] is None and TAG_FILES:
            lst.selection_set(0)
            select(0)

    def do_add_files():
        paths = filedialog.askopenfilenames(title=T("tag_pick_mp3"),
                                            filetypes=[("MP3", "*.mp3")])
        if paths:
            add_paths(paths)

    def do_add_folder():
        d = filedialog.askdirectory()
        if d:
            add_paths(os.path.join(d, f) for f in sorted(os.listdir(d), key=str.lower))

    def load(idx):
        path = TAG_FILES[idx]
        st["idx"] = idx
        results.delete(0, "end")
        st["results"] = []
        try:
            data, cover = read_mp3_tags(path)
        except Exception as e:
            set_status(T("tag_read_failed", err=e), SM_RED)
            set_enabled(False)
            return
        set_enabled(True)
        st["loading"] = True
        for key, v in vars_.items():
            v.set(data[key])
        st["loading"] = False
        st["dirty"] = False
        show_cover(cover)
        search_var.set(guess_search_term(path, data))
        if tags_incomplete(data, cover):
            do_search(auto=True)
        else:
            set_status(T("tag_complete"))

    def select(idx):
        if idx == st["idx"]:
            return
        if st["dirty"]:
            ans = messagebox.askyesnocancel(T("tag_unsaved_t"), T("tag_unsaved"))
            if ans is None:
                lst.selection_clear(0, "end")
                lst.selection_set(st["idx"])
                return
            if ans and not do_save():
                lst.selection_clear(0, "end")
                lst.selection_set(st["idx"])
                return
        load(idx)

    def on_list_select(_evt):
        sel = lst.curselection()
        if sel:
            select(sel[0])

    def fetch_cover(url, path):
        def run():
            data = _fetch_thumbnail(url)

            def done():
                if data and st["idx"] is not None and TAG_FILES[st["idx"]] == path:
                    show_cover(data)
                    st["dirty"] = True
            ui(done)
        run_task(run)

    def apply_result(res, only_missing):
        for key, v in vars_.items():
            if res.get(key) and (not only_missing or not v.get().strip()):
                v.set(res[key])
        st["dirty"] = True
        if res.get("cover_url") and (not only_missing or not st["cover"]):
            fetch_cover(res["cover_url"], TAG_FILES[st["idx"]])

    def do_search(auto=False):
        term = search_var.get().strip()
        if not term or st["idx"] is None:
            return
        path = TAG_FILES[st["idx"]]
        set_status(T("tag_searching"))
        btn_search.config(state="disabled")

        def run():
            try:
                res, err = search_itunes(term), None
            except Exception as e:
                res, err = [], e

            def done():
                btn_search.config(state="normal")
                if st["idx"] is None or TAG_FILES[st["idx"]] != path:
                    return
                st["results"] = res
                results.delete(0, "end")
                for r in res:
                    extra = " · ".join(x for x in (r["album"], r["year"]) if x)
                    results.insert("end", f'{r["artist"]} – {r["title"]}' + (f"   ({extra})" if extra else ""))
                if err:
                    set_status(T("tag_search_failed", err=err), SM_RED)
                elif not res:
                    set_status(T("tag_no_results"), SM_RED)
                elif auto:
                    results.selection_set(0)
                    apply_result(res[0], only_missing=True)
                    set_status(T("tag_auto_filled"), "#2563eb")
                else:
                    set_status("")
            ui(done)
        run_task(run)

    def on_result_click(_evt):
        sel = results.curselection()
        if sel and st["results"]:
            apply_result(st["results"][sel[0]], only_missing=False)
            set_status(T("tag_applied"), "#2563eb")

    def do_change_cover():
        p = filedialog.askopenfilename(title=T("tag_pick_image"),
                                       filetypes=[("Images", "*.jpg *.jpeg *.png")])
        if p:
            with open(p, "rb") as f:
                show_cover(f.read())
            st["dirty"] = True

    def do_remove_cover():
        show_cover(None)
        st["dirty"] = True

    def do_save():
        if st["idx"] is None:
            return False
        path = TAG_FILES[st["idx"]]
        data = {k: v.get().strip() for k, v in vars_.items()}
        new_path = path
        if rename_var.get() and data["artist"] and data["title"]:
            new_path = os.path.join(os.path.dirname(path),
                                    _safe_filename(f'{data["artist"]} - {data["title"]}') + ".mp3")
            if (os.path.normcase(new_path) != os.path.normcase(path)
                    and os.path.exists(new_path)):
                messagebox.showerror(T("error"), T("tag_exists", name=os.path.basename(new_path)))
                return False
        try:
            write_mp3_tags(path, data, st["cover"])
            if new_path != path:
                os.rename(path, new_path)
        except Exception as e:
            messagebox.showerror(T("error"), T("tag_save_failed", err=e))
            return False
        st["complete"].pop(path, None)
        st["complete"][new_path] = not tags_incomplete(data, st["cover"])
        TAG_FILES[st["idx"]] = new_path
        st["dirty"] = False
        refresh_list()
        set_status(T("tag_saved", name=os.path.basename(new_path)), SM_GREEN)
        return True

    btn_files.config(command=do_add_files)
    btn_folder.config(command=do_add_folder)
    btn_search.config(command=do_search)
    btn_cover_change.config(command=do_change_cover)
    btn_cover_remove.config(command=do_remove_cover)
    btn_save.config(command=do_save)
    lst.bind("<<ListboxSelect>>", on_list_select)
    results.bind("<<ListboxSelect>>", on_result_click)

    set_enabled(False)
    if TAG_FILES:
        for p in TAG_FILES:
            try:
                st["complete"][p] = not tags_incomplete(*read_mp3_tags(p))
            except Exception:
                st["complete"][p] = False
        refresh_list()

    nb.add(frame, text=T("tab_tags"))


# ── Tab 5 : Setup ────────────────────────────────────────────────────────────

def build_setup_tab(nb):
    frame = ttk.Frame(nb, padding=24)
    frame.columnconfigure(1, weight=1)

    tk.Label(frame, text=T("tools_loc"),
             fg="#555555", anchor="w", bg=SM_BG,
             font=(SM_FONT, 9)).grid(row=0, column=0, columnspan=4, sticky="w")
    tk.Label(frame, text=TOOLS_DIR, fg="#2563eb", wraplength=460, anchor="w",
             bg=SM_BG, font=(SM_FONT, 9)).grid(row=1, column=0, columnspan=4, sticky="w", pady=(0, 14))

    tk.Frame(frame, bg=SM_DGREY, height=1).grid(row=2, column=0, columnspan=4, sticky="ew", pady=(0, 10))

    prog_var = tk.StringVar(value="")
    progress = ttk.Progressbar(frame, length=460, mode="determinate", maximum=100)
    stat_labels = {}

    def do_install(key, fn, btn_ref):
        btn_ref.config(state="disabled")
        prog_var.set(T("preparing", key=key))
        progress["value"] = 0

        def run():
            def on_prog(dl, tot):
                if tot:
                    progress["value"] = dl / tot * 100

            try:
                fn(on_progress=on_prog, on_status=prog_var.set)
                prog_var.set(T("installed_ok", key=key))
                progress["value"] = 100
                btn_ref.config(text=T("update"), state="normal")
                stat_labels[key].config(text=T("available"), fg=SM_GREEN)
            except Exception as e:
                prog_var.set(T("fail_prefix", err=e))
                btn_ref.config(state="normal")

        run_task(run)

    status = tools_status()
    for i, (key, desc_key, size, fn, _req) in enumerate(TOOL_ROWS):
        ada = status[key][0]

        tk.Label(frame, text=key, font=(SM_FONT, 10, "bold"),
                 anchor="w", width=10, bg=SM_BG, fg=SM_BLACK).grid(
            row=i+3, column=0, sticky="w", pady=5)
        tk.Label(frame, text=f"{T(desc_key)}  ({size})", anchor="w",
                 bg=SM_BG, fg="#444444", font=(SM_FONT, 10)).grid(
            row=i+3, column=1, sticky="w", padx=8)

        sl = tk.Label(frame, text=T("available") if ada else T("missing"),
                      fg=SM_GREEN if ada else SM_RED, width=12,
                      bg=SM_BG, font=(SM_FONT, 10))
        sl.grid(row=i+3, column=2, sticky="e")
        stat_labels[key] = sl

        b = sm_btn(frame, T("update") if ada else T("install"), padx=10, pady=4)
        b.config(command=lambda k=key, f=fn, bt=b: do_install(k, f, bt))
        b.grid(row=i+3, column=3, padx=(10, 0))

    tk.Label(frame, textvariable=prog_var, fg="#555555", wraplength=460,
             anchor="w", bg=SM_BG, font=(SM_FONT, 9)).grid(
        row=7, column=0, columnspan=4, sticky="w", pady=(16, 2))
    progress.grid(row=8, column=0, columnspan=4, sticky="ew")

    nb.add(frame, text=T("tab_setup"))


# ── Tab : Sync HP (SkinPlayer) ──────────────────────────────────────────────

SYNC = [None]       # server yang sedang jalan; tetap hidup saat bahasa diganti
SYNC_ERR = [""]


def sync_apply():
    """Hidupkan / matikan server sesuai pengaturan yang tersimpan."""
    if SYNC[0]:
        SYNC[0].stop()
        SYNC[0] = None
    SYNC_ERR[0] = ""
    folder = CONFIG.get("sync_folder")
    if not folder or not CONFIG.get("sync_on", True):
        return
    if not CONFIG.get("sync_code"):
        CONFIG["sync_code"] = phonesync.new_code()
        save_config(CONFIG)
    server = phonesync.SyncServer(folder, CONFIG["sync_code"], receive=CONFIG.get("sync_receive", True))
    try:
        server.start()
        SYNC[0] = server
    except OSError as e:
        SYNC_ERR[0] = str(e)


PC_STATE = {}       # id PC -> {"text": fungsi, "color", "stop"}; tetap ada saat bahasa diganti


def pc_connect(pc):
    """Hubungi PC tersimpan; bila alamatnya berubah, cari lagi di jaringan."""
    peer = phonesync.PeerClient(pc["ip"], pc["port"], pc["code"])
    try:
        pc["name"] = peer.hello()
        return peer
    except phonesync.PeerError as e:
        found = [a for a in phonesync.discover(pc["code"]) if a != (pc["ip"], pc["port"])]
        if not found:
            raise e
    pc["ip"], pc["port"] = found[0]
    peer = phonesync.PeerClient(pc["ip"], pc["port"], pc["code"])
    pc["name"] = peer.hello()
    return peer


def pc_sync_run(pc, folder, own_id, state):
    """Jalan di thread. Teks disimpan sebagai fungsi supaya ikut berganti bahasa."""
    def show(color, key, **kw):
        state.update(text=lambda: T(key, **kw), color=color)
    try:
        show("#2563eb", "pc_connecting")
        old = (pc["ip"], pc["port"], pc["name"])
        peer = pc_connect(pc)
        if old != (pc["ip"], pc["port"], pc["name"]):
            save_config(CONFIG)
        show("#2563eb", "pc_comparing")
        r = phonesync.sync_with(peer, folder, own_id, stop=state["stop"],
                                progress=lambda i, n, name: show("#2563eb", "pc_progress", i=i, n=n, name=name[:60]))
        key = ("pc_stopped" if r["stopped"] else "pc_failed" if r["fail"]
               else "pc_done" if r["total"] else "pc_uptodate")
        state["text"] = lambda: T(key, got=r["got"], sent=r["sent"], fail=r["fail"]) + (T("pc_blocked") if r["blocked"] else "")
        state["color"] = SM_RED if r["fail"] else "#555555" if r["stopped"] else SM_GREEN
    except phonesync.PeerError as e:
        show(SM_RED, f"pc_e_{e}")
    except Exception as e:
        msg = str(e)
        state.update(text=lambda: msg, color=SM_RED)
    finally:
        state["runs"] = state.get("runs", 0) + 1    # tanda bagi tab untuk menghitung ulang lagu
        state["stop"] = None


def build_pc_section(frame, count_songs):
    box = tk.Frame(frame, bg=SM_BG)
    head = tk.Frame(box, bg=SM_BG)
    head.pack(fill="x")
    tk.Label(head, text=T("pc_heading"), font=(SM_FONT, 11, "bold"), bg=SM_BG, fg=SM_BLACK).pack(side="left")
    note = tk.Label(head, bg=SM_BG, fg="#555555", font=(SM_FONT, 9))
    rows = tk.Frame(box, bg=SM_BG)
    rows.pack(fill="x", pady=(4, 0))
    live = []

    def ui(fn):
        try:
            frame.after(0, fn)
        except (tk.TclError, RuntimeError):
            pass

    def draw():
        live.clear()
        for w in rows.winfo_children():
            w.destroy()
        pcs = CONFIG.get("sync_pcs", [])
        if not pcs:
            tk.Label(rows, text=T("pc_none"), bg=SM_BG, fg="#555555", font=(SM_FONT, 9)).pack(anchor="w")
        for pc in pcs:
            r = tk.Frame(rows, bg=SM_BG)
            r.pack(fill="x", pady=2)
            tk.Button(r, text=T("pc_remove"), command=lambda pc=pc: remove(pc), bg=SM_BG, fg="#2563eb", relief="flat",
                      bd=0, cursor="hand2", font=(SM_FONT, 9), activebackground=SM_BG).pack(side="right", padx=(8, 0))
            b = sm_btn(r, T("pc_sync"), command=lambda pc=pc: press(pc), padx=10, pady=3)
            b.pack(side="right")
            name = tk.Label(r, bg=SM_BG, fg=SM_BLACK, font=(SM_FONT, 10, "bold"))
            name.pack(side="left")
            st = tk.Label(r, bg=SM_BG, font=(SM_FONT, 9), anchor="w", justify="left", wraplength=430)
            st.pack(side="left", padx=10)
            live.append([pc, name, b, st, PC_STATE.get(pc["id"], {}).get("runs", 0)])

    def press(pc):
        state = PC_STATE.setdefault(pc["id"], {"stop": None})
        if state["stop"]:
            state["stop"].set()
            return
        folder = CONFIG.get("sync_folder")
        if not folder:
            messagebox.showwarning("MediaTools", T("pc_need_folder"))
            return
        own = phonesync.SyncServer(folder, "").folder_id()
        state["stop"] = threading.Event()
        run_task(lambda: pc_sync_run(pc, folder, own, state))

    def remove(pc):
        if messagebox.askyesno("MediaTools", T("pc_remove_q", name=pc["name"])):
            state = PC_STATE.pop(pc["id"], None)
            if state and state["stop"]:
                state["stop"].set()
            CONFIG["sync_pcs"] = [x for x in CONFIG.get("sync_pcs", []) if x is not pc]
            save_config(CONFIG)
            draw()

    def add():
        text = simpledialog.askstring(T("pc_add_t"), T("pc_add_q"), parent=frame)
        if not text:
            return
        code = phonesync.clean_code(text)
        if not code:
            messagebox.showwarning("MediaTools", T("pc_bad_code"))
        elif code == CONFIG.get("sync_code"):
            messagebox.showwarning("MediaTools", T("pc_e_self"))
        else:
            find(code, None)

    def find(code, ip):
        btn_add.config(state="disabled")
        note.config(text=T("pc_searching"), fg="#555555")

        def run():
            err, pc = None, None
            found = [(ip, phonesync.PORT)] if ip else phonesync.discover(code)
            if found:
                try:
                    peer = phonesync.PeerClient(*found[0], code)
                    pc = {"name": peer.hello(), "code": code, "ip": found[0][0], "port": found[0][1]}
                    pc["id"] = phonesync.sign(code, "PC")[:16]
                except phonesync.PeerError as e:
                    err = f"pc_e_{e}"

            def done():
                btn_add.config(state="normal")
                note.config(text="")
                if pc:
                    CONFIG["sync_pcs"] = [x for x in CONFIG.get("sync_pcs", []) if x["id"] != pc["id"]] + [pc]
                    save_config(CONFIG)
                    PC_STATE[pc["id"]] = {"stop": None, "text": lambda: T("pc_added"), "color": SM_GREEN}
                    draw()
                elif err:
                    messagebox.showerror("MediaTools", T(err))
                else:
                    addr = simpledialog.askstring(T("pc_add_t"), T("pc_ip_q"), parent=frame)
                    if addr and addr.strip():
                        find(code, addr.strip())
            ui(done)
        run_task(run)

    def tick():
        if not frame.winfo_exists():
            return
        for item in live:
            pc, name, b, st, runs = item
            state = PC_STATE.get(pc["id"], {})
            busy = bool(state.get("stop"))
            name.config(text=pc["name"])
            b.config(text=T("pc_stop") if busy else T("pc_sync"))
            if "text" in state:
                st.config(text=state["text"](), fg=state["color"])
            if state.get("runs", 0) != runs:
                item[4] = state.get("runs", 0)
                count_songs()
        frame.after(400, tick)

    btn_add = sm_btn(head, T("pc_add"), command=add, accent=False, padx=10, pady=3)
    btn_add.pack(side="left", padx=10)
    note.pack(side="left")
    draw()
    tick()
    return box


def build_sync_tab(nb):
    frame = ttk.Frame(nb, padding=20)
    tk.Label(frame, text=T("sync_heading"), font=(SM_FONT, 12, "bold"), bg=SM_BG, fg=SM_BLACK).pack(anchor="w")
    tk.Label(frame, text=T("sync_sub"), font=(SM_FONT, 10), bg=SM_BG, fg="#555555", justify="left").pack(anchor="w", pady=(2, 12))

    row = tk.Frame(frame, bg=SM_BG)
    row.pack(fill="x")
    tk.Label(row, text=T("sync_folder"), bg=SM_BG, fg=SM_BLACK, font=(SM_FONT, 10)).pack(side="left")
    folder_lbl = tk.Label(row, fg="#2563eb", bg=SM_BG, wraplength=460, justify="left", font=(SM_FONT, 10))
    folder_lbl.pack(side="left", padx=8)
    count_lbl = tk.Label(frame, bg=SM_BG, fg="#555555", font=(SM_FONT, 9))

    on_var = tk.BooleanVar(value=CONFIG.get("sync_on", True))
    receive_var = tk.BooleanVar(value=CONFIG.get("sync_receive", True))

    pair = tk.Frame(frame, bg=SM_BG)
    qr_lbl = tk.Label(pair, bg=SM_BG)
    qr_lbl.pack(side="left")
    side = tk.Frame(pair, bg=SM_BG)
    side.pack(side="left", padx=18, anchor="n", pady=8)
    tk.Label(side, text=T("sync_pair"), bg=SM_BG, fg=SM_BLACK, justify="left", font=(SM_FONT, 10)).pack(anchor="w")
    code_lbl = tk.Label(side, bg=SM_GREY, fg=SM_BLACK, font=("Consolas", 14, "bold"), padx=10, pady=6)
    code_lbl.pack(anchor="w", pady=6)
    addr_lbl = tk.Label(side, bg=SM_BG, fg="#555555", font=(SM_FONT, 9), justify="left", wraplength=360)
    addr_lbl.pack(anchor="w", pady=(0, 8))

    phone_row = tk.Frame(frame, bg=SM_BG)
    status = tk.Label(phone_row, bg=SM_BG, fg="#555555", font=(SM_FONT, 10), justify="left", wraplength=540, anchor="w")
    shown = {"qr": None}
    pressed_note = [""]
    counted = [None]

    def count_songs():
        folder = CONFIG.get("sync_folder")

        def run():
            n = len(phonesync.list_audio(folder)) if folder and os.path.isdir(folder) else 0
            try:
                frame.after(0, lambda: count_lbl.config(text=T("sync_count", n=n) if folder else ""))
            except (tk.TclError, RuntimeError):
                pass        # tab sudah dibangun ulang
        threading.Thread(target=run, daemon=True).start()

    def draw_qr():
        s = SYNC[0]
        text = s.qr_text() if s else None
        if text == shown["qr"]:
            return
        shown["qr"] = text
        if not s:
            pair.pack_forget()
            return
        code_lbl.config(text=phonesync.show_code(s.code))
        addr_lbl.config(text=T("sync_addr", ip=", ".join(phonesync.local_ips()) or "?"))
        try:
            import segno
            buf = io.BytesIO()
            segno.make(text, error="m", micro=False).save(buf, kind="png", scale=4, border=2)
            img = tk.PhotoImage(data=base64.b64encode(buf.getvalue()))
            qr_lbl.config(image=img, text="")
            qr_lbl.image = img
        except ImportError:
            qr_lbl.config(text=T("sync_no_qr"), image="", font=(SM_FONT, 9), fg="#555555")
        pair.pack(fill="x", pady=(6, 0), before=phone_row)

    def refresh():
        folder_lbl.config(text=CONFIG.get("sync_folder") or T("sync_none"))
        btn.config(state="normal" if SYNC[0] else "disabled")
        draw_qr()

    def status_text():
        s = SYNC[0]
        if SYNC_ERR[0]:
            return T("sync_err", err=SYNC_ERR[0]), SM_RED
        if not s:
            return T("sync_off"), "#555555"
        r, dev = s.report, s.device
        state = r.get("state")
        if state in ("asking", "running"):
            return T("sync_r_" + state, dev=dev, n=r.get("n", "?"), up=r.get("up", "0")), "#2563eb"
        if state == "done":
            if counted[0] is not r:     # lagu dari HP baru saja masuk
                counted[0] = r
                count_songs()
            key = "sync_r_failed" if r.get("fail", "0") != "0" else "sync_r_done"
            return T(key, dev=dev, ok=r.get("ok", "0"), up=r.get("up", "0"), fail=r.get("fail", "0")), SM_RED if key.endswith("failed") else SM_GREEN
        if state in ("uptodate", "declined"):
            return T("sync_r_" + state, dev=dev), SM_GREEN if state == "uptodate" else "#555555"
        if pressed_note[0]:
            return pressed_note[0], "#2563eb"
        if s.connected:
            return T("sync_connected", dev=dev), SM_GREEN
        return T("sync_wait_phone"), "#555555"

    def tick():
        if not frame.winfo_exists():
            return
        text, color = status_text()
        status.config(text=text, fg=color)
        frame.after(700, tick)

    def pick():
        d = filedialog.askdirectory(initialdir=CONFIG.get("sync_folder") or os.path.expanduser("~/Music"))
        if d:
            CONFIG["sync_folder"] = d
            CONFIG["sync_on"] = True
            on_var.set(True)
            save_config(CONFIG)
            sync_apply()
            refresh()
            count_songs()

    def toggle():
        CONFIG["sync_on"] = on_var.get()
        save_config(CONFIG)
        sync_apply()
        refresh()

    def toggle_receive():
        CONFIG["sync_receive"] = receive_var.get()
        save_config(CONFIG)
        if SYNC[0]:
            SYNC[0].receive = receive_var.get()

    def renew():
        if messagebox.askyesno("MediaTools", T("sync_newcode_q")):
            CONFIG["sync_code"] = phonesync.new_code()
            save_config(CONFIG)
            sync_apply()
            refresh()

    def do_sync():
        s = SYNC[0]
        if s:
            pressed_note[0] = T("sync_sent") if s.connected else T("sync_sent_later")
            s.press()
            count_songs()

    sm_btn(row, T("change"), command=pick, accent=False, padx=10, pady=4).pack(side="left")
    count_lbl.pack(anchor="w", pady=(4, 0))
    checks = tk.Frame(frame, bg=SM_BG)
    checks.pack(anchor="w", pady=(4, 0))
    for key, var, cmd in (("sync_on", on_var, toggle), ("sync_receive", receive_var, toggle_receive)):
        tk.Checkbutton(checks, text=T(key), variable=var, command=cmd, bg=SM_BG, activebackground=SM_BG,
                       font=(SM_FONT, 10)).pack(side="left", padx=(0, 16))
    tk.Button(side, text=T("sync_newcode"), command=renew, bg=SM_BG, fg="#2563eb", relief="flat", bd=0,
              cursor="hand2", font=(SM_FONT, 9), activebackground=SM_BG).pack(anchor="w")
    phone_row.pack(fill="x", pady=(8, 0))
    btn = sm_btn(phone_row, T("sync_btn"), command=do_sync, padx=12, pady=5)
    btn.pack(side="left")
    status.pack(side="left", padx=12)
    tk.Frame(frame, bg=SM_GREY, height=2).pack(fill="x", pady=10)
    build_pc_section(frame, count_songs).pack(fill="x")

    refresh()
    count_songs()
    tick()
    nb.add(frame, text=T("tab_sync"))


# ── Main ─────────────────────────────────────────────────────────────────────

def build_ui(root, tab_index=0):
    """Bangun header + tab di dalam satu container supaya bisa dibangun ulang saat ganti bahasa."""
    ui = tk.Frame(root, bg=SM_BG)
    ui.pack(fill="both", expand=True)

    header = tk.Frame(ui, bg=SM_YELLOW, padx=14, pady=10)
    header.pack(fill="x")
    tk.Label(header, text="MediaTools",
             font=(SM_FONT, 16, "bold"), bg=SM_YELLOW, fg=SM_BLACK).pack(side="left")
    tk.Label(header, text=T("by"),
             font=(SM_FONT, 10), bg=SM_YELLOW, fg="#444444").pack(side="left", padx=10)

    sm_btn(header, T("about"), command=lambda: show_about(root),
           accent=False, padx=10, pady=3).pack(side="right")

    lang_box = tk.Frame(header, bg=SM_BLACK, padx=1, pady=1)
    lang_box.pack(side="right", padx=(0, 10))

    def show_update():
        if not header.winfo_exists():
            return
        if UPDATE["info"]:
            b = sm_btn(header, T("upd_btn", v=UPDATE["info"]["version"]), command=lambda: start_update(root),
                       padx=10, pady=3)
            b.config(bg=SM_BLACK, fg=SM_YELLOW, activebackground="#333333", activeforeground=SM_YELLOW)
            b.pack(side="right", padx=(0, 10))
        else:
            header.after(1000, show_update)
    show_update()
    nb = ttk.Notebook(ui)

    def switch_lang(code):
        if code == LANG[0]:
            return
        if BUSY[0] > 0:
            messagebox.showwarning(T("busy_t"), T("busy"))
            return
        LANG[0] = code
        CONFIG["lang"] = code
        save_config(CONFIG)
        current = nb.index(nb.select())
        ui.destroy()
        build_ui(root, current)

    for code in LANGS:
        active = code == LANG[0]
        tk.Button(lang_box, text=code.upper(), command=lambda c=code: switch_lang(c),
                  bg=SM_BLACK if active else SM_YELLOW,
                  fg=SM_YELLOW if active else SM_BLACK,
                  activebackground=SM_BLACK, activeforeground=SM_YELLOW,
                  font=(SM_FONT, 9, "bold"), relief="flat", bd=0,
                  padx=8, pady=2, cursor="hand2").pack(side="left")

    nb.pack(fill="both", expand=True, padx=12, pady=(8, 12))

    build_converter_tab(nb)
    build_youtube_tab(nb)
    build_playlist_tab(nb)
    build_tag_tab(nb)
    build_sync_tab(nb)
    build_setup_tab(nb)
    nb.select(tab_index)


def main():
    root = tk.Tk()
    root.title("MediaTools — Sandy Mind")
    root.resizable(True, True)
    root.geometry("800x700")
    root.minsize(760, 640)
    root.configure(bg=SM_BG)

    apply_sm_theme(root)
    threading.Thread(target=updater.clean, daemon=True).start()
    update_check()
    sync_apply()
    build_ui(root)

    root.withdraw()

    def after_splash():
        if not all_core_ready():
            show_setup_window(root, lambda: (root.deiconify(), root.focus_force()))
        else:
            root.deiconify()
            root.focus_force()

    root.after(50, lambda: show_about(root, is_splash=True, on_close=after_splash))

    root.mainloop()


if __name__ == "__main__":
    main()
