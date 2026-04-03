#!/bin/bash
# Codex Session Curator
# Developer: ZhuLong
# Homepage: https://github.com/GeniusDog

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR" || exit 1

python3 -m pip install pyinstaller --index-url https://pypi.org/simple
python3 -m PyInstaller --noconfirm --clean --windowed --name "Codex Session Curator" app.py

echo
echo "Build finished."
echo "Output: $SCRIPT_DIR/dist/Codex Session Curator.app"
read -r -p "Press Enter to exit..."
