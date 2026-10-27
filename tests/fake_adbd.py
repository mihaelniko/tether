"""A stand-in adb server for tests: serves a local folder as the internal storage of one phone.

    python3 tests/fake_adbd.py ROOT PORT [--state-file F] [--rate BYTES_PER_S]

ROOT is the phone's "/" (put files under ROOT/storage/emulated/0). The state file, if given,
is read every 0.3 s: "device", "unauthorized", "no permissions" or "none" (unplugged); the
device tracker reports changes as a real server does. Replies follow AOSP
daemon/file_sync_service.cpp (v2 listings end with a full-size DONE; unreadable directories
send only DONE).
"""

import argparse
import os
import shlex
import socket
import struct
import threading
import time

SERIAL = "R5CT20FAKE1"
DENT_V2 = struct.Struct("<4sIQQIIIIQqqqI")
DENT_V1 = struct.Struct("<4sIIII")
STAT_V2 = struct.Struct("<4sIQQIIIIQqqq")
STAT_V1 = struct.Struct("<4sIII")
HEADER = struct.Struct("<4sI")

INFO = {
    "ro.product.manufacturer": "samsung",
    "ro.product.model": "SM-S908B",
    "ro.product.marketname": "Galaxy S22 Ultra",
    "ro.build.version.release": "16",
}


class Fake:
    def __init__(self, root, state_file, rate, no_dots=False):
        self.root, self.state_file, self.rate = os.path.realpath(root), state_file, rate
        self.no_dots = no_dots

    def state(self):
        if not self.state_file:
            return "device"
        try:
            return open(self.state_file).read().strip() or "device"
        except OSError:
            return "device"

    def devices_text(self):
        st = self.state()
        if st == "none":
            return ""
        return f"{SERIAL:<22} {st} usb:3-2 product:dm3qxeea model:SM_S908B device:dm3q transport_id:4\n"

    def local(self, path):
        p = path.decode(errors="surrogateescape")
        return os.path.join(self.root, p.lstrip("/"))


def recv_exact(s, n):
    b = b""
    while len(b) < n:
        c = s.recv(n - len(b))
        if not c:
            raise EOFError
        b += c
    return b


def block(text):
    d = text.encode()
    return b"%04x" % len(d) + d


def fail(s, msg):
    s.sendall(b"FAIL" + block(msg))


def handle(conn, fake):
    try:
        while True:
            n = int(recv_exact(conn, 4), 16)
            req = recv_exact(conn, n).decode()
            if req == "host:version":
                conn.sendall(b"OKAY" + block("0029"))
                return
            if req in ("host:devices-l", "host:devices"):
                conn.sendall(b"OKAY" + block(fake.devices_text()))
                return
            if req == "host:track-devices-l":
                conn.sendall(b"OKAY")
                last = None
                while True:
                    t = fake.devices_text()
                    if t != last:
                        conn.sendall(block(t))
                        last = t
                    time.sleep(0.3)
            if req.startswith("host:tport:"):
                if fake.state() != "device":
                    fail(conn, "no devices/emulators found")
                    return
                conn.sendall(b"OKAY" + struct.pack("<Q", 4))
                continue
            if req == "host:features" or (req.startswith("host-serial:") and req.endswith(":features")):
                conn.sendall(b"OKAY" + block("shell_v2,cmd,stat_v2,ls_v2,fixed_push_mkdir,apex,abb"))
                return
            if req.startswith("host:transport:"):
                if fake.state() != "device" or req.split(":", 2)[2] != SERIAL:
                    fail(conn, f"device '{req.split(':', 2)[2]}' not found" if fake.state() == "none"
                         else "device unauthorized.\nThis adb server's $ADB_VENDOR_KEYS is not set")
                    return
                conn.sendall(b"OKAY")
                continue
            if req == "sync:":
                conn.sendall(b"OKAY")
                sync(conn, fake)
                return
            if req.startswith("shell:"):
                conn.sendall(b"OKAY")
                conn.sendall(shell(req[6:], fake).encode())
                return
            fail(conn, f"unknown host service '{req}'")
            return
    except (EOFError, OSError):
        pass
    finally:
        conn.close()


