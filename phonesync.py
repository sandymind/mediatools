"""
Sync musik PC -> HP (SkinPlayer) lewat jaringan lokal.

HP yang mengambil: ia meminta daftar file, membandingkan, lalu mengunduh yang baru.
Kode pairing (80 bit) hanya berpindah lewat QR / diketik, tidak pernah dikirim di jaringan:
setiap permintaan ditandatangani HMAC-SHA256, dan daftar file dari PC juga ditandatangani.
Server ini hanya membaca folder musik yang dipilih, tidak pernah menulis.
"""
import base64
import hashlib
import hmac
import http.server
import os
import secrets
import socket
import threading
import time
import urllib.parse

PORT = 47631
AUDIO_EXT = {".mp3", ".flac", ".wav", ".m4a", ".aac", ".ogg", ".opus"}
WAIT_SECONDS = 25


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


class SyncServer:
    def __init__(self, folder, code, port=PORT):
        self.folder = folder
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


class _Handler(http.server.BaseHTTPRequestHandler):
    sync = None
    timeout = 40

    def log_message(self, *a):
        pass

    def do_GET(self):
        s = self.sync
        nonce = self.headers.get("X-Sync-Nonce", "")
        auth = self.headers.get("X-Sync-Auth", "")
        good = sign(s.code, "GET", self.path, nonce)
        if len(nonce) < 16 or not hmac.compare_digest(auth.encode(), good.encode()):
            return self._text(403, "pairing", nonce)
        s.device = urllib.parse.unquote_plus(self.headers.get("X-Sync-Device", "HP"))[:60]
        s.seen = time.time()
        url = urllib.parse.urlsplit(self.path)
        q = dict(urllib.parse.parse_qsl(url.query))
        if url.path == "/hello":
            return self._text(200, s.name, nonce)
        if url.path == "/manifest":
            if not os.path.isdir(s.folder):     # jangan pernah kirim daftar kosong bila folder hilang
                return self._text(409, "folder", nonce)
            files = list_audio(s.folder)
            return self._text(200, "".join(f"{size}\t{mtime}\t{path}\n" for path, size, mtime in files) + "END", nonce)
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
