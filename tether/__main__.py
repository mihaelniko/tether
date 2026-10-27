"""Tether: browse a phone's internal storage over USB debugging and copy files off it.

    python3 -m tether

TETHER_SELFTEST=DIR runs a scripted walk through the window (see selftest.py) and saves a
screenshot per step into DIR.
"""

import os
import signal
import sys

from PySide6.QtCore import QUrl
from PySide6.QtGui import QFontDatabase, QGuiApplication, QIcon
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtWidgets import QApplication

from .backend import App, prune_cache

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    QGuiApplication.setApplicationName("tether")
    QGuiApplication.setApplicationDisplayName("Tether")
    QGuiApplication.setDesktopFileName("tether")
    # QApplication (not QGuiApplication) so the folder picker can be the desktop's own dialog
    app = QApplication(sys.argv)
    app.setWindowIcon(QIcon(os.path.join(ROOT, "assets", "tether.svg")))
    fonts = os.path.join(ROOT, "assets", "fonts")
    for f in ("InterVariable.ttf", "Phosphor.ttf", "Phosphor-Fill.ttf", "Phosphor-Bold.ttf"):
        QFontDatabase.addApplicationFont(os.path.join(fonts, f))
    f = app.font()
    f.setFamily("Inter Variable")
    app.setFont(f)

    backend = App()
    prune_cache(backend.cache_dir)
    engine = QQmlApplicationEngine()
    engine.warnings.connect(lambda ws: [print("qml:", w.toString(), file=sys.stderr) for w in ws])
    engine.addImportPath(os.path.join(ROOT, "qml"))
    engine.rootContext().setContextProperty("App", backend)
    engine.load(QUrl.fromLocalFile(os.path.join(ROOT, "qml", "Main.qml")))
    if not engine.rootObjects():
        return 1
    window = engine.rootObjects()[0]

    signal.signal(signal.SIGINT, lambda *a: app.quit())
    app.aboutToQuit.connect(backend.shutdown)

    if os.environ.get("TETHER_SELFTEST"):
        from .selftest import SelfTest
        app._selftest = SelfTest(app, window, backend, os.environ["TETHER_SELFTEST"])
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
