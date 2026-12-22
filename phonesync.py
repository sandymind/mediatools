"""
Sync musik PC <-> HP (SkinPlayer) lewat jaringan lokal.

HP yang memulai: ia meminta daftar file, membandingkan, mengunduh yang baru, lalu mengirim
lagu yang belum ada di PC.
Kode pairing (80 bit) hanya berpindah lewat QR / diketik, tidak pernah dikirim di jaringan:
setiap permintaan ditandatangani HMAC-SHA256, dan daftar file dari PC juga ditandatangani.
Server ini hanya bekerja di dalam folder musik yang dipilih. Lagu dari HP hanya ditambahkan:
file yang sudah ada tidak pernah ditimpa atau dihapus.
"""
import base64
import hashlib
import hmac
import http.server
import os
import re
import secrets
import shutil
import socket
import threading
import time
import urllib.parse

PORT = 47631
AUDIO_EXT = {".mp3", ".flac", ".wav", ".m4a", ".aac", ".ogg", ".opus"}
WAIT_SECONDS = 25
MAX_UPLOAD = 2 * 1024 ** 3
SPARE_BYTES = 200 * 1024 ** 2
PART = re.compile(r"^\.skinsync-[0-9a-f]{16}\.part$")
RESERVED = re.compile(r"^(con|prn|aux|nul|com\d|lpt\d)$", re.I)


def new_code():
    return base64.b32encode(secrets.token_bytes(10)).decode()


def show_code(code):
    return "-".join(code[i:i + 4] for i in range(0, len(code), 4))


def sign(code, *parts):
    msg = b"\n".join(p if isinstance(p, bytes) else p.encode() for p in parts)
    return hmac.new(code.encode(), msg, hashlib.sha256).hexdigest()


def local_ips():
    """Alamat IPv4 PC ini; yang dipakai untuk keluar jaringan ditaruh paling depan."""
    ips = []
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("192.0.2.1", 9))  # hanya memilih rute, tidak ada data terkirim
            ips.append(s.getsockname()[0])
    except OSError:
        pass
    try:
        ips += [a[4][0] for a in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET)]
    except OSError:
        pass
    return [ip for ip in dict.fromkeys(ips) if not ip.startswith(("127.", "169.254."))]


def list_audio(folder):
    """[(path relatif dengan '/', ukuran, mtime)] untuk semua file audio, termasuk subfolder."""
    out = []
    for base, dirs, files in os.walk(folder):
        dirs[:] = [d for d in dirs if not d.startswith((".", "$"))]
        for name in files:
            if name.startswith(".") or os.path.splitext(name)[1].lower() not in AUDIO_EXT:
                continue
            full = os.path.join(base, name)
            try:
                st = os.stat(full)
            except OSError:
                continue
            if st.st_size > 0:
                out.append((os.path.relpath(full, folder).replace(os.sep, "/"), st.st_size, int(st.st_mtime)))
    out.sort(key=lambda f: f[0].lower())
    return out


def safe_path(rel):
    """Path dari HP -> path relatif yang sah di Windows, atau None bila tidak boleh dipakai."""
    parts = rel.split("/")
    if not rel or len(rel) > 400 or any(p.strip(" .") == "" for p in parts):
        return None     # kosong, '.', '..'
    out = []
    for p in parts:
        p = re.sub(r'[<>:"\\|?*\x00-\x1f]', "_", p).strip(" ").rstrip(".")
        if RESERVED.match(p.split(".")[0].strip()):
            p = "_" + p
        out.append(p)
    if out[-1].startswith(".") or os.path.splitext(out[-1])[1].lower() not in AUDIO_EXT:
        return None
    return "/".join(out)


