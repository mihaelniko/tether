#!/bin/bash
# Runs the window's scripted self-test offscreen against a fake phone (no real device, nothing
# drawn on the desktop). Screenshots land in $OUT (default: a temp folder, printed at the end).
#   tools/selftest.sh [OUT]
set -u
cd "$(dirname "$0")/.."
WORK=$(mktemp -d -t tether-selftest-XXXX)
OUT=${1:-$WORK/shots}
PORT=$(python3 -c 'import socket;s=socket.socket();s.bind(("127.0.0.1",0));print(s.getsockname()[1])')
python3 tests/make_fake_phone.py "$WORK/phone" >/dev/null 2>&1 || { echo "could not build the fake phone"; exit 1; }
echo device > "$WORK/state"
python3 tests/fake_adbd.py "$WORK/phone" "$PORT" --state-file "$WORK/state" --rate 40000000 ${FAKE_ARGS:-} >"$WORK/fake.log" 2>&1 &
FAKE=$!
trap 'kill $FAKE 2>/dev/null; chmod -R u+rwx "$WORK/phone" 2>/dev/null; rm -rf "$WORK/phone" "$WORK/cache" "$OUT/fetched"' EXIT
sleep 0.5
rm -rf "$OUT"
ANDROID_ADB_SERVER_PORT=$PORT TETHER_STATE_FILE="$WORK/state" TETHER_SELFTEST="$OUT" \
  XDG_CONFIG_HOME="$WORK/config" XDG_CACHE_HOME="$WORK/cache" \
  QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software QT_SCALE_FACTOR=1 \
  timeout 240 python3 -m tether 2>&1 | grep -v "^qt.qpa" | tee "$WORK/app.log"
status=${PIPESTATUS[0]}
echo "screenshots: $OUT"
exit $status
