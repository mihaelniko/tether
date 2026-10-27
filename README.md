# Tether

A desktop app for browsing an Android phone's internal storage over USB and copying files off it.
It uses USB debugging (adb). Nothing is installed on the phone, and nothing on it is changed:
Tether only reads.

## Run

    ./tether.sh              # or: python3 -m tether
    tools/install.sh         # adds Tether to the app menu and `tether` to ~/.local/bin
    tools/install.sh --remove

Needs `python3-pyside6` and `android-tools` (for `adb`). Both are already on this machine.

On the phone, turn on USB debugging once: **Settings › About phone › Software information**, then tap
**Build number** seven times. After that, go to **Settings › Developer options** and switch on
**USB debugging**. Plug the phone in, unlock it, and tap **Allow**. The app walks you through
the same steps when no phone is connected.

## What it does

- **Browse.** Places for Camera, Screenshots, Downloads, WhatsApp media and so on, plus the whole
  device file system (`/`). Folders that Android keeps closed without root say so.
- **Read.** Photos are previewed, including HEIC and RAW. Text files show their first 256 KB.
  Any other file shows a hex dump of its first 4 KB. **Open** copies a file to a cache and opens
  it in its usual app.
- **Fetch.** Copies files or whole folders to `~/Downloads/<phone name>`; you can change this in
  the sidebar. Folders keep their structure and file dates. A file that is already there with the
  same size and date is skipped. Any other name clash gets ` (1)` added. Transfers show speed and
  time left, and can be stopped.
- **Find.** Typing filters the current folder. **Enter** searches this folder and everything
  below it on the phone. `*` and `?` work as wildcards.
- Every control explains itself when the pointer rests on it. Several phones can be connected
  at once, and USB or Wi-Fi adb both work.

Keys: Ctrl+F find · Ctrl+L type a path · Enter open · Backspace / Alt+← back · Alt+→ forward ·
Alt+↑ up · F5 reload · Ctrl+A select all · Ctrl+S fetch · Ctrl+H hidden files · Esc close search.

## How it works

`tether/adb.py` talks to the adb server (port 5037) directly over its host and sync protocols,
instead of running the `adb` command for each step. Listings use `LIS2`, which gives 64-bit
sizes, so files over 4 GB report the right size. Transfers use `RECV`, which reports progress
chunk by chunk. The wire format follows AOSP `packages/modules/adb` (`file_sync_protocol.h`,
`daemon/file_sync_service.cpp`). `tether/backend.py` holds the models the QML window
(`qml/`) binds to, and device work runs on threads.

## Tests

    python3 -m unittest discover tests       # protocol tests against a stand-in adb server
    tools/selftest.sh [OUT]                  # whole window, offscreen, 30 steps, screenshots in OUT
    FAKE_ARGS=--no-dots tools/selftest.sh    # same, listing folders the way a FUSE mount may

`tests/fake_adbd.py` serves a folder as a phone (`tests/make_fake_phone.py` builds one). It can
also act unauthorized or unplugged. The real `adb` client lists and pulls through it unchanged,
which checks that it speaks the same protocol as a phone.

## Limits

- Without root, adb can't read other apps' private data (`/data`, often `Android/data`) or RAM.
  Tether reads storage, not process memory.
- Symbolic links inside fetched folders are skipped, because they can loop.
