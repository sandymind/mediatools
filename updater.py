"""
Update MediaTools dari GitHub Releases: periksa versi, unduh, cocokkan SHA-256, ganti exe, buka lagi.

Windows tidak mengizinkan exe yang sedang jalan ditimpa, tetapi boleh diganti namanya: exe lama
menjadi MediaTools.exe.old (dihapus saat dibuka berikutnya) dan yang baru memakai nama aslinya.
"""
import hashlib
import json
import os
import re
import subprocess
import sys
import time
import urllib.request

API = "https://api.github.com/repos/sandymind/mediatools/releases/latest"
DOWNLOADS = "https://github.com/sandymind/mediatools/releases/download/"
ASSET = "MediaTools.exe"


def parse(version):
    m = re.fullmatch(r"v?(\d+(?:\.\d+)*)", (version or "").strip())
    if not m:
        return None
    nums = [int(x) for x in m.group(1).split(".")]
    return tuple(nums + [0] * (4 - len(nums)))


def check(current, headers):
    """Rilis yang lebih baru: {"version", "url", "size", "sha256"}, atau None bila sudah terbaru."""
    with urllib.request.urlopen(urllib.request.Request(API, headers=headers), timeout=10) as r:
        data = json.loads(r.read())
    new = parse(data.get("tag_name"))
    if not new or new <= parse(current):
        return None
    for a in data.get("assets", []):
        digest = a.get("digest") or ""
        if a["name"] == ASSET and a["browser_download_url"].startswith(DOWNLOADS) and digest.startswith("sha256:"):
            return {"version": data["tag_name"].lstrip("v"), "url": a["browser_download_url"],
                    "size": a["size"], "sha256": digest[7:].lower()}
    return None


def exe_path():
    """Lokasi exe yang sedang jalan; None bila dijalankan dari source."""
    return os.path.abspath(sys.executable) if getattr(sys, "frozen", False) else None


def download(info, exe, headers, on_progress, cancelled):
    """Unduh ke samping exe. Return path file baru, atau None bila dibatalkan."""
    part = exe + ".new"
    ok = False
    try:
        digest, got = hashlib.sha256(), 0
        with urllib.request.urlopen(urllib.request.Request(info["url"], headers=headers), timeout=60) as r, \
                open(part, "wb") as f:
            while chunk := r.read(128 * 1024):
                if cancelled():
                    return None
                f.write(chunk)
                digest.update(chunk)
                got += len(chunk)
                on_progress(got, info["size"])
        if got != info["size"] or digest.hexdigest() != info["sha256"]:
            raise ValueError("SHA-256")
        ok = True
        return part
    finally:
        if not ok and os.path.exists(part):
            os.remove(part)


def install(part, exe):
    """Tukar exe lama dengan yang baru, lalu buka yang baru. Bila gagal, exe lama dikembalikan."""
    old = exe + ".old"
    if os.path.exists(old):
        os.remove(old)
    os.rename(exe, old)
    try:
        os.rename(part, exe)
        # Tanpa ini exe baru mengira dirinya anak dari proses lama dan memakai folder sementaranya.
        env = {k: v for k, v in os.environ.items() if not k.startswith(("_PYI", "_MEI"))}
        env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
        subprocess.Popen([exe], env=env, cwd=os.path.dirname(exe), close_fds=True)
    except OSError:
        if os.path.exists(exe):
            os.remove(exe)
        os.rename(old, exe)
        raise


def clean():
    """Hapus sisa update. Proses lama butuh beberapa detik untuk benar-benar selesai."""
    exe = exe_path()
    if not exe:
        return
    for _ in range(20):
        left = [p for p in (exe + ".old",) if os.path.exists(p)]
        if not left:
            return
        try:
            os.remove(left[0])
        except OSError:
            time.sleep(1)
