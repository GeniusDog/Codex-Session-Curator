#!/bin/bash
# Codex Session Curator
# Developer: ZhuLong
# Homepage: https://github.com/GeniusDog

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR" || exit 1
python3 app.py
