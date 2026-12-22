#!/bin/sh
# First-time install helper: serves Password Locker on this computer so the browser can install it as an app.
cd "$(dirname "$0")"
( sleep 1; (open http://localhost:8765/ || xdg-open http://localhost:8765/) >/dev/null 2>&1 ) &
python3 -m http.server 8765 --bind 127.0.0.1
