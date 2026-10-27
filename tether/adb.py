"""A small client for the adb server's host and sync protocols.

Talks to the adb server (127.0.0.1:5037, the same one the `adb` command uses) over its socket
instead of running `adb` for every listing, so directory entries come back as exact numbers
(mode, 64-bit size, mtime) and file transfers report progress chunk by chunk.

Wire format follows AOSP packages/modules/adb: file_sync_protocol.h and
daemon/file_sync_service.cpp.
"""

import os
import re
import shutil
import socket
import stat
import struct
import subprocess

DEFAULT_PORT = 5037
SYNC_DATA_MAX = 64 * 1024
PATH_MAX = 1024

DENT_V1 = struct.Struct("<4sIIII")                 # id mode size mtime namelen
DENT_V2 = struct.Struct("<4sIQQIIIIQqqqI")         # id error dev ino mode nlink uid gid size atime mtime ctime namelen
STAT_V1 = struct.Struct("<4sIII")                  # id mode size mtime
STAT_V2 = struct.Struct("<4sIQQIIIIQqqq")          # as DENT_V2 without namelen
HEADER = struct.Struct("<4sI")                     # id + length (requests, DATA, DONE, FAIL)


class AdbError(Exception):
    pass


class ServerUnavailable(AdbError):
    pass


class Cancelled(Exception):
    pass


class Entry:
    """One directory entry. `name` is the raw bytes from the device; `error` is an errno when
    the device could list the name but not stat it."""
    __slots__ = ("name", "mode", "size", "mtime", "error")

    def __init__(self, name, mode, size, mtime, error=0):
        self.name, self.mode, self.size, self.mtime, self.error = name, mode, size, mtime, error

    @property
    def is_dir(self):
        return stat.S_ISDIR(self.mode)

    @property
    def is_link(self):
        return stat.S_ISLNK(self.mode)

    @property
    def is_file(self):
        return stat.S_ISREG(self.mode)

    def __repr__(self):
        return f"Entry({self.name!r}, mode={self.mode:o}, size={self.size})"


def _recv_exact(sock, n):
    buf = bytearray()
    while len(buf) < n:
        chunk = sock.recv(n - len(buf))
        if not chunk:
            raise AdbError("the device closed the connection")
        buf += chunk
    return bytes(buf)


def _recv_all(sock):
    parts = []
    while True:
        chunk = sock.recv(65536)
        if not chunk:
            return b"".join(parts)
        parts.append(chunk)


# `adb devices -l` lines: "SERIAL   STATE key:value key:value". STATE can contain spaces
# ("no permissions (…)"), so the properties are taken from the end.
_PROP = re.compile(r"\s(usb|product|model|device|transport_id):(\S+)")


def parse_devices(text):
    devices = []
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("*") or line.startswith("List of"):
            continue
        serial, _, rest = line.partition(" ") if "\t" not in line else line.partition("\t")
        rest = rest.strip()
        props = dict(_PROP.findall(" " + rest))
        m = _PROP.search(" " + rest)
        state = (" " + rest)[: m.start()].strip() if m else rest
        devices.append({
            "serial": serial,
            "state": state,
            "usb": props.get("usb", ""),
            "product": props.get("product", ""),
            "model": props.get("model", "").replace("_", " "),
            "device": props.get("device", ""),
            "transport_id": props.get("transport_id", ""),
        })
    return devices


class Adb:
    def __init__(self, host="127.0.0.1", port=None, adb_path=None):
        self.host = host
        self.port = port or int(os.environ.get("ANDROID_ADB_SERVER_PORT", DEFAULT_PORT))
        self.adb_path = adb_path or shutil.which("adb")

    # --- host protocol ---

    def connect(self, timeout=10.0):
        try:
            return socket.create_connection((self.host, self.port), timeout=timeout)
        except OSError as e:
            raise ServerUnavailable(f"adb server not reachable on port {self.port}: {e}") from e

    def start_server(self):
        """Starts the adb server if it is not running. Returns False when adb is not installed."""
        try:
            self.connect(timeout=1.0).close()
            return True
        except ServerUnavailable:
            pass
        if not self.adb_path:
            return False
        env = dict(os.environ, ANDROID_ADB_SERVER_PORT=str(self.port))
        subprocess.run([self.adb_path, "start-server"], env=env, capture_output=True, timeout=30)
        return True

    @staticmethod
    def send(sock, request):
        data = request.encode() if isinstance(request, str) else request
        sock.sendall(b"%04x" % len(data) + data)

    @staticmethod
    def read_status(sock):
        status = _recv_exact(sock, 4)
        if status == b"OKAY":
            return
        if status == b"FAIL":
            raise AdbError(Adb.read_block(sock).decode(errors="replace"))
        raise AdbError(f"unexpected reply {status!r}")

    @staticmethod
    def read_block(sock):
        n = int(_recv_exact(sock, 4), 16)
        return _recv_exact(sock, n)

    def query(self, request):
        with self.connect() as s:
            self.send(s, request)
            self.read_status(s)
            return self.read_block(s).decode(errors="replace")

    def devices(self):
        return parse_devices(self.query("host:devices-l"))

    def track_devices(self, on_change, should_stop):
        """Blocks, calling on_change(devices) each time the device list changes, until
        should_stop() is true or the server goes away (then raises)."""
        with self.connect(timeout=None) as s:
            s.settimeout(0.5)
            self.send(s, "host:track-devices-l")
            s.settimeout(10)
            self.read_status(s)
            s.settimeout(0.5)
            pending = b""
            while not should_stop():
                try:
                    chunk = s.recv(65536)
                except socket.timeout:
                    continue
                if not chunk:
                    raise ServerUnavailable("adb server closed the device tracker")
                pending += chunk
                while len(pending) >= 4:
                    n = int(pending[:4], 16)
                    if len(pending) < 4 + n:
                        break
                    on_change(parse_devices(pending[4:4 + n].decode(errors="replace")))
                    pending = pending[4 + n:]

    def features(self, serial):
        try:
            return set(self.query(f"host-serial:{serial}:features").split(","))
        except AdbError:
            return set()

    def open_service(self, serial, service, timeout=15.0):
        s = self.connect(timeout=timeout)
        try:
            self.send(s, f"host:transport:{serial}")
            self.read_status(s)
            self.send(s, service)
            self.read_status(s)
        except Exception:
            s.close()
            raise
        return s

    def shell(self, serial, command, timeout=20.0):
        with self.open_service(serial, "shell:" + command, timeout) as s:
            return _recv_all(s).decode(errors="replace").replace("\r\n", "\n")

    def sync(self, serial, features=None):
        return SyncSession(self, serial, features if features is not None else self.features(serial))


