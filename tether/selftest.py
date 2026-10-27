"""Scripted walk through the window against tests/fake_adbd.py, one screenshot per step.

Each step is (name, action, ready): the action runs, then the step waits until ready() is true
(or 15 s pass, which fails the run), lets the window settle, and saves DIR/NN-name.png.
TETHER_STATE_FILE points at the fake server's state file for the connect/disconnect steps.
Prints "selftest: ok" or "selftest: FAIL …" and quits.
"""

import os
import time

from PySide6.QtCore import Q_ARG, QMetaObject, QPoint, Qt, QTimer
from PySide6.QtTest import QTest


class SelfTest:
    def __init__(self, app, window, backend, outdir):
        self.app, self.win, self.b, self.out = app, window, backend, outdir
        os.makedirs(outdir, exist_ok=True)
        self.dest = os.path.join(outdir, "fetched")
        self.state_file = os.environ.get("TETHER_STATE_FILE", "")
        self.failures = []
        self.steps = list(self.script())
        self.i = 0
        self.t0 = 0
        self.timer = QTimer(interval=100, timeout=self.tick)
        QTimer.singleShot(300, self.start)

    # --- helpers

    def p(self):
        return self.b.preview._d

    def rows(self):
        return [r.name for r in self.b.folder.rows]

    def select_name(self, name, ctrl=False):
        names = self.rows()
        if name not in names:
            self.failures.append(f"{name!r} not in {names[:12]}")
            return
        self.b.select(names.index(name), ctrl, False)

    def set_state(self, s):
        if self.state_file:
            with open(self.state_file, "w") as f:
                f.write(s)

    def idle(self):
        return not self.b.loading

    def check(self, cond, msg):
        if not cond:
            self.failures.append(msg)

    def click(self, x, y, button=Qt.LeftButton):
        QTest.mouseClick(self.win, button, Qt.NoModifier, QPoint(int(x), int(y)))

    def focus_search(self, text):
        QTest.keyClick(self.win, Qt.Key_F, Qt.ControlModifier)
        for ch in text:
            QTest.keyClick(self.win, ch)

    def hover(self, x, y):
        from PySide6.QtCore import QCoreApplication, QEvent, QPointF
        from PySide6.QtGui import QMouseEvent
        for dx in (8, 4, 0):
            p = QPointF(x + dx, y)
            QCoreApplication.sendEvent(self.win, QMouseEvent(QEvent.MouseMove, p, p, Qt.NoButton, Qt.NoButton, Qt.NoModifier))

    # --- the walk

    def script(self):
        b = self
        st = "/storage/emulated/0"
        yield ("storage", lambda: b.b.setDestination(b.dest),
               lambda: b.b.deviceState == "device" and b.idle() and "DCIM" in b.rows())
        yield ("photo", lambda: (b.b.openPath(st + "/DCIM/Camera")),
               lambda: b.idle() and len(b.rows()) > 5)
        yield ("photo-preview", lambda: b.b.select(len(b.rows()) - 1, False, False),
               lambda: b.p().get("content") == "image")
        yield ("heic-preview", lambda: b.select_name("20260930_181502.heic"),
               lambda: b.p().get("content") == "image")
        yield ("text", lambda: b.b.openPath(st + "/Documents/Uni"), lambda: b.idle() and b.rows())
        yield ("text-preview", lambda: b.select_name("2WBB0 notes.md"),
               lambda: b.p().get("content") == "text")
        yield ("download", lambda: b.b.openPath(st + "/Download"), lambda: b.idle() and b.rows())
        yield ("hex-preview", lambda: b.select_name("firmware.bin"), lambda: b.p().get("content") == "hex")
        yield ("log-preview", lambda: b.select_name("big.log"), lambda: b.p().get("content") == "text")
        yield ("filter", lambda: b.b.setFilter("csv"), lambda: b.rows() == ["report.csv"])
        yield ("multi", lambda: (b.b.setFilter(""), b.b.selectAll()), lambda: b.p().get("mode") == "multi")
        yield ("search", lambda: (b.b.openPath(st), ), lambda: b.idle() and "DCIM" in b.rows())
        yield ("search-results", lambda: b.b.search("*.jpg"), lambda: not b.b.searching and len(b.rows()) >= 18)
        yield ("search-menu", lambda: b.click(b.win.width() * 0.4, 190, Qt.RightButton), lambda: True)
        yield ("reveal", lambda: (b.click(5, 5), b.b.reveal(0)), lambda: b.idle() and not b.b.inSearch and b.b.selectedCount == 1)
        yield ("movies", lambda: b.b.openPath(st + "/Movies"), lambda: b.idle() and "clip.mp4" in b.rows())
        yield ("sizes", lambda: b.select_name("Holiday 4K.mp4"), lambda: "5.2 GB" in str(b.p().get("rows")))
        yield ("fetch-running", lambda: (b.select_name("clip.mp4"), b.b.fetchSelected(), b.win.setProperty("rightTab", "transfers")),
               lambda: any(j.state == "running" and j.done > 0 for j in b.b.transfers.jobs))
        yield ("fetch-folder", lambda: (b.b.openPath(st + "/Music"), ), lambda: b.idle() and b.rows())
        yield ("fetch-folder-done", lambda: (b.b.select(0, False, False), b.b.fetchSelected()),
               lambda: b.b.activeTransfers == 0)
        yield ("refetch-skips", lambda: (b.b.openPath(st + "/Movies"), ), lambda: b.idle() and "clip.mp4" in b.rows())
        yield ("refetch-skips-done", lambda: (b.select_name("clip.mp4"), b.b.fetchSelected()),
               lambda: b.b.activeTransfers == 0 and b.b.transfers.jobs[0].skipped == 1)
        yield ("empty-folder", lambda: b.b.openPath(st + "/Alarms"),
               lambda: b.idle() and b.b.rawPath.endswith("Alarms") and not b.b.folderUnreadable and not b.rows())
        yield ("private", lambda: (b.win.setProperty("rightTab", "details"), b.b.openPath(st + "/Android/data")),
               lambda: b.idle() and b.b.folderUnreadable)
        yield ("whole-device", lambda: b.b.openPath("/"), lambda: b.idle() and "sdcard" in b.rows())
        yield ("tooltip", lambda: (b.b.openPath(st + "/Movies"), b.focus_search("cli")), lambda: b.idle() and b.rows() == ["clip.mp4"], 300)
        yield ("tooltip-shown", lambda: QMetaObject.invokeMethod(b.win, "demoTip"), lambda: True)
        yield ("unauthorized", lambda: b.set_state("unauthorized"), lambda: b.b.deviceState == "unauthorized")
        yield ("unplugged", lambda: b.set_state("none"), lambda: b.b.deviceState == "none")
        yield ("replugged", lambda: b.set_state("device"), lambda: b.b.deviceState == "device" and b.idle() and b.rows())

    def verify(self):
        clip = os.path.join(self.dest, "clip.mp4")
        self.check(os.path.exists(clip) and os.path.getsize(clip) == 120_000_000, "clip.mp4 not fetched whole")
        music = os.path.join(self.dest, "Ludovico Einaudi")
        got = sorted(os.listdir(music)) if os.path.isdir(music) else []
        self.check(len(got) == 3 and all(n.endswith(".flac") for n in got), f"music folder fetched as {got}")
        self.check(not os.path.exists(os.path.join(self.dest, "clip (1).mp4")), "re-fetch made a duplicate")
        self.check(not any(n.endswith(".tether-part") for _, _, fs in os.walk(self.dest) for n in fs), "part files left")

    # --- runner

    def start(self):
        self.win.setProperty("width", 1320)
        self.win.setProperty("height", 820)
        self.begin()
        self.timer.start()

    def begin(self):
        step = self.steps[self.i]
        self.t0 = time.monotonic()
        self.settle = None
        try:
            step[1]()
        except Exception as e:
            self.failures.append(f"{step[0]}: {e!r}")

    def tick(self):
        try:
            self._tick()
        except Exception as e:
            import traceback
            traceback.print_exc()
            self.timer.stop()
            print(f"selftest: FAIL crashed in step {self.i + 1}: {e!r}", flush=True)
            self.app.exit(2)

    def _tick(self):
        step = self.steps[self.i]
        name, ready = step[0], step[2]
        wait = step[3] if len(step) > 3 else 450
        if self.settle is None:
            try:
                ok = ready()
            except Exception as e:
                self.failures.append(f"{name}: {e!r}")
                ok = True
            if ok:
                self.settle = time.monotonic()
            elif time.monotonic() - self.t0 > 15:
                self.failures.append(f"{name}: timed out")
                self.settle = time.monotonic()
            return
        if (time.monotonic() - self.settle) * 1000 < wait:
            return
        path = os.path.join(self.out, f"{self.i + 1:02d}-{name}.png")
        if getattr(self, "shooting", None) != path:
            self.shooting = path
            QMetaObject.invokeMethod(self.win, "shot", Q_ARG("QVariant", path))
            return
        if not os.path.exists(path):
            return
        self.shooting = None
        self.i += 1
        if self.i == len(self.steps):
            self.timer.stop()
            self.verify()
            print("selftest: ok" if not self.failures else "selftest: FAIL\n  " + "\n  ".join(self.failures), flush=True)
            self.app.exit(0 if not self.failures else 1)
            return
        self.begin()
