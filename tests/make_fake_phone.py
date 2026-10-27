"""Builds a folder that looks like a phone's file system, for tests/fake_adbd.py.

    python3 tests/make_fake_phone.py ROOT
"""

import os
import subprocess
import sys
import time

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QFont, QGuiApplication, QImage, QLinearGradient, QPainter


def picture(path, w, h, hue, label, fmt=None):
    img = QImage(w, h, QImage.Format_RGB32)
    p = QPainter(img)
    g = QLinearGradient(QPointF(0, 0), QPointF(w, h))
    g.setColorAt(0, QColor.fromHsv(hue, 160, 230))
    g.setColorAt(1, QColor.fromHsv((hue + 60) % 360, 200, 90))
    p.fillRect(img.rect(), g)
    p.setPen(QColor(255, 255, 255, 220))
    f = QFont("Inter Variable")
    f.setPixelSize(h // 9)
    f.setBold(True)
    p.setFont(f)
    p.drawText(img.rect(), Qt.AlignCenter, label)
    p.end()
    img.save(path, fmt, 88)


def main(root):
    QGuiApplication(sys.argv[:1] + ["-platform", "offscreen"])
    s = os.path.join(root, "storage/emulated/0")
    for d in ["DCIM/Camera", "DCIM/Screenshots", "Pictures/Instagram", "Download", "Documents/Uni",
              "Music/Ludovico Einaudi", "Movies", "Recordings/Call", "Android/data/com.secret.app",
              "Android/media/com.whatsapp/WhatsApp/Media/WhatsApp Images", "Alarms", ".thumbnails"]:
        os.makedirs(os.path.join(s, d), exist_ok=True)
    os.makedirs(os.path.join(root, "system/app"), exist_ok=True)
    os.makedirs(os.path.join(root, "data"), exist_ok=True)
    os.makedirs(os.path.join(root, "storage/self"), exist_ok=True)

    t0 = time.time() - 86400 * 40
    for i in range(18):
        name = time.strftime("%Y%m%d_%H%M%S", time.localtime(t0 + i * 86400 * 2 + i * 977))
        picture(os.path.join(s, f"DCIM/Camera/{name}.jpg"), 1600, 1200, i * 37 % 360, f"Photo {i + 1}")
        os.utime(os.path.join(s, f"DCIM/Camera/{name}.jpg"), (t0 + i * 172800, t0 + i * 172800))
    # Samsung cameras save HEIC; Qt can read it (kimageformats) but not write it
    heic_src = os.path.join(root, "heic-src.png")
    picture(heic_src, 1200, 900, 200, "HEIC photo")
    subprocess.run(["magick", heic_src, os.path.join(s, "DCIM/Camera/20260930_181502.heic")], capture_output=True)
    os.remove(heic_src)
    for i in range(4):
        picture(os.path.join(s, f"DCIM/Screenshots/Screenshot_20261020_10{i}5{i}2_Chrome.png"), 540, 1170, 220 + i * 10,
                f"Screenshot {i + 1}")
    picture(os.path.join(s, "Pictures/Instagram/IMG_4412.jpg"), 1080, 1350, 330, "Instagram")
    picture(os.path.join(s, "Android/media/com.whatsapp/WhatsApp/Media/WhatsApp Images/IMG-20261012-WA0003.jpg"),
            1280, 960, 120, "WhatsApp")

    with open(os.path.join(s, "Documents/Uni/2WBB0 notes.md"), "w") as f:
        f.write("# 2WBB0 — Calculus week 7\n\n- Taylor polynomials: remember the remainder term\n"
                "- Weekly test: palette opens on second click\n\nÜnïcödé check: café, naïve, Ελληνικά, 日本語 ✓\n")
    with open(os.path.join(s, "Download/report.csv"), "w") as f:
        f.write("date,steps,km\n" + "".join(f"2026-10-{d:02d},{5000 + d * 311},{3 + d * 0.21:.2f}\n" for d in range(1, 27)))
    with open(os.path.join(s, "Download/big.log"), "w") as f:
        for i in range(30000):
            f.write(f"2026-10-27 12:{i // 600 % 60:02d}:{i % 60:02d} I/ActivityManager: line {i} start proc com.example\n")
    with open(os.path.join(s, "Download/firmware.bin"), "wb") as f:
        f.write(bytes(range(256)) * 64 + os.urandom(200_000))
    with open(os.path.join(s, "Download/base.apk"), "wb") as f:
        f.write(b"PK\x03\x04" + os.urandom(3_000_000))
    # a 5 GB file that takes no disk space, to check 64-bit sizes
    with open(os.path.join(s, "Movies/Holiday 4K.mp4"), "wb") as f:
        f.truncate(5_200_000_000)
    # a 120 MB video, for transfer progress
    with open(os.path.join(s, "Movies/clip.mp4"), "wb") as f:
        f.truncate(120_000_000)
    for i in range(3):
        with open(os.path.join(s, f"Music/Ludovico Einaudi/0{i + 1} - Track {i + 1}.flac"), "wb") as f:
            f.write(b"fLaC" + os.urandom(1_500_000))
    with open(os.path.join(s, "Recordings/Call/Call with Mum.m4a"), "wb") as f:
        f.write(os.urandom(400_000))
    with open(os.path.join(s, ".thumbnails/.nomedia"), "w"):
        pass
    with open(os.path.join(s, "Android/data/com.secret.app/token"), "w") as f:
        f.write("secret")
    os.chmod(os.path.join(s, "Android/data"), 0o000)        # unreadable, like on a real phone
    with open(os.path.join(root, "system/build.prop"), "w") as f:
        f.write("ro.build.version.release=16\nro.product.model=SM-S908B\n")
    os.symlink("storage/emulated/0", os.path.join(root, "sdcard"))
    os.symlink("../emulated/0", os.path.join(root, "storage/self/primary"))
    os.chmod(os.path.join(root, "data"), 0o000)
    print("fake phone at", root)


if __name__ == "__main__":
    main(sys.argv[1])
