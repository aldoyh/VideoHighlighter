#!/usr/bin/env bash
# Launches VideoHighlighter's GUI (main.py) using the project's .venv.
# Automatically creates and configures .venv if missing — zero intervention required.
set -euo pipefail

# Resolve script directory reliably using $0
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

VENV_PATH=".venv"
PYTHON="$VENV_PATH/bin/python"

# ── Create .venv if missing ────────────────────────────────────────────────
if [[ ! -x "$PYTHON" ]]; then
    echo "🔧 Creating virtual environment..."
    python3 -m venv "$VENV_PATH"
    echo "♻️ .venv created."
else
    echo "♻️ .venv already present."
fi

# ── Verify core imports work; if any fail, try installing them ───────────────
# If all imports already succeed, skip pip entirely for speed.
ALL_OK=true
for mod in numpy yaml cv2 tqdm requests bs4 selenium; do
    if ! "$PYTHON" -c "import $mod" 2>/dev/null; then
        echo "🔧 Missing: $mod — attempting install..."
        "$PYTHON" -m pip install "$mod" -q 2>/dev/null || ALL_OK=false
    else
        echo "   ✅ $mod OK"
    fi
done

# Only proceed if we have a Python environment to run main.py
if [[ "$ALL_OK" == true || -x "$PYTHON" ]]; then
    # ── ffmpeg check ────────────────────────────────────────────────────────────
    if ! command -v ffmpeg >/dev/null 2>&1; then
        echo "⚠️ warning: ffmpeg not found on PATH — video/audio processing will fail." >&2
    fi

    # ── Launch the application ──────────────────────────────────────────────────
    exec "$PYTHON" main.py "$@"
else
    echo "❌ Could not resolve required packages. Attempting manual install:"
    echo "   .venv/bin/pip install -r requirements.txt"
    exit 1
fi