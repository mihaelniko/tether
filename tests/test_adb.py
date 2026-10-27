"""Protocol tests against tests/fake_adbd.py.   python3 -m unittest discover tests"""

import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from tether.adb import Adb, AdbError, Cancelled, parse_devices  # noqa: E402


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class FakeServerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="tether-test-")
        cls.root = os.path.join(cls.tmp, "phone")
        os.makedirs(cls.root)
        s = os.path.join(cls.root, "storage/emulated/0")
        os.makedirs(os.path.join(s, "DCIM/Camera"))
        os.makedirs(os.path.join(s, "locked"))
        cls.blob = os.urandom(300_000)
        with open(os.path.join(s, "DCIM/Camera/a.jpg"), "wb") as f:
            f.write(cls.blob)
        with open(os.path.join(s, "naïve – name.txt"), "w") as f:
            f.write("hello")
        with open(os.path.join(s, "huge.bin"), "wb") as f:
            f.truncate(6_000_000_000)
        os.symlink("storage/emulated/0", os.path.join(cls.root, "sdcard"))
        os.chmod(os.path.join(s, "locked"), 0)
        cls.state = os.path.join(cls.tmp, "state")
        with open(cls.state, "w") as f:
            f.write("device")
        cls.port = free_port()
        cls.proc = subprocess.Popen([sys.executable, os.path.join(HERE, "fake_adbd.py"), cls.root, str(cls.port),
                                     "--state-file", cls.state], stdout=subprocess.PIPE)
        cls.proc.stdout.readline()
        cls.adb = Adb(port=cls.port, adb_path="/nonexistent")
        cls.serial = cls.adb.devices()[0]["serial"]

    @classmethod
    def tearDownClass(cls):
        cls.proc.kill()
        os.chmod(os.path.join(cls.root, "storage/emulated/0/locked"), 0o755)
        shutil.rmtree(cls.tmp)

    def test_devices(self):
        d = self.adb.devices()[0]
        self.assertEqual(d["state"], "device")
        self.assertEqual(d["model"], "SM S908B")
        self.assertEqual(d["usb"], "3-2")

    def test_list_v2_and_v1(self):
        for feats in ({"ls_v2", "stat_v2"}, set()):
            with self.adb.sync(self.serial, feats) as ss:
                entries, opened = ss.list("/storage/emulated/0")
                self.assertTrue(opened)
                names = {e.name.decode(): e for e in entries}
                self.assertIn("DCIM", names)
                self.assertTrue(names["DCIM"].is_dir)
                self.assertEqual(names["naïve – name.txt"].size, 5)
                if feats:
                    self.assertEqual(names["huge.bin"].size, 6_000_000_000)
                else:
                    self.assertEqual(names["huge.bin"].size, 6_000_000_000 & 0xFFFFFFFF)

    def test_unreadable_dir(self):
        with self.adb.sync(self.serial, {"ls_v2"}) as ss:
            entries, opened = ss.list("/storage/emulated/0/locked")
            self.assertEqual(entries, [])
            self.assertFalse(opened)
            # the session stays usable afterwards
            self.assertTrue(ss.list("/storage/emulated/0")[1])

    def test_stat_follows_links(self):
        with self.adb.sync(self.serial, {"ls_v2", "stat_v2"}) as ss:
            self.assertTrue(ss.stat("/sdcard").is_dir)
            self.assertTrue(ss.stat("/sdcard", follow=False).is_link)
            self.assertIsNone(ss.stat("/nope"))

    def test_recv(self):
        with self.adb.sync(self.serial, {"ls_v2"}) as ss:
            buf, seen = bytearray(), []
            n = ss.recv("/storage/emulated/0/DCIM/Camera/a.jpg", buf.extend, seen.append)
            self.assertEqual(n, len(self.blob))
            self.assertEqual(bytes(buf), self.blob)
            self.assertEqual(sum(seen), len(self.blob))
            # a missing file is a FAIL that leaves the session in step
            with self.assertRaises(AdbError):
                ss.recv("/storage/emulated/0/missing", buf.extend)
            self.assertTrue(ss.list("/storage/emulated/0")[1])

    def test_recv_limit_and_cancel(self):
        with self.adb.sync(self.serial, {"ls_v2"}) as ss:
            buf = bytearray()
            ss.recv("/storage/emulated/0/DCIM/Camera/a.jpg", buf.extend, limit=1000)
            self.assertEqual(bytes(buf), self.blob[:1000])
        with self.adb.sync(self.serial, {"ls_v2"}) as ss:
            with self.assertRaises(Cancelled):
                ss.recv("/storage/emulated/0/DCIM/Camera/a.jpg", lambda b: None, cancelled=lambda: True)

    def test_shell(self):
        out = self.adb.shell(self.serial, "getprop ro.product.model")
        self.assertIn("SM-S908B", out)

    def test_track_and_unauthorized(self):
        seen, stop = [], threading.Event()
        t = threading.Thread(target=self.adb.track_devices, args=(seen.append, stop.is_set), daemon=True)
        t.start()
        try:
            time.sleep(0.5)
            with open(self.state, "w") as f:
                f.write("unauthorized")
            time.sleep(0.9)
            with self.assertRaises(AdbError):
                self.adb.sync(self.serial, set())
            with open(self.state, "w") as f:
                f.write("none")
            time.sleep(0.9)
        finally:
            with open(self.state, "w") as f:
                f.write("device")
            time.sleep(0.6)
            stop.set()
            t.join(2)
        states = [d[0]["state"] if d else "none" for d in seen]
        self.assertEqual(states[:3], ["device", "unauthorized", "none"])
        self.assertEqual(states[-1], "device")


class ParseTest(unittest.TestCase):
    def test_parse(self):
        txt = ("R5CT20ABC              device usb:3-2 product:dm3qxeea model:SM_S908B device:dm3q transport_id:4\n"
               "192.168.1.20:37099     unauthorized transport_id:7\n"
               "R5CT20XYZ              no permissions (missing udev rules? user is in the plugdev group); "
               "see [http://developer.android.com/tools/device.html] usb:1-1 transport_id:9\n")
        d = parse_devices(txt)
        self.assertEqual([x["state"] for x in d][:2], ["device", "unauthorized"])
        self.assertTrue(d[2]["state"].startswith("no permissions"))
        self.assertEqual(d[2]["usb"], "1-1")
        self.assertEqual(d[0]["model"], "SM S908B")


if __name__ == "__main__":
    unittest.main()