class SyncSession:
    """One `sync:` connection. Not thread-safe; open one per worker. A cancelled transfer
    leaves the stream mid-message, so the session is closed then."""

    def __init__(self, adb, serial, features):
        self.v2 = "ls_v2" in features
        self.stat_v2 = "stat_v2" in features
        self.sock = adb.open_service(serial, "sync:")
        self.sock.settimeout(30)

    def close(self):
        if self.sock:
            try:
                self.sock.sendall(HEADER.pack(b"QUIT", 0))
            except OSError:
                pass
            self.sock.close()
            self.sock = None

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def _request(self, cmd, path):
        if isinstance(path, str):
            path = path.encode()
        if len(path) > PATH_MAX:
            raise AdbError("path is longer than adb allows (1024 bytes)")
        self.sock.sendall(HEADER.pack(cmd, len(path)) + path)

    def _reply(self, size, ok):
        """Reads one fixed-size reply whose id is in `ok`. A FAIL reply is shorter than the
        record, so only its 8-byte header is read before deciding."""
        raw = _recv_exact(self.sock, HEADER.size)
        ident, n = HEADER.unpack(raw)
        if ident == b"FAIL":
            raise AdbError(_recv_exact(self.sock, n).decode(errors="replace"))
        if ident not in ok:
            raise AdbError(f"unexpected sync reply {ident!r}")
        return raw + _recv_exact(self.sock, size - HEADER.size)

    def list(self, path):
        """Entries of a directory, without '.' and '..'. Returns (entries, opened): the device
        sends nothing at all when it cannot open the directory, while a readable directory
        always yields '.' and '..', so opened=False means "no permission or not a directory"."""
        entries, opened = [], False
        if self.v2:
            self._request(b"LIS2", path)
            dent = DENT_V2
        else:
            self._request(b"LIST", path)
            dent = DENT_V1
        while True:
            raw = self._reply(dent.size, (b"DENT", b"DNT2", b"DONE"))
            if raw[:4] == b"DONE":
                return entries, opened
            if self.v2:
                _, err, _, _, mode, _, _, _, size, _, mtime, _, namelen = dent.unpack(raw)
            else:
                _, mode, size, mtime, namelen = dent.unpack(raw)
                err = 0
            name = _recv_exact(self.sock, namelen)
            if name in (b".", b".."):
                opened = True
                continue
            entries.append(Entry(name, mode, size, mtime, err))

    def stat(self, path, follow=True):
        """Returns an Entry (name = path) or None when the path does not exist / is unreadable."""
        if self.stat_v2:
            self._request(b"STA2" if follow else b"LST2", path)
            raw = self._reply(STAT_V2.size, (b"STA2", b"LST2"))
            _, err, _, _, mode, _, _, _, size, _, mtime, _ = STAT_V2.unpack(raw)
            return None if err else Entry(path, mode, size, mtime)
        self._request(b"STAT", path)          # v1 is always lstat
        raw = self._reply(STAT_V1.size, (b"STAT",))
        _, mode, size, mtime = STAT_V1.unpack(raw)
        return None if mode == 0 else Entry(path, mode, size, mtime)

    def recv(self, path, write, progress=None, cancelled=None, limit=None):
        """Streams a file to write(bytes). progress(n) gets each chunk's length. With `limit`,
        stops after that many bytes (the session is closed then, as the rest is still coming).
        Raises Cancelled when cancelled() turns true mid-transfer."""
        self._request(b"RECV", path)
        got = 0
        while True:
            raw = _recv_exact(self.sock, HEADER.size)
            ident, n = HEADER.unpack(raw)
            if ident == b"DONE":
                return got
            if ident == b"FAIL":
                raise AdbError(_recv_exact(self.sock, n).decode(errors="replace"))
            if ident != b"DATA" or n > SYNC_DATA_MAX:
                raise AdbError(f"unexpected sync reply {ident!r}")
            data = _recv_exact(self.sock, n)
            if limit is not None and got + n >= limit:
                write(data[: limit - got])
                got = limit
                self.sock.close()
                self.sock = None
                return got
            write(data)
            got += n
            if progress:
                progress(n)
            if cancelled and cancelled():
                self.sock.close()
                self.sock = None
                raise Cancelled()
