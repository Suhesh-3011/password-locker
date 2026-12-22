#!/bin/sh
# Starts Password Locker from its source code. The first run sets it up, which needs internet once.
set -e
cd "$(dirname "$0")"
if [ ! -f .venv/ready ]; then
  echo "Setting up Password Locker, this takes a minute..."
  python3 -m venv .venv
  .venv/bin/python -m pip install --quiet "PySide6-Essentials>=6.7" "cryptography>=42"
  touch .venv/ready
fi
exec .venv/bin/python -m password_locker