class SyncServer:
    def __init__(self, folder, code, port=PORT, receive=True):
        self.folder = folder
        self.receive = receive      # boleh menerima lagu dari HP
        self.code = code
        self.port = port
        self.name = socket.gethostname()
        self.pressed = 0            # waktu (ms) tombol Sync terakhir ditekan; 0 = belum
        self.device = None          # HP terakhir yang terhubung
        self.seen = 0.0
        self.report = {}            # laporan terakhir dari HP
        self._bell = threading.Condition()
        self._http = None
        self._udp = None

    # ── hidup / mati ──
    def start(self):
        server = self
        self._clean()

        class Handler(_Handler):
            sync = server

        self._http = _Http(("", self.port), Handler)
        self.port = self._http.server_address[1]
        threading.Thread(target=self._http.serve_forever, daemon=True).start()
        try:
            self._udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            self._udp.bind(("", self.port))
            threading.Thread(target=self._discovery, args=(self._udp,), daemon=True).start()
        except OSError:
            self._udp = None        # tanpa pencarian otomatis; QR tetap berisi alamat PC

    def stop(self):
        http_, udp = self._http, self._udp
        self._http = self._udp = None
        with self._bell:
            self._bell.notify_all()
        if udp:
            udp.close()
        if http_:
            http_.shutdown()
            http_.server_close()

    def _clean(self):
        """Buang sisa kiriman yang terputus bila MediaTools ditutup di tengah jalan."""
        try:
            for name in os.listdir(self.folder):
                if PART.match(name):
                    os.remove(os.path.join(self.folder, name))
        except OSError:
            pass

    def folder_id(self):
        """Penanda folder ini, supaya HP tidak mencampur catatan dari folder atau PC lain."""
        where = os.path.normcase(os.path.realpath(self.folder))
        return hashlib.sha256(f"{self.name}\n{where}".encode("utf-8", "surrogatepass")).hexdigest()[:16]

    @property
    def running(self):
        return self._http is not None

    @property
    def connected(self):
        return self.device is not None and time.time() - self.seen < WAIT_SECONDS + 10

    def press(self):
        """Tombol Sync: HP yang sedang menunggu langsung diberi tahu, yang lain saat terhubung lagi."""
        with self._bell:
            self.pressed = int(time.time() * 1000)
            self.report = {}
            self._bell.notify_all()

    def wait(self, known):
        end = time.time() + WAIT_SECONDS
        with self._bell:
            while self.running and self.pressed in (0, known):
                left = end - time.time()
                if left <= 0:
                    break
                self._bell.wait(left)
            return self.pressed

    def qr_text(self):
        return "|".join(["SKINPLAYER-SYNC", "1", ",".join(local_ips()), str(self.port), self.code,
                         self.name.replace("|", " ")])

    # ── HP mencari PC setelah alamatnya berubah ──
    def _discovery(self, udp):
        while True:
            try:
                data, addr = udp.recvfrom(512)
            except ConnectionResetError:
                continue
            except OSError:
                return
            parts = data.decode("ascii", "replace").split(" ")
            if len(parts) != 3 or parts[0] != "SKINSYNC1":
                continue
            if not hmac.compare_digest(parts[2].encode(), sign(self.code, "Q", parts[1]).encode()):
                continue
            reply = f"SKINSYNC1 {self.port} {sign(self.code, 'D', parts[1], str(self.port))}"
            try:
                udp.sendto(reply.encode(), addr)
            except OSError:
                pass


