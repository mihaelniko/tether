"""Everything the window binds to: the device tracker, the folder model, previews, search and
the transfer queue. Device work runs on worker threads; results come back to the GUI thread
through queued signals, and running transfers are polled by a timer for progress."""

import fnmatch
import hashlib
import itertools
import os
import posixpath
import queue
import shutil
import socket
import stat
import threading
import time
from datetime import datetime

from PySide6.QtCore import (QAbstractListModel, QModelIndex, QObject, QSettings, QStandardPaths,
                            Qt, QTimer, QUrl, Property, Signal, Slot)
from PySide6.QtGui import QDesktopServices

from .adb import Adb, AdbError, Cancelled, ServerUnavailable

STORAGE = b"/storage/emulated/0"
PREVIEW_IMAGE_MAX = 80 * 1000 * 1000
PREVIEW_TEXT_MAX = 256 * 1024
PREVIEW_HEX_BYTES = 4096
SEARCH_LIMIT = 5000

INFO_CMD = ("for p in ro.product.manufacturer ro.product.model ro.product.marketname "
            "ro.build.version.release; do echo $p=$(getprop $p); done; "
            "df -k /storage/emulated 2>/dev/null; dumpsys battery 2>/dev/null | grep -m1 level")

# sidebar places, shown when they exist on the phone
PLACES = [
    ("Internal storage", "device-mobile", STORAGE, "Everything you can see in the phone's My Files app."),
    ("Camera", "camera", STORAGE + b"/DCIM/Camera", "Photos and videos taken with the camera."),
    ("Screenshots", "selection-all", STORAGE + b"/DCIM/Screenshots", "Screenshots and screen recordings."),
    ("Pictures", "image", STORAGE + b"/Pictures", "Pictures saved by apps."),
    ("Downloads", "download-simple", STORAGE + b"/Download", "Files downloaded on the phone."),
    ("Documents", "file-text", STORAGE + b"/Documents", "Documents folder."),
    ("Music", "music-notes", STORAGE + b"/Music", "Music folder."),
    ("Movies", "film-strip", STORAGE + b"/Movies", "Movies folder."),
    ("Recordings", "microphone", STORAGE + b"/Recordings", "Voice Recorder and call recordings."),
    ("WhatsApp", "whatsapp-logo", STORAGE + b"/Android/media/com.whatsapp/WhatsApp/Media",
     "Photos, videos, voice notes and documents sent and received in WhatsApp."),
    ("Whole device", "tree-structure", b"/",
     "The phone's whole file system. Without root, many system folders cannot be opened."),
]

KINDS = {
    "image": ("jpg jpeg png gif webp bmp heic heif avif dng tif tiff jxl svg ico raw", "file-image"),
    "video": ("mp4 mkv webm mov 3gp avi m4v ts", "file-video"),
    "audio": ("mp3 m4a aac flac ogg opus wav amr wma mid midi", "file-audio"),
    "text": ("txt md log csv json xml html htm ini cfg conf yaml yml srt vtt nomedia properties "
             "sh py js kt java c cpp h rs go lua toml vcf ics gpx kml", "file-text"),
    "pdf": ("pdf", "file-pdf"),
    "archive": ("zip rar 7z tar gz tgz bz2 xz zst", "file-zip"),
    "apk": ("apk apks xapk aab obb", "android-logo"),
    "document": ("doc docx odt rtf xls xlsx ods ppt pptx odp epub", "file-doc"),
}
EXT_KIND = {ext: kind for kind, (exts, _) in KINDS.items() for ext in exts.split()}
KIND_ICON = {kind: icon for kind, (_, icon) in KINDS.items()}
KIND_LABEL = {"image": "Image", "video": "Video", "audio": "Audio", "text": "Text", "pdf": "PDF",
              "archive": "Archive", "apk": "Android package", "document": "Document",
              "file": "File", "folder": "Folder", "link": "Link", "special": "Special file"}


def kind_of(name, mode):
    if stat.S_ISDIR(mode):
        return "folder"
    if stat.S_ISLNK(mode):
        return "link"
    if mode and not stat.S_ISREG(mode):
        return "special"
    ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
    return EXT_KIND.get(ext, "file")


def fmt_size(n):
    if n < 1000:
        return f"{n} B"
    for unit in ("KB", "MB", "GB", "TB"):
        n /= 1000
        if n < 1000 or unit == "TB":
            return f"{n:.0f} {unit}" if n >= 100 else f"{n:.1f} {unit}"
    return ""


def fmt_date(ts):
    if not ts:
        return ""
    d = datetime.fromtimestamp(ts)
    now = datetime.now()
    if d.date() == now.date():
        return f"Today, {d:%H:%M}"
    if (now.date() - d.date()).days == 1:
        return f"Yesterday, {d:%H:%M}"
    if d.year == now.year:
        return f"{d.day} {d:%b}, {d:%H:%M}"
    return f"{d.day} {d:%b %Y}"


def fmt_duration(s):
    if s is None or s != s or s < 0:
        return ""
    if s < 1:
        return "under a second"
    s = int(s)
    if s < 60:
        return f"{s} s"
    if s < 3600:
        return f"{s // 60} min {s % 60:02d} s"
    return f"{s // 3600} h {s % 3600 // 60:02d} min"


def display(raw):
    return raw.decode("utf-8", errors="replace")


def join(parent, name):
    return parent.rstrip(b"/") + b"/" + name if parent != b"/" else b"/" + name


def pretty_path(raw):
    """Paths as the phone's own file manager names them."""
    if raw == STORAGE or raw.startswith(STORAGE + b"/"):
        return "Internal storage" + display(raw[len(STORAGE):])
    return display(raw)


def shell_quote(raw):
    return "'" + display(raw).replace("'", "'\\''") + "'"


def readable(adb, serial, raw):
    """Asks the phone's shell whether a directory can be listed. Needed only when a listing
    came back with nothing at all: a normal filesystem then means "no permission", but a FUSE
    filesystem may also list an empty folder without '.' and '..'."""
    try:
        return "READABLE" in adb.shell(serial, f"ls -a {shell_quote(raw)} >/dev/null 2>&1 && echo READABLE")
    except (AdbError, OSError):
        return False


def unique_path(path):
    if not os.path.exists(path):
        return path
    base, ext = os.path.splitext(path)
    for i in itertools.count(1):
        cand = f"{base} ({i}){ext}"
        if not os.path.exists(cand):
            return cand


