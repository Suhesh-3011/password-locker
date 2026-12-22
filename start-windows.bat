@echo off
REM First-time install helper: serves Password Locker on this computer so the browser can install it as an app.
cd /d "%~dp0"
start "" http://localhost:8765/
python -m http.server 8765 --bind 127.0.0.1