def shell(cmd, fake):
    out = []
    if cmd.startswith("ls -a "):
        path = shlex.split(cmd[6:].split(">", 1)[0])[0]
        try:
            os.listdir(fake.local(path.encode()))
            return "READABLE\n"
        except OSError:
            return ""
    for key, val in INFO.items():
        if key in cmd:
            out.append(f"{key}={val}")
    if "df" in cmd:
        st = os.statvfs(fake.root)
        total = st.f_blocks * st.f_frsize // 1024
        free = st.f_bavail * st.f_frsize // 1024
        out.append("Filesystem 1K-blocks Used Available Use% Mounted on")
        out.append(f"/dev/fuse {total} {total - free} {free} {100 * (total - free) // max(total, 1)}% /storage/emulated")
    if "battery" in cmd:
        out.append("  level: 81")
    return "\n".join(out) + "\n"


def sync(conn, fake):
    while True:
        ident, n = HEADER.unpack(recv_exact(conn, 8))
        if ident == b"QUIT":
            return
        path = recv_exact(conn, n)
        local = fake.local(path)
        if ident in (b"LIS2", b"LIST"):
            v2 = ident == b"LIS2"
            try:
                names = ([] if fake.no_dots else [".", ".."]) + os.listdir(local)
            except OSError:
                names = None
            for name in names or []:
                try:
                    st = os.lstat(os.path.join(local, name))
                    err = 0
                except OSError as e:
                    if not v2:
                        continue
                    st, err = None, e.errno
                nb = name.encode(errors="surrogateescape")
                if v2:
                    vals = (st.st_mode, st.st_size, int(st.st_mtime)) if st else (0, 0, 0)
                    conn.sendall(DENT_V2.pack(b"DNT2", err, 0, 0, vals[0], 1, 0, 0, vals[1], 0, vals[2], 0, len(nb)) + nb)
                else:
                    conn.sendall(DENT_V1.pack(b"DENT", st.st_mode, st.st_size & 0xFFFFFFFF, int(st.st_mtime), len(nb)) + nb)
            if v2:
                conn.sendall(DENT_V2.pack(b"DONE", 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0))
            else:
                conn.sendall(DENT_V1.pack(b"DONE", 0, 0, 0, 0))
        elif ident in (b"STA2", b"LST2"):
            try:
                st = os.stat(local) if ident == b"STA2" else os.lstat(local)
                conn.sendall(STAT_V2.pack(ident, 0, 0, 0, st.st_mode, 1, 0, 0, st.st_size, 0, int(st.st_mtime), 0))
            except OSError as e:
                conn.sendall(STAT_V2.pack(ident, e.errno, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0))
        elif ident == b"STAT":
            try:
                st = os.lstat(local)
                conn.sendall(STAT_V1.pack(b"STAT", st.st_mode, st.st_size & 0xFFFFFFFF, int(st.st_mtime)))
            except OSError:
                conn.sendall(STAT_V1.pack(b"STAT", 0, 0, 0))
        elif ident == b"RECV":
            try:
                f = open(local, "rb")
            except OSError as e:
                msg = f"open failed: {e.strerror}".encode()
                conn.sendall(HEADER.pack(b"FAIL", len(msg)) + msg)
                continue
            with f:
                t0, sent = time.monotonic(), 0
                while True:
                    data = f.read(65536)
                    if not data:
                        break
                    conn.sendall(HEADER.pack(b"DATA", len(data)) + data)
                    sent += len(data)
                    if fake.rate:
                        ahead = sent / fake.rate - (time.monotonic() - t0)
                        if ahead > 0:
                            time.sleep(ahead)
            conn.sendall(HEADER.pack(b"DONE", 0))
        else:
            msg = b"unknown command"
            conn.sendall(HEADER.pack(b"FAIL", len(msg)) + msg)
            return


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("root")
    ap.add_argument("port", type=int)
    ap.add_argument("--state-file")
    ap.add_argument("--rate", type=float, default=0)
    ap.add_argument("--no-dots", action="store_true", help="list folders without . and .., as FUSE may")
    a = ap.parse_args()
    fake = Fake(a.root, a.state_file, a.rate, a.no_dots)
    srv = socket.socket()
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("127.0.0.1", a.port))
    srv.listen(16)
    print(f"fake adb server on {a.port}, root {fake.root}", flush=True)
    while True:
        conn, _ = srv.accept()
        threading.Thread(target=handle, args=(conn, fake), daemon=True).start()


if __name__ == "__main__":
    main()
