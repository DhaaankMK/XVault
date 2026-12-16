"""Núcleo: chaves, cofre virtual cifrado e apagamento DoD 5220.22-M."""
import io, os, sys, json, uuid, struct, ctypes
from pathlib import Path
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

CHUNK = 1 << 20
CATS = {"img": "png jpg jpeg gif webp bmp svg", "snd": "mp3 wav ogg flac m4a",
        "vid": "mp4 mkv avi mov webm", "doc": "pdf doc docx txt md xls xlsx ppt pptx csv"}

def category(name):
    ext = Path(name).suffix.lower().lstrip(".")
    return next((c for c, exts in CATS.items() if ext in exts.split()), "etc")

def atomic(path, data):
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "wb") as f:
        f.write(data); f.flush(); os.fsync(f.fileno())
    os.replace(tmp, path)

def wipe(path):
    """3 passadas (0x00, 0xFF, aleatório), verifica, renomeia e apaga."""
    path = Path(path)
    if path.is_symlink():
        return path.unlink()
    if path.stat().st_nlink == 1:
        os.chmod(path, 0o600)
        size = path.stat().st_size
        with open(path, "r+b", buffering=0) as f:
            for byte in (b"\x00", b"\xff", None):
                f.seek(0); left = size
                while left:
                    n = min(left, CHUNK)
                    left -= f.write(os.urandom(n) if byte is None else byte * n)
                os.fsync(f.fileno())
            f.seek(0, 2)
            if f.tell() != size:
                raise OSError("wipe: " + path.name)
            f.truncate(0)
    anon = path.with_name(uuid.uuid4().hex)
    path.rename(anon); anon.unlink()

def _kek(password, salt):
    return Scrypt(salt=salt, length=32, n=2**17, r=8, p=1).derive(password.encode())

class Vault:
    def __init__(self, root):
        self.root = Path(root); self.blobs = self.root / "blobs"
        self.key = None; self.index = None

    def exists(self):
        return (self.root / "header").exists()

    def _wrap(self, password):
        salt, nonce = os.urandom(32), os.urandom(12)
        atomic(self.root / "header", salt + nonce + AESGCM(_kek(password, salt)).encrypt(nonce, self.key, b"key"))

    def create(self, password, folders):
        self.blobs.mkdir(parents=True, exist_ok=True)
        if sys.platform == "win32":
            ctypes.windll.kernel32.SetFileAttributesW(str(self.root), 0x02 | 0x04)
        self.key = AESGCM.generate_key(256)
        self.index = {"dirs": list(folders), "files": {}}
        self.save(); self._wrap(password)

    def unlock(self, password):
        h = (self.root / "header").read_bytes()
        self.key = AESGCM(_kek(password, h[:32])).decrypt(h[32:44], h[44:], b"key")
        raw = (self.root / "index").read_bytes()
        self.index = json.loads(AESGCM(self.key).decrypt(raw[:12], raw[12:], b"index"))

    def change_password(self, old, new):
        h = (self.root / "header").read_bytes()
        AESGCM(_kek(old, h[:32])).decrypt(h[32:44], h[44:], b"key")
        self._wrap(new)

    def lock(self):
        self.key = self.index = None

    def save(self):
        nonce = os.urandom(12)
        atomic(self.root / "index", nonce + AESGCM(self.key).encrypt(nonce, json.dumps(self.index).encode(), b"index"))

    def free(self, path):
        stem, ext, n = str(Path(path).with_suffix("").as_posix()), Path(path).suffix, 2
        while path in self.index["files"] or path in self.index["dirs"]:
            path = f"{stem} ({n}){ext}"; n += 1
        return path

    def mkdir(self, path):
        parts = path.split("/")
        for i in range(len(parts)):
            d = "/".join(parts[:i + 1])
            if d not in self.index["dirs"]:
                self.index["dirs"].append(d)

    def add(self, src, path):
        blob, aes, size = uuid.uuid4().hex, AESGCM(self.key), 0
        with (io.BytesIO(src) if isinstance(src, bytes) else open(src, "rb")) as f, open(self.blobs / blob, "wb") as out:
            data, i = f.read(CHUNK), 0
            while True:
                nxt, nonce = f.read(CHUNK), os.urandom(12)
                ct = aes.encrypt(nonce, data, f"{blob}:{i}:{not nxt}".encode())
                out.write(struct.pack(">I?", len(ct), not nxt) + nonce + ct)
                size += len(data)
                if not nxt: break
                data, i = nxt, i + 1
            out.flush(); os.fsync(out.fileno())
        path = self.free(path)
        if "/" in path: self.mkdir(path.rsplit("/", 1)[0])
        self.index["files"][path] = [blob, size]

    def read(self, path):
        blob = self.index["files"][path][0]
        aes, i, last = AESGCM(self.key), 0, False
        with open(self.blobs / blob, "rb") as f:
            while not last:
                n, last = struct.unpack(">I?", f.read(5))
                yield aes.decrypt(f.read(12), f.read(n), f"{blob}:{i}:{last}".encode())
                i += 1

    def export(self, path, dest):
        out, n = Path(dest), 2
        while out.exists():
            out = Path(dest).with_name(f"{Path(dest).stem} ({n}){Path(dest).suffix}"); n += 1
        out.parent.mkdir(parents=True, exist_ok=True)
        tmp = out.with_name(out.name + ".part")
        with open(tmp, "wb") as f:
            for piece in self.read(path): f.write(piece)
        tmp.rename(out)

    def under(self, path):
        return [p for p in self.index["files"] if p == path or p.startswith(path + "/")]

    def delete(self, path):
        for p in self.under(path):
            blob = self.index["files"].pop(p)[0]
            self.save(); wipe(self.blobs / blob)
        self.index["dirs"] = [d for d in self.index["dirs"] if d != path and not d.startswith(path + "/")]
        self.save()

    def rename(self, old, new):
        new = self.free(new)
        swap = lambda p: new + p[len(old):] if p == old or p.startswith(old + "/") else p
        self.index["dirs"] = [swap(d) for d in self.index["dirs"]]
        self.index["files"] = {swap(p): v for p, v in self.index["files"].items()}
        self.save()

    def destroy(self):
        wipe(self.root / "header")
        for f in list(self.blobs.iterdir()) + [self.root / "index"]: wipe(f)
