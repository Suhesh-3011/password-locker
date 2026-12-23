@echo off
REM Starts Password Locker from its source code. The first run sets it up, which needs internet once.
cd /d "%~dp0"
if exist .venv\ready goto run
echo Setting up Password Locker, this takes a minute...
python -m venv .venv || goto failed
.venv\Scripts\python -m pip install --quiet "PySide6-Essentials>=6.7" "cryptography>=42" || goto failed
type nul > .venv\ready
:run
start "" .venv\Scripts\pythonw.exe -m password_locker
exit /b
:failed
echo.
echo Setup failed. Check that Python 3.10 or newer is installed from python.org and that you are online.
pause