class _Http(http.server.ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = False     # di Windows, reuse membuat dua program bisa memakai port yang sama

    def handle_error(self, request, client_address):
        pass                        # HP pindah jaringan atau membatalkan; ia akan mencoba lagi


class _Handler(http.server.BaseHTTPRequestHandler):
    sync = None
    timeout = 40

    def log_message(self, *a):
        pass

    def _allowed(self):
        """Nonce bila permintaan ini ditandatangani dengan kode pairing; selain itu dijawab 403."""
        s = self.sync
        nonce = self.headers.get("X-Sync-Nonce", "")
        auth = self.headers.get("X-Sync-Auth", "")
        good = sign(s.code, self.command, self.path, nonce)
        if len(nonce) < 16 or not hmac.compare_digest(auth.encode(), good.encode()):
            self._text(403, "pairing", nonce)
            return None
        s.device = urllib.parse.unquote_plus(self.headers.get("X-Sync-Device", "HP"))[:60]
        s.seen = time.time()
        return nonce

    def do_PUT(self):
        nonce = self._allowed()
        if nonce is None:
            return
        url = urllib.parse.urlsplit(self.path)
        q = dict(urllib.parse.parse_qsl(url.query))
        if url.path != "/upload":
            return self._text(404, "?", nonce)
        try:
            status, answer = self._receive(q.get("p", ""), nonce)
        except OSError:
            status, answer = 500, "write"
        self._text(status, answer, nonce)

    def _receive(self, rel, nonce):
        """Isi = lagu + 64 huruf HMAC atas SHA-256-nya. Baru masuk folder setelah lengkap dan cocok."""
        s = self.sync
        length = self.headers.get("Content-Length", "")
        size = int(length) - 64 if length.isdigit() else 0
        rel = safe_path(rel)
        if not s.receive:
            return 423, "off"
        if not os.path.isdir(s.folder):
            return 409, "folder"
        if rel is None or not 0 < size <= MAX_UPLOAD:
            return 400, "file"
        root = os.path.realpath(s.folder)
        if shutil.disk_usage(root).free < size + SPARE_BYTES:
            left = size + 64            # habiskan isinya, supaya HP sempat membaca alasannya
            while left > 0 and (chunk := self.rfile.read(min(256 * 1024, left))):
                left -= len(chunk)
            return 507, "space"
        target = os.path.join(root, *rel.split("/"))
        parent = os.path.dirname(target)
        real = os.path.realpath(parent)     # subfolder bisa berupa tautan ke tempat lain
        if real != root and not real.startswith(root.rstrip(os.sep) + os.sep):
            return 400, "file"
        part = os.path.join(root, f".skinsync-{secrets.token_hex(8)}.part")
        try:
            digest = hashlib.sha256()
            with open(part, "xb") as f:
                left = size
                while left > 0:
                    chunk = self.rfile.read(min(256 * 1024, left))
                    if not chunk:
                        return 400, "cut"
                    f.write(chunk)
                    digest.update(chunk)
                    left -= len(chunk)
                    s.seen = time.time()
            good = sign(s.code, "B", nonce, digest.hexdigest())
            if not hmac.compare_digest(self.rfile.read(64), good.encode()):
                return 400, "damaged"
            os.makedirs(parent, exist_ok=True)
            stem, ext = os.path.splitext(target)
            for i in range(1, 100):
                name = target if i == 1 else f"{stem} ({i}){ext}"
                if os.path.lexists(name):
                    continue
                try:
                    os.rename(part, name)   # di Windows gagal bila nama itu sudah ada, jadi tidak menimpa
                except FileExistsError:
                    continue
                st = os.stat(name)
                return 200, f"{st.st_size}\t{int(st.st_mtime)}\t{os.path.relpath(name, root).replace(os.sep, '/')}"
            return 400, "name"
        finally:
            if os.path.exists(part):
                os.remove(part)

    def do_GET(self):
        s = self.sync
        nonce = self._allowed()
        if nonce is None:
            return
        url = urllib.parse.urlsplit(self.path)
        q = dict(urllib.parse.parse_qsl(url.query))
        if url.path == "/hello":
            return self._text(200, s.name, nonce)
        if url.path == "/manifest":
            if not os.path.isdir(s.folder):     # jangan pernah kirim daftar kosong bila folder hilang
                return self._text(409, "folder", nonce)
            files = list_audio(s.folder)
            # Baris yang tidak dimulai angka dilewati oleh SkinPlayer versi lama.
            head = f"ID\t0\t{s.folder_id()}\n" + ("UPLOAD\t0\t1\n" if s.receive else "")
            return self._text(200, head + "".join(f"{size}\t{mtime}\t{path}\n" for path, size, mtime in files) + "END", nonce)
        if url.path == "/wait":
            known = int(q["v"]) if q.get("v", "").isdigit() else 0
            answer = s.wait(known)
            s.seen = time.time()
            return self._text(200, str(answer), nonce)
        if url.path == "/report":
            s.report = q
            return self._text(200, "ok", nonce)
        if url.path == "/file":
            return self._file(q.get("p", ""))
        return self._text(404, "?", nonce)

    def _text(self, status, body, nonce):
        data = body.encode("utf-8", "surrogatepass")
        self.send_response(status)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("X-Sync-Sig", sign(self.sync.code, "R", nonce, data))
        self.end_headers()
        self.wfile.write(data)

    def _file(self, rel):
        root = os.path.realpath(self.sync.folder)
        full = os.path.realpath(os.path.join(root, rel))
        try:
            inside = os.path.commonpath([root, full]) == root
        except ValueError:
            inside = False
        if not inside or os.path.splitext(full)[1].lower() not in AUDIO_EXT or not os.path.isfile(full):
            return self.send_error(404)
        try:
            f = open(full, "rb")
        except OSError:
            return self.send_error(404)
        with f:
            left = os.fstat(f.fileno()).st_size
            self.send_response(200)
            self.send_header("Content-Length", str(left))
            self.end_headers()
            while left > 0:
                chunk = f.read(min(256 * 1024, left))
                if not chunk:
                    break
                self.wfile.write(chunk)
                left -= len(chunk)
                self.sync.seen = time.time()