class Item:
    __slots__ = ("raw", "name", "mode", "size", "mtime", "kind", "is_dir", "error", "target_mode")

    def __init__(self, raw, entry, target_mode=None):
        self.raw = raw
        self.name = display(entry.name.rsplit(b"/", 1)[-1])
        self.mode = entry.mode
        self.size = entry.size
        self.mtime = entry.mtime
        self.error = entry.error
        self.target_mode = target_mode
        eff = target_mode if target_mode is not None else entry.mode
        self.is_dir = stat.S_ISDIR(eff)
        self.kind = "folder" if self.is_dir else kind_of(self.name, eff)


class FileModel(QAbstractListModel):
    ROLES = ["name", "kind", "icon", "sizeText", "dateText", "isDir", "isLink", "selected",
             "location", "unreadable", "hidden"]

    def __init__(self, parent=None):
        super().__init__(parent)
        self.rows = []
        self.selected = set()
        self.anchor = None
        self.search_mode = False
        self._roles = {Qt.UserRole + i: r.encode() for i, r in enumerate(self.ROLES)}

    def roleNames(self):
        return self._roles

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.rows)

    def data(self, index, role):
        if not index.isValid() or index.row() >= len(self.rows):
            return None
        it = self.rows[index.row()]
        r = self.ROLES[role - Qt.UserRole] if role >= Qt.UserRole else None
        if r == "name":
            return it.name
        if r == "kind":
            return it.kind
        if r == "icon":
            if it.is_dir:
                return "folder"
            return KIND_ICON.get(it.kind, "link" if it.kind == "link" else "file")
        if r == "sizeText":
            return "" if it.is_dir or it.error else fmt_size(it.size)
        if r == "dateText":
            return fmt_date(it.mtime)
        if r == "isDir":
            return it.is_dir
        if r == "isLink":
            return stat.S_ISLNK(it.mode)
        if r == "selected":
            return it.raw in self.selected
        if r == "location":
            return pretty_path(posixpath.dirname(it.raw)) if self.search_mode else ""
        if r == "unreadable":
            return bool(it.error)
        if r == "hidden":
            return it.name.startswith(".")
        return None

    def set_rows(self, rows, keep_selection=True):
        self.beginResetModel()
        self.rows = rows
        paths = {it.raw for it in rows}
        self.selected = self.selected & paths if keep_selection else set()
        if self.anchor not in paths:
            self.anchor = None
        self.endResetModel()

    def append_rows(self, rows):
        if not rows:
            return
        self.beginInsertRows(QModelIndex(), len(self.rows), len(self.rows) + len(rows) - 1)
        self.rows.extend(rows)
        self.endInsertRows()

    def refresh_selection(self):
        if self.rows:
            role = Qt.UserRole + self.ROLES.index("selected")
            self.dataChanged.emit(self.index(0), self.index(len(self.rows) - 1), [role])

    def selected_items(self):
        return [it for it in self.rows if it.raw in self.selected]


class TransferModel(QAbstractListModel):
    ROLES = ["jobId", "title", "icon", "state", "progress", "detail", "dest", "kind"]

    def __init__(self, parent=None):
        super().__init__(parent)
        self.jobs = []
        self._roles = {Qt.UserRole + i: r.encode() for i, r in enumerate(self.ROLES)}

    def roleNames(self):
        return self._roles

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.jobs)

    def data(self, index, role):
        if not index.isValid() or index.row() >= len(self.jobs):
            return None
        j = self.jobs[index.row()]
        r = self.ROLES[role - Qt.UserRole]
        if r == "jobId":
            return j.id
        if r == "title":
            return j.title
        if r == "icon":
            return j.icon
        if r == "state":
            return j.state
        if r == "progress":
            return j.done / j.total if j.total else (1.0 if j.state == "done" else 0.0)
        if r == "detail":
            return j.detail()
        if r == "dest":
            return j.dest_display
        if r == "kind":
            return j.kind
        return None

    def add(self, job):
        self.beginInsertRows(QModelIndex(), 0, 0)
        self.jobs.insert(0, job)
        self.endInsertRows()

    def changed(self, job):
        if job in self.jobs:
            i = self.jobs.index(job)
            self.dataChanged.emit(self.index(i), self.index(i))

    def remove_finished(self):
        keep = [j for j in self.jobs if j.state in ("queued", "scanning", "running")]
        if len(keep) != len(self.jobs):
            self.beginResetModel()
            self.jobs = keep
            self.endResetModel()


class Job:
    ids = itertools.count(1)

    def __init__(self, serial, items, dest, kind="fetch", title=None):
        self.id = next(Job.ids)
        self.serial = serial
        self.items = items                     # [(raw, is_dir, name)]
        self.dest = dest
        self.kind = kind                       # "fetch" | "open"
        self.state = "queued"
        self.total = 0
        self.done = 0
        self.files_total = 0
        self.files_done = 0
        self.skipped = 0
        self.errors = []
        self.current = ""
        self.cancel = False
        self.started = None
        self.rate = 0.0
        self._last = (time.monotonic(), 0)
        self.result_path = None
        if title:
            self.title = title
        elif len(items) == 1:
            self.title = items[0][2]
        else:
            self.title = f"{len(items)} items"
        self.icon = "arrow-square-out" if kind == "open" else ("folder" if len(items) == 1 and items[0][1] else
                                                               "file" if len(items) == 1 else "stack")
        self.dest_display = dest.replace(os.path.expanduser("~"), "~", 1)

    def tick(self):
        now = time.monotonic()
        t, d = self._last
        if now - t >= 0.5:
            inst = (self.done - d) / (now - t)
            self.rate = inst if self.rate == 0 else self.rate * 0.6 + inst * 0.4
            self._last = (now, self.done)

    def detail(self):
        if self.state == "queued":
            return "Waiting"
        if self.state == "scanning":
            return f"Counting files… {self.files_total} found"
        if self.state == "running":
            parts = [f"{fmt_size(self.done)} of {fmt_size(self.total)}"]
            if self.files_total > 1:
                parts.append(f"file {min(self.files_done + 1, self.files_total)} of {self.files_total}")
            if self.rate > 0:
                parts.append(f"{fmt_size(self.rate)}/s")
                left = (self.total - self.done) / self.rate
                if left > 1:
                    parts.append(f"{fmt_duration(left)} left")
            return " · ".join(parts)
        if self.state == "cancelled":
            return f"Stopped after {self.files_done} of {self.files_total} files"
        took = fmt_duration(time.monotonic() - self.started) if self.started else ""
        msg = f"{self.files_done} file{'s' if self.files_done != 1 else ''}, {fmt_size(self.done)}"
        if self.skipped:
            msg += f" ({self.skipped} already there)"
        if took and self.kind == "fetch":
            msg += f" in {took}"
        if self.errors:
            msg += f" · {len(self.errors)} could not be read: {self.errors[0]}"
        return msg


