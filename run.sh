#!/bin/bash
# YouTube Downloader para macOS

cd "$(dirname "$0")"

PYTHON310="/opt/homebrew/bin/python3.10"
VENV=".venv"

# Recrear venv si usa Python < 3.10
if [ ! -f "$VENV/bin/python" ] || ! "$VENV/bin/python" -c "import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)" 2>/dev/null; then
    echo "Creando entorno virtual con Python 3.10..."
    rm -rf "$VENV"
    "$PYTHON310" -m venv "$VENV"
    "$VENV/bin/pip" install --quiet --upgrade pip
    "$VENV/bin/pip" install --quiet yt-dlp PyQt5
fi

"$VENV/bin/python" yt_downloader_mac.py
