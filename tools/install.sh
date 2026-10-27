#!/bin/bash
# Adds Tether to the application menu (current user only). Undo: tools/install.sh --remove
set -e
cd "$(dirname "$0")/.."
APPS=~/.local/share/applications
ICONS=~/.local/share/icons/hicolor/scalable/apps
if [ "${1:-}" = "--remove" ]; then
  rm -f "$APPS/tether.desktop" "$ICONS/tether.svg" ~/.local/bin/tether
  echo "removed"; exit 0
fi
mkdir -p "$APPS" "$ICONS" ~/.local/bin
cp assets/tether.svg "$ICONS/tether.svg"
ln -sf "$PWD/tether.sh" ~/.local/bin/tether
cat > "$APPS/tether.desktop" <<DESK
[Desktop Entry]
Type=Application
Name=Tether
GenericName=Phone file browser
Comment=Browse and copy files from an Android phone's internal storage over USB
Exec=$PWD/tether.sh
Icon=tether
Terminal=false
Categories=Utility;FileTools;
Keywords=android;phone;usb;adb;storage;files;
StartupWMClass=tether
DESK
update-desktop-database "$APPS" 2>/dev/null || true
echo "installed: Tether in the app menu, 'tether' on the command line"
