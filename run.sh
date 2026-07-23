#!/usr/bin/env bash
# Launches VideoHighlighter's GUI (main.py) using the project's .venv.
set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")"

if [[ ! -x ".venv/bin/python" ]]; then
    echo "error: .venv not found — create it first:" >&2
    echo "  python3 -m venv .venv && .venv/bin/pip install -r requirements.txt" >&2
    exit 1
fi

if ! command -v ffmpeg >/dev/null 2>&1; then
    echo "warning: ffmpeg not found on PATH — video/audio processing will fail." >&2
fi

exec .venv/bin/python main.py "$@"