class Preview(QObject):
    changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._d = {}

    def set(self, **d):
        self._d = d
        self.changed.emit()

    def _get(key, default=""):
        return lambda self: self._d.get(key, default)

    mode = Property(str, _get("mode", "none"), notify=changed)     # none folder file multi
    content = Property(str, _get("content", "none"), notify=changed)  # none loading image text hex media error
    title = Property(str, _get("title"), notify=changed)
    icon = Property(str, _get("icon", "file"), notify=changed)
    kindLabel = Property(str, _get("kindLabel"), notify=changed)
    rows = Property("QVariantList", _get("rows", []), notify=changed)
    imageUrl = Property(str, _get("imageUrl"), notify=changed)
    text = Property(str, _get("text"), notify=changed)
    note = Property(str, _get("note"), notify=changed)
    count = Property(int, _get("count", 0), notify=changed)


class App(QObject):
    changed = Signal()
    navChanged = Signal()
    devicesChanged = Signal()
    deviceChanged = Signal()
    searchChanged = Signal()
    transfersChanged = Signal()
    toast = Signal(str, str)                   # message, icon

    _devicesIn = Signal(object)
    _adbStatusIn = Signal(str, str)
    _infoIn = Signal(str, object)
    _folderIn = Signal(int, object, object, bool, str)
    _previewIn = Signal(int, object)
    _searchIn = Signal(int, object, bool)
    _jobDone = Signal(object)

    def __init__(self, adb=None, cache_dir=None, parent=None):
        super().__init__(parent)
        self.adb = adb or Adb()
        self.settings = QSettings("tether", "tether")
        self.cache_dir = cache_dir or os.path.join(
            QStandardPaths.writableLocation(QStandardPaths.CacheLocation) or os.path.expanduser("~/.cache/tether"),
            "files")
        self._folder = FileModel(self)
        self._transfers = TransferModel(self)
        self._preview = Preview(self)

        self._adb_status = "starting"          # starting ready missing error
        self._adb_error = ""
        self._devices = []
        self._serial = ""
        self._features = set()
        self._info = {}
        self._places = []
        self._path = b""
        self._back, self._fwd = [], []
        self._loading = False
        self._folder_error = ""
        self._folder_opened = True
        self._all = []
        self._filter = ""
        self._show_hidden = self.settings.value("showHidden", False, type=bool)
        self._sort_key = self.settings.value("sortKey", "name")
        self._sort_asc = self.settings.value("sortAsc", True, type=bool)
        self._gen = 0
        self._preview_gen = 0
        self._search_gen = 0
        self._searching = False
        self._search_query = ""
        self._search_scanned = 0
        self._search_root = b""
        self._browse = None
        self._browse_lock = threading.Lock()
        self._stop = threading.Event()
        self._jobs = queue.Queue()
        self._running = None
        self._ready_serial = ""

        self._devicesIn.connect(self._on_devices)
        self._adbStatusIn.connect(self._on_adb_status)
        self._infoIn.connect(self._on_info)
        self._folderIn.connect(self._on_folder)
        self._previewIn.connect(self._on_preview)
        self._searchIn.connect(self._on_search)
        self._jobDone.connect(self._on_job_done)

        self._poll = QTimer(self, interval=200, timeout=self._poll_jobs)
        self._poll.start()

        threading.Thread(target=self._track, daemon=True, name="tracker").start()
        threading.Thread(target=self._job_loop, daemon=True, name="transfers").start()

    @Property(QObject, constant=True)
    def folder(self):
        return self._folder

    @Property(QObject, constant=True)
    def transfers(self):
        return self._transfers

    @Property(QObject, constant=True)
    def preview(self):
        return self._preview

    def shutdown(self):
        self._stop.set()
        if self._running:
            self._running.cancel = True

    # ------------------------------------------------------------------ devices

    def _track(self):
        while not self._stop.is_set():
            try:
                if not self.adb.start_server():
                    self._adbStatusIn.emit("missing", "The adb tool is not installed.")
                    self._stop.wait(5)
                    continue
                self._adbStatusIn.emit("ready", "")
                self.adb.track_devices(self._devicesIn.emit, self._stop.is_set)
            except (ServerUnavailable, AdbError, OSError, ValueError) as e:
                self._adbStatusIn.emit("error", str(e))
                self._devicesIn.emit([])
                self._stop.wait(1.5)

    @Slot(str, str)
    def _on_adb_status(self, status, err):
        if (status, err) != (self._adb_status, self._adb_error):
            self._adb_status, self._adb_error = status, err
            self.devicesChanged.emit()

    @Slot(object)
    def _on_devices(self, devices):
        self._devices = devices
        current = next((d for d in devices if d["serial"] == self._serial), None)
        if current is None:
            current = next((d for d in devices if d["state"] == "device"), devices[0] if devices else None)
        serial = current["serial"] if current else ""
        state = current["state"] if current else ""
        was_ready = self._ready_serial
        self.devicesChanged.emit()
        if serial != self._serial:
            self._serial = serial
            self._info, self._places = {}, []
            self._path, self._back, self._fwd = b"", [], []
            self._close_browse()
            self.deviceChanged.emit()
            self.navChanged.emit()
        if state == "device" and was_ready != serial:
            self._ready_serial = serial
            self._load_device()
        elif state != "device" and was_ready:
            self._ready_serial = ""
            self._close_browse()
            self.cancelSearch()
            self.folder.set_rows([], keep_selection=False)
            self.deviceChanged.emit()

    def _load_device(self):
        serial = self._serial

        def work():
            try:
                feats = self.adb.features(serial)
                text = self.adb.shell(serial, INFO_CMD)
                info = {"_features": feats}
                for line in text.splitlines():
                    line = line.strip()
                    if line.startswith("ro.") and "=" in line:
                        k, v = line.split("=", 1)
                        info[k] = v.strip()
                    elif line.startswith("level:"):
                        info["battery"] = line.split(":", 1)[1].strip()
                    elif line and line[0] == "/":
                        parts = line.split()
                        if len(parts) >= 4 and parts[1].isdigit():
                            info["total"] = int(parts[1]) * 1024
                            info["used"] = int(parts[2]) * 1024
                            info["free"] = int(parts[3]) * 1024
                places = []
                with self.adb.sync(serial, feats) as ss:
                    for title, icon, raw, tip in PLACES:
                        e = ss.stat(raw)
                        if e is not None and e.is_dir:
                            places.append({"title": title, "icon": icon, "path": display(raw), "tip": tip})
                info["_places"] = places
                self._infoIn.emit(serial, info)
            except (AdbError, OSError) as e:
                self._infoIn.emit(serial, {"_error": str(e)})

        threading.Thread(target=work, daemon=True).start()

    @Slot(str, object)
    def _on_info(self, serial, info):
        if serial != self._serial:
            return
        if "_error" in info:
            self._folder_error = info["_error"]
            self.navChanged.emit()
            return
        self._features = info.pop("_features")
        self._places = info.pop("_places")
        self._info = info
        self.deviceChanged.emit()
        self.devicesChanged.emit()
        if not self._path:
            self._navigate(STORAGE if any(p["path"] == display(STORAGE) for p in self._places) else b"/")
        else:
            self._load(self._path)

    def _device(self):
        return next((d for d in self._devices if d["serial"] == self._serial), None)

    def _state(self):
        d = self._device()
        return d["state"] if d else ""

    @Property(str, notify=devicesChanged)
    def adbStatus(self):
        return self._adb_status

    @Property(str, notify=devicesChanged)
    def adbError(self):
        return self._adb_error

    @Property(str, notify=devicesChanged)
    def deviceState(self):
        """none device unauthorized offline nopermission connecting other"""
        s = self._state()
        if not s:
            return "none"
        if s == "device":
            return "device" if self._info else "connecting"
        if s.startswith("no permissions"):
            return "nopermission"
        if s in ("unauthorized", "offline", "authorizing", "connecting"):
            return "unauthorized" if s == "authorizing" else s
        return "other"

    @Property(str, notify=devicesChanged)
    def rawState(self):
        return self._state()

    @Property("QVariantList", notify=devicesChanged)
    def devices(self):
        return [{"serial": d["serial"], "state": d["state"], "name": self._name_for(d),
                 "transport": "USB" if d["usb"] else ("Wi-Fi" if ":" in d["serial"] else "USB"),
                 "current": d["serial"] == self._serial} for d in self._devices]

    def _name_for(self, d):
        if d["serial"] == self._serial and self._info:
            return self.deviceName
        return d["model"] or d["serial"]

    @Slot(str)
    def selectDevice(self, serial):
        if serial == self._serial:
            return
        self._serial = serial
        self._ready_serial = ""
        self._info, self._places, self._path, self._back, self._fwd = {}, [], b"", [], []
        self._close_browse()
        self.folder.set_rows([], keep_selection=False)
        self.deviceChanged.emit()
        self._on_devices(self._devices)

    @Property(str, notify=deviceChanged)
    def deviceName(self):
        i = self._info
        name = i.get("ro.product.marketname") or ""
        if not name:
            maker = (i.get("ro.product.manufacturer") or "").capitalize()
            model = i.get("ro.product.model") or (self._device() or {}).get("model", "")
            name = f"{maker} {model}".strip()
        return name or self._serial

    @Property(str, notify=deviceChanged)
    def deviceModel(self):
        return self._info.get("ro.product.model", "")

    @Property(str, notify=deviceChanged)
    def deviceSerial(self):
        return self._serial

    @Property(str, notify=deviceChanged)
    def androidVersion(self):
        return self._info.get("ro.build.version.release", "")

    @Property(str, notify=deviceChanged)
    def battery(self):
        return self._info.get("battery", "")

    @Property(str, notify=devicesChanged)
    def transport(self):
        d = self._device()
        if not d:
            return ""
        return "USB" if d["usb"] or ":" not in d["serial"] else "Wi-Fi"

    @Property(float, notify=deviceChanged)
    def storageUsedFraction(self):
        t = self._info.get("total", 0)
        return self._info.get("used", 0) / t if t else 0.0

    @Property(str, notify=deviceChanged)
    def storageText(self):
        if "total" not in self._info:
            return ""
        return f"{fmt_size(self._info['used'])} used of {fmt_size(self._info['total'])}"

    @Property(str, notify=deviceChanged)
    def storageFree(self):
        return fmt_size(self._info["free"]) + " free" if "free" in self._info else ""

    @Property("QVariantList", notify=deviceChanged)
    def places(self):
        return self._places

    # ------------------------------------------------------------------ browsing

    def _close_browse(self):
        with self._browse_lock:
            if self._browse:
                self._browse.close()
                self._browse = None

    def _browse_session(self):
        if self._browse is None:
            self._browse = self.adb.sync(self._serial, self._features)
        return self._browse

    def _navigate(self, raw, push=True):
        if push and self._path and raw != self._path:
            self._back.append(self._path)
            self._fwd.clear()
        self._path = raw
        self._filter = ""
        self.cancelSearch()
        self.folder.selected.clear()
        self._load(raw)

    def _load(self, raw):
        self._gen += 1
        gen = self._gen
        self._loading = True
        self._folder_error = ""
        self.navChanged.emit()
        serial = self._serial

        def work():
            for attempt in (0, 1):
                try:
                    with self._browse_lock:
                        ss = self._browse_session()
                        entries, opened = ss.list(raw)
                        items = []
                        for e in entries:
                            full = join(raw, e.name)
                            target = None
                            if e.is_link:
                                t = ss.stat(full)
                                target = t.mode if t else None
                            items.append(Item(full, e, target))
                    if not opened and not items:
                        opened = readable(self.adb, serial, raw)
                    if serial == self._serial:
                        self._folderIn.emit(gen, raw, items, opened or bool(items), "")
                    return
                except (AdbError, OSError) as e:
                    with self._browse_lock:
                        if self._browse:
                            self._browse.close()
                        self._browse = None
                    if attempt:
                        self._folderIn.emit(gen, raw, [], True, str(e))

        threading.Thread(target=work, daemon=True).start()

    @Slot(int, object, object, bool, str)
    def _on_folder(self, gen, raw, items, opened, error):
        if gen != self._gen:
            return
        self._loading = False
        self._folder_error = error
        self._folder_opened = opened
        self._all = items
        if not self._searching and not self.folder.search_mode:
            self._apply()
        self.navChanged.emit()
        self._update_preview()

    def _sorted(self, items):
        key = self._sort_key
        if key == "size":
            k = lambda it: (it.size if not it.is_dir else -1, it.name.casefold())
        elif key == "date":
            k = lambda it: (it.mtime, it.name.casefold())
        elif key == "kind":
            k = lambda it: (it.kind, it.name.rsplit(".", 1)[-1].casefold(), it.name.casefold())
        else:
            k = lambda it: it.name.casefold()
        dirs = sorted((i for i in items if i.is_dir), key=k, reverse=not self._sort_asc)
        files = sorted((i for i in items if not i.is_dir), key=k, reverse=not self._sort_asc)
        if key == "size" and not self._sort_asc:
            return files + dirs
        return dirs + files

    def _visible(self, items):
        f = self._filter.casefold()
        out = []
        for it in items:
            if not self._show_hidden and it.name.startswith("."):
                continue
            if f:
                if any(c in f for c in "*?["):
                    if not fnmatch.fnmatch(it.name.casefold(), f):
                        continue
                elif f not in it.name.casefold():
                    continue
            out.append(it)
        return out

    def _apply(self):
        self.folder.search_mode = False
        self.folder.set_rows(self._sorted(self._visible(self._all)))
        self.changed.emit()

    @Property(str, notify=navChanged)
    def path(self):
        return pretty_path(self._path) if self._path else ""

    @Property(str, notify=navChanged)
    def rawPath(self):
        return display(self._path)

    @Property("QVariantList", notify=navChanged)
    def crumbs(self):
        if not self._path:
            return []
        if self._path == STORAGE or self._path.startswith(STORAGE + b"/"):
            out = [{"name": "Internal storage", "path": display(STORAGE)}]
            rest, base = self._path[len(STORAGE):], STORAGE
        else:
            out = [{"name": "Device", "path": "/"}]
            rest, base = self._path, b""
        for part in [p for p in rest.split(b"/") if p]:
            base = base + b"/" + part
            out.append({"name": display(part), "path": display(base)})
        return out

    @Property(str, notify=navChanged)
    def folderTitle(self):
        c = self.crumbs
        return c[-1]["name"] if c else ""

    @Property(bool, notify=navChanged)
    def loading(self):
        return self._loading

    @Property(str, notify=navChanged)
    def folderError(self):
        return self._folder_error

    @Property(bool, notify=navChanged)
    def folderUnreadable(self):
        return not self._folder_opened and not self._loading

    @Property(bool, notify=navChanged)
    def canBack(self):
        return bool(self._back)

    @Property(bool, notify=navChanged)
    def canForward(self):
        return bool(self._fwd)

    @Property(bool, notify=navChanged)
    def atRoot(self):
        return self._path == b"/"

    @Property(bool, notify=navChanged)
    def canUp(self):
        return bool(self._path) and self._path != b"/"

    @Property(int, notify=changed)
    def totalCount(self):
        return len(self._all)

    @Property(int, notify=changed)
    def folderCount(self):
        return len(self.folder.rows)

    @Property(int, notify=changed)
    def hiddenCount(self):
        return 0 if self._show_hidden else sum(1 for it in self._all if it.name.startswith("."))

    @Property(str, notify=changed)
    def folderSummary(self):
        rows = self.folder.rows
        nd = sum(1 for r in rows if r.is_dir)
        nf = len(rows) - nd
        size = sum(r.size for r in rows if not r.is_dir)
        parts = []
        if nd:
            parts.append(f"{nd} folder{'s' if nd != 1 else ''}")
        if nf:
            parts.append(f"{nf} file{'s' if nf != 1 else ''} ({fmt_size(size)})")
        return ", ".join(parts) or "Empty"

    @Slot(str)
    def openPath(self, path):
        path = path.strip()
        if not path:
            return
        if path.lower().startswith("internal storage"):
            path = display(STORAGE) + path[len("internal storage"):]
        elif path.startswith("~"):
            path = display(STORAGE) + path[1:]
        elif not path.startswith("/"):
            path = display(join(self._path or STORAGE, path.encode()))
        raw = posixpath.normpath(path).encode()
        if raw.startswith(b"//"):
            raw = raw[1:]
        self._navigate(raw)

    @Slot(int)
    def activate(self, row):
        """Double-click / Enter: folders open, files show their preview or open externally."""
        if not 0 <= row < len(self.folder.rows):
            return
        it = self.folder.rows[row]
        if it.is_dir:
            self._navigate(it.raw)
        elif stat.S_ISLNK(it.mode) and it.target_mode is None:
            self._navigate(it.raw)        # unresolved link: try it as a folder
        else:
            self.openExternally(row)

    @Slot()
    def back(self):
        if self._back:
            self._fwd.append(self._path)
            self._navigate(self._back.pop(), push=False)

    @Slot()
    def forward(self):
        if self._fwd:
            self._back.append(self._path)
            self._navigate(self._fwd.pop(), push=False)

    @Slot()
    def up(self):
        if self.canUp:
            child = self._path
            self._navigate(posixpath.dirname(self._path.rstrip(b"/")) or b"/")
            self.folder.selected = {child}
            self.folder.anchor = child

    @Slot()
    def refresh(self):
        if self._state() == "device" and self._path:
            self._load(self._path)

    @Slot(str)
    def setFilter(self, text):
        if text != self._filter:
            self._filter = text
            if self.folder.search_mode:
                return
            self._apply()

    @Property(str, notify=changed)
    def filter(self):
        return self._filter

    @Property(bool, notify=changed)
    def showHidden(self):
        return self._show_hidden

    @showHidden.setter
    def showHidden(self, v):
        if v != self._show_hidden:
            self._show_hidden = v
            self.settings.setValue("showHidden", v)
            if self.folder.search_mode:
                self.changed.emit()
            else:
                self._apply()

    @Property(str, notify=changed)
    def sortKey(self):
        return self._sort_key

    @Property(bool, notify=changed)
    def sortAsc(self):
        return self._sort_asc

    @Slot(str)
    def setSort(self, key):
        if key == self._sort_key:
            self._sort_asc = not self._sort_asc
        else:
            self._sort_key, self._sort_asc = key, key in ("name", "kind")
        self.settings.setValue("sortKey", self._sort_key)
        self.settings.setValue("sortAsc", self._sort_asc)
        self.folder.set_rows(self._sorted(self.folder.rows))
        self.changed.emit()

    # ------------------------------------------------------------------ selection

    @Slot(int, bool, bool)
    def select(self, row, ctrl=False, shift=False):
        m = self.folder
        if not 0 <= row < len(m.rows):
            if not ctrl and not shift:
                m.selected.clear()
                m.refresh_selection()
                self._update_preview()
            return
        raw = m.rows[row].raw
        if shift and m.anchor is not None:
            a = next((i for i, it in enumerate(m.rows) if it.raw == m.anchor), row)
            lo, hi = sorted((a, row))
            span = {it.raw for it in m.rows[lo:hi + 1]}
            m.selected = (m.selected | span) if ctrl else span
        elif ctrl:
            m.selected ^= {raw}
            m.anchor = raw
        else:
            m.selected = {raw}
            m.anchor = raw
        m.refresh_selection()
        self._update_preview()

    @Slot()
    def selectAll(self):
        self.folder.selected = {it.raw for it in self.folder.rows}
        self.folder.refresh_selection()
        self._update_preview()

    @Slot()
    def clearSelection(self):
        self.select(-1)

    @Slot(int, result=bool)
    def isSelected(self, row):
        return 0 <= row < len(self.folder.rows) and self.folder.rows[row].raw in self.folder.selected

    @Property(int, notify=changed)
    def selectedCount(self):
        return len(self.folder.selected)

    @Slot(result=int)
    def currentRow(self):
        m = self.folder
        return next((i for i, it in enumerate(m.rows) if it.raw == m.anchor), -1)

    # ------------------------------------------------------------------ preview

    def _update_preview(self):
        self.changed.emit()
        sel = self.folder.selected_items()
        self._preview_gen += 1
        gen = self._preview_gen
        if not sel:
            contains = self.folderSummary if self._folder_opened else "Can't be read without root"
            self.preview.set(mode="folder" if self._path else "none", title=self.folderTitle,
                             icon="lock" if not self._folder_opened else "folder-open", kindLabel="Folder",
                             rows=[{"k": "Contains", "v": contains},
                                   {"k": "Location", "v": self.path}])
            return
        if len(sel) > 1:
            nd = sum(1 for s in sel if s.is_dir)
            size = sum(s.size for s in sel if not s.is_dir)
            rows = [{"k": "Files", "v": f"{len(sel) - nd} ({fmt_size(size)})"}]
            if nd:
                rows.append({"k": "Folders", "v": f"{nd} (sizes counted when fetched)"})
            self.preview.set(mode="multi", title=f"{len(sel)} items selected", icon="stack",
                             kindLabel="Selection", rows=rows, count=len(sel))
            return
        it = sel[0]
        rows = []
        if not it.is_dir:
            rows.append({"k": "Size", "v": f"{fmt_size(it.size)}" + (f"  ({it.size:,} bytes)" if it.size >= 1000 else "")})
        rows.append({"k": "Modified", "v": datetime.fromtimestamp(it.mtime).strftime("%-d %B %Y, %H:%M") if it.mtime else "—"})
        rows.append({"k": "Location", "v": pretty_path(posixpath.dirname(it.raw))})
        if stat.S_ISLNK(it.mode):
            rows.append({"k": "Link", "v": "Points elsewhere on the phone"})
        rows.append({"k": "Permissions", "v": stat.filemode(it.target_mode if it.target_mode is not None else it.mode)})
        base = dict(mode="file", title=it.name, icon="folder" if it.is_dir else KIND_ICON.get(it.kind, "file"),
                    kindLabel=KIND_LABEL.get(it.kind, "File"), rows=rows)
        if it.is_dir:
            self.preview.set(**dict(base, mode="folder", icon="folder", content="none"))
            return
        if it.error:
            self.preview.set(**base, content="error", note="The phone lists this file but won't say anything about it.")
            return
        if it.kind in ("video", "audio", "apk", "archive", "document", "pdf") or \
                (it.kind == "image" and it.size > PREVIEW_IMAGE_MAX):
            self.preview.set(**base, content="media")
            return
        self.preview.set(**base, content="loading")
        serial, features = self._serial, self._features
        cache = self._cache_path(it)

        def work():
            try:
                if it.kind == "image":
                    if not (os.path.exists(cache) and os.path.getsize(cache) == it.size):
                        tmp = cache + ".part"
                        os.makedirs(os.path.dirname(cache), exist_ok=True)
                        with self.adb.sync(serial, features) as ss, open(tmp, "wb") as f:
                            ss.recv(it.raw, f.write, cancelled=lambda: gen != self._preview_gen)
                        os.replace(tmp, cache)
                    self._previewIn.emit(gen, {"content": "image", "imageUrl": QUrl.fromLocalFile(cache).toString()})
                    return
                buf = bytearray()
                limit = min(it.size, PREVIEW_TEXT_MAX)
                if limit:
                    with self.adb.sync(serial, features) as ss:
                        ss.recv(it.raw, buf.extend, limit=limit)
                data = bytes(buf)
                if b"\0" not in data[:8192]:
                    try:
                        cut = len(data)
                        for back in range(4):          # a multibyte character split by the limit
                            try:
                                text = data[:cut - back].decode("utf-8")
                                break
                            except UnicodeDecodeError:
                                if back == 3:
                                    raise
                        note = f"Showing the first {fmt_size(limit)}." if limit < it.size else ""
                        self._previewIn.emit(gen, {"content": "text", "text": text, "note": note})
                        return
                    except UnicodeDecodeError:
                        pass
                self._previewIn.emit(gen, {"content": "hex", "text": hexdump(data[:PREVIEW_HEX_BYTES]),
                                           "note": f"First {min(len(data), PREVIEW_HEX_BYTES):,} bytes"})
            except Cancelled:
                pass
            except (AdbError, OSError) as e:
                self._previewIn.emit(gen, {"content": "error", "note": str(e)})

        threading.Thread(target=work, daemon=True).start()

    @Slot(int, object)
    def _on_preview(self, gen, d):
        if gen == self._preview_gen:
            cur = dict(self.preview._d)
            cur.update(d)
            self.preview.set(**cur)

    def _cache_path(self, it):
        h = hashlib.sha1(self._serial.encode() + b"\0" + it.raw + b"\0" + str((it.size, it.mtime)).encode()).hexdigest()[:20]
        ext = it.name.rsplit(".", 1)[-1] if "." in it.name else "bin"
        return os.path.join(self.cache_dir, f"{h}.{ext}")

    # ------------------------------------------------------------------ search

    @Slot(str)
    def search(self, text):
        """Looks for names containing `text` (or matching a * ? pattern) in this folder and
        every folder below it."""
        text = text.strip()
        self.cancelSearch(restore=False)
        if not text:
            self._apply()
            return
        self._search_gen += 1
        gen = self._search_gen
        self._searching = True
        self._search_query = text
        self._search_scanned = 0
        self._search_root = self._path
        self.folder.search_mode = True
        self.folder.selected.clear()
        self.folder.set_rows([], keep_selection=False)
        self.searchChanged.emit()
        self.changed.emit()
        serial, features, root = self._serial, self._features, self._path
        q = text.casefold()
        pattern = any(c in q for c in "*?[")
        hidden = self._show_hidden

        def work():
            found, batch, scanned, last = 0, [], 0, time.monotonic()
            try:
                with self.adb.sync(serial, features) as ss:
                    stack = [root]
                    while stack and gen == self._search_gen and found < SEARCH_LIMIT:
                        d = stack.pop()
                        try:
                            entries, _ = ss.list(d)
                        except AdbError:
                            continue
                        scanned += 1
                        for e in sorted(entries, key=lambda e: e.name, reverse=True):
                            name = display(e.name)
                            if not hidden and name.startswith("."):
                                continue
                            full = join(d, e.name)
                            if e.is_dir:
                                stack.append(full)
                            n = name.casefold()
                            if (fnmatch.fnmatch(n, q) if pattern else q in n):
                                batch.append(Item(full, e))
                                found += 1
                        if time.monotonic() - last > 0.25:
                            self._searchIn.emit(gen, (batch, scanned), False)
                            batch, last = [], time.monotonic()
            except (AdbError, OSError):
                pass
            self._searchIn.emit(gen, (batch, scanned), True)

        threading.Thread(target=work, daemon=True).start()

    @Slot(int, object, bool)
    def _on_search(self, gen, payload, finished):
        if gen != self._search_gen:
            return
        batch, scanned = payload
        self._search_scanned = scanned
        self.folder.append_rows(batch)
        if finished:
            self._searching = False
        self.searchChanged.emit()
        self.changed.emit()

    @Slot()
    def cancelSearch(self, restore=True):
        was = self._searching or self.folder.search_mode
        self._search_gen += 1
        self._searching = False
        if was:
            self.folder.search_mode = False
            self._search_query = ""
            if restore:
                self._apply()
            self.searchChanged.emit()

    @Property(bool, notify=searchChanged)
    def searching(self):
        return self._searching

    @Property(bool, notify=searchChanged)
    def inSearch(self):
        return self.folder.search_mode

    @Property(str, notify=searchChanged)
    def searchSummary(self):
        if not self.folder.search_mode:
            return ""
        n = len(self.folder.rows)
        where = pretty_path(self._search_root).rsplit("/", 1)[-1]
        found = f"{n:,} match{'es' if n != 1 else ''}" + (" (stopped at the limit)" if n >= SEARCH_LIMIT else "")
        if self._searching:
            return f"Searching “{where}” for “{self._search_query}”… {found} in {self._search_scanned:,} folders"
        return f"{found} for “{self._search_query}” in “{where}” and its {self._search_scanned - 1:,} subfolders"

    @Slot(int)
    def reveal(self, row):
        """Search result → open its folder with it selected."""
        if 0 <= row < len(self.folder.rows):
            it = self.folder.rows[row]
            self.cancelSearch(restore=False)
            self._navigate(posixpath.dirname(it.raw) or b"/")
            self.folder.selected = {it.raw}
            self.folder.anchor = it.raw

    # ------------------------------------------------------------------ transfers

    @Property(str, notify=transfersChanged)
    def destination(self):
        d = self.settings.value("destination", "")
        if d:
            return d
        base = QStandardPaths.writableLocation(QStandardPaths.DownloadLocation) or os.path.expanduser("~/Downloads")
        return os.path.join(base, (self.deviceName or "Phone").replace("/", "-"))

    @Property(str, notify=transfersChanged)
    def destinationDisplay(self):
        return self.destination.replace(os.path.expanduser("~"), "~", 1)

    @Slot(str)
    def setDestination(self, url):
        path = QUrl(url).toLocalFile() if "://" in url else url
        if path:
            self.settings.setValue("destination", path)
            self.transfersChanged.emit()

    @Slot()
    def openDestination(self):
        os.makedirs(self.destination, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(self.destination))

    @Slot()
    def fetchSelected(self):
        sel = self.folder.selected_items()
        if not sel:
            sel = [it for it in self.folder.rows] if not self.folder.search_mode else []
            if not sel:
                return
        self._enqueue(Job(self._serial, [(it.raw, it.is_dir, it.name) for it in sel], self.destination,
                          title=None if self.folder.selected else f"All of “{self.folderTitle}”"))

    @Slot(int)
    def fetchRow(self, row):
        if 0 <= row < len(self.folder.rows):
            it = self.folder.rows[row]
            self._enqueue(Job(self._serial, [(it.raw, it.is_dir, it.name)], self.destination))

    @Slot()
    def fetchFolder(self):
        if self._path:
            name = posixpath.basename(self._path.rstrip(b"/")) or b"device-root"
            self._enqueue(Job(self._serial, [(self._path, True, display(name))], self.destination))

    @Slot(int)
    def openExternally(self, row):
        if 0 <= row < len(self.folder.rows):
            it = self.folder.rows[row]
            if it.is_dir:
                return
            cache = self._cache_path(it)
            if os.path.exists(cache) and os.path.getsize(cache) == it.size:
                QDesktopServices.openUrl(QUrl.fromLocalFile(cache))
                return
            job = Job(self._serial, [(it.raw, False, it.name)], cache, kind="open", title=it.name)
            job.cache_target = cache
            job.size_hint = it.size
            self._enqueue(job)

    @Slot()
    def openSelected(self):
        sel = self.folder.selected_items()
        if len(sel) == 1:
            self.openExternally(self.folder.rows.index(sel[0]))

    def _enqueue(self, job):
        self.transfers.add(job)
        self._jobs.put(job)
        self.transfersChanged.emit()

    @Slot(int)
    def cancelTransfer(self, job_id):
        for j in self.transfers.jobs:
            if j.id == job_id and j.state in ("queued", "scanning", "running"):
                j.cancel = True
                if j.state == "queued":
                    j.state = "cancelled"
                    self.transfers.changed(j)
        self.transfersChanged.emit()

    @Slot(int)
    def showTransfer(self, job_id):
        for j in self.transfers.jobs:
            if j.id == job_id:
                target = j.result_path or j.dest
                if os.path.isfile(target):
                    QDesktopServices.openUrl(QUrl.fromLocalFile(os.path.dirname(target)))
                elif os.path.isdir(target):
                    QDesktopServices.openUrl(QUrl.fromLocalFile(target))

    @Slot()
    def clearFinished(self):
        self.transfers.remove_finished()
        self.transfersChanged.emit()

    @Property(int, notify=transfersChanged)
    def activeTransfers(self):
        return sum(1 for j in self.transfers.jobs if j.state in ("queued", "scanning", "running"))

    @Property(int, notify=transfersChanged)
    def transferCount(self):
        return len(self.transfers.jobs)

    @Property(float, notify=transfersChanged)
    def overallProgress(self):
        act = [j for j in self.transfers.jobs if j.state in ("queued", "scanning", "running")]
        tot = sum(j.total for j in act)
        return sum(j.done for j in act) / tot if tot else 0.0

    def _poll_jobs(self):
        j = self._running
        if j is not None:
            j.tick()
            self.transfers.changed(j)
            self.transfersChanged.emit()

    def _job_loop(self):
        while not self._stop.is_set():
            try:
                job = self._jobs.get(timeout=0.5)
            except queue.Empty:
                continue
            if job.cancel:
                continue
            self._running = job
            try:
                self._run_job(job)
            except Exception as e:                  # keep the queue alive whatever happens
                job.errors.append(str(e))
                job.state = "failed"
            self._running = None
            self._jobDone.emit(job)

    def _run_job(self, job):
        job.started = time.monotonic()
        job.state = "scanning"
        files, dirs = [], []
        ss = self.adb.sync(job.serial, self._features)
        try:
            if job.kind == "open":
                raw, _, name = job.items[0]
                files.append((raw, None, job.size_hint, 0))
            else:
                for raw, is_dir, name in job.items:
                    if is_dir:
                        self._walk(ss, raw, name, files, dirs, job)
                    else:
                        e = ss.stat(raw)
                        if e is None:
                            job.errors.append(f"{name} has gone from the phone")
                        else:
                            files.append((raw, name, e.size, e.mtime))
                    if job.cancel:
                        break
            job.files_total = len(files)
            job.total = sum(f[2] for f in files)
            if job.cancel:
                job.state = "cancelled"
                return
            job.state = "running"
            job._last = (time.monotonic(), 0)
            for rel in dirs:
                os.makedirs(os.path.join(job.dest, rel), exist_ok=True)
            for raw, rel, size, mtime in files:
                if job.cancel:
                    break
                if job.kind == "open":
                    local = job.cache_target
                else:
                    local = os.path.join(job.dest, rel)
                    if os.path.exists(local) and os.path.getsize(local) == size and int(os.path.getmtime(local)) == mtime:
                        job.done += size
                        job.files_done += 1
                        job.skipped += 1
                        if len(files) == 1:
                            job.result_path = local
                        continue
                    local = unique_path(local)
                os.makedirs(os.path.dirname(local), exist_ok=True)
                tmp = local + ".tether-part"
                job.current = rel or ""
                before = job.done

                def progress(n):
                    job.done += n

                try:
                    if ss.sock is None:
                        ss = self.adb.sync(job.serial, self._features)
                    with open(tmp, "wb") as out:
                        ss.recv(raw, out.write, progress, lambda: job.cancel)
                    os.replace(tmp, local)
                    if mtime:
                        os.utime(local, (mtime, mtime))
                    job.files_done += 1
                    if len(files) == 1 or job.kind == "open":
                        job.result_path = local
                except Cancelled:
                    _remove(tmp)
                    break
                except AdbError as e:
                    _remove(tmp)
                    job.done = before + size
                    job.errors.append(f"{rel or posixpath.basename(display(raw))}: {e}")
                except (OSError, socket.timeout) as e:
                    _remove(tmp)
                    job.done = before + size
                    job.errors.append(f"{rel or posixpath.basename(display(raw))}: {e}")
                    ss.close()
                    ss = self.adb.sync(job.serial, self._features)
            if len(job.items) > 1 or job.items[0][1]:
                job.result_path = job.dest
            if job.cancel:
                job.state = "cancelled"
            elif job.errors and job.files_done == 0 and job.files_total:
                job.state = "failed"
            else:
                job.state = "done"
        finally:
            ss.close()

    def _walk(self, ss, raw, rel, files, dirs, job):
        dirs.append(rel)
        stack = [(raw, rel)]
        while stack and not job.cancel:
            d, r = stack.pop()
            entries, opened = ss.list(d)
            if not opened and not entries:
                if not readable(self.adb, job.serial, d):
                    job.errors.append(f"{r}: the phone won't let this folder be read")
                continue
            for e in entries:
                name = os.fsdecode(e.name)
                child, crel = join(d, e.name), os.path.join(r, name)
                if e.error:
                    job.errors.append(f"{crel}: unreadable")
                elif e.is_dir:
                    dirs.append(crel)
                    stack.append((child, crel))
                elif e.is_file:
                    files.append((child, crel, e.size, e.mtime))
                    job.files_total = len(files)
                # links and special files inside folders are skipped: links can loop

    @Slot(object)
    def _on_job_done(self, job):
        self.transfers.changed(job)
        self.transfersChanged.emit()
        if job.kind == "open":
            if job.state == "done" and job.result_path:
                QDesktopServices.openUrl(QUrl.fromLocalFile(job.result_path))
            elif job.state == "failed":
                self.toast.emit(f"Couldn't open {job.title}: {job.errors[0] if job.errors else 'unknown error'}", "warning")
            return
        if job.state == "done":
            msg = f"Fetched {job.title}" + (f" — {len(job.errors)} couldn't be read" if job.errors else "")
            self.toast.emit(msg, "warning" if job.errors else "check-circle")
        elif job.state == "failed":
            self.toast.emit(f"Couldn't fetch {job.title}: {job.errors[0] if job.errors else 'unknown error'}", "warning")

    # ------------------------------------------------------------------ misc

    @Slot(str)
    def copyText(self, text):
        from PySide6.QtGui import QGuiApplication
        QGuiApplication.clipboard().setText(text)
        self.toast.emit("Copied", "copy")

    @Slot()
    def copySelectedPath(self):
        sel = self.folder.selected_items()
        self.copyText(display(sel[0].raw) if len(sel) == 1 else display(self._path))

    @Slot()
    def restartAdb(self):
        def work():
            if self.adb.adb_path:
                import subprocess
                env = dict(os.environ, ANDROID_ADB_SERVER_PORT=str(self.adb.port))
                subprocess.run([self.adb.adb_path, "kill-server"], env=env, capture_output=True, timeout=20)
        threading.Thread(target=work, daemon=True).start()
        self.toast.emit("Restarting the connection to the phone…", "arrows-clockwise")


def _remove(path):
    try:
        os.remove(path)
    except OSError:
        pass


def hexdump(data, width=8):
    lines = []
    for off in range(0, len(data), width):
        chunk = data[off:off + width]
        hx = " ".join(f"{b:02x}" for b in chunk)
        asc = "".join(chr(b) if 32 <= b < 127 else "·" for b in chunk)
        lines.append(f"{off:06x}  {hx:<{width * 3 - 1}}  {asc}")
    return "\n".join(lines)


def prune_cache(cache_dir, keep_bytes=1_000_000_000):
    try:
        files = [(e.stat().st_mtime, e.stat().st_size, e.path) for e in os.scandir(cache_dir) if e.is_file()]
    except OSError:
        return
    total = sum(f[1] for f in files)
    for _, size, path in sorted(files):
        if total <= keep_bytes:
            break
        _remove(path)
        total -= size
