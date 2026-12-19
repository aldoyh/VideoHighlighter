#!/usr/bin/env bash
# Launches VideoHighlighter's GUI (main.py) using the project's .venv.
# Automatically creates/configures .venv with a cv2-compatible Python and deps.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

VENV_PATH=".venv"
PYTHON="$VENV_PATH/bin/python"

pick_bootstrap_python() {
    local candidates=(python3.12 python3.11 python3.10 python3)
    local candidate
    for candidate in "${candidates[@]}"; do
        if command -v "$candidate" >/dev/null 2>&1; then
            echo "$candidate"
            return 0
        fi
    done
    return 1
}

check_missing_imports() {
    "$PYTHON" - <<'PY'
import importlib.util

required = ["numpy", "yaml", "cv2", "tqdm", "requests", "bs4", "selenium", "PySide6"]
required += ["torch", "ultralytics", "openvino"]
missing = [mod for mod in required if importlib.util.find_spec(mod) is None]
print(" ".join(missing))
PY
}

module_to_package() {
    case "$1" in
        numpy) echo "numpy" ;;
        yaml) echo "pyyaml" ;;
        cv2) echo "opencv-python>=4.7" ;;
        tqdm) echo "tqdm" ;;
        requests) echo "requests" ;;
        bs4) echo "beautifulsoup4" ;;
        selenium) echo "selenium" ;;
        PySide6) echo "PySide6" ;;
        torch) echo "torch" ;;
        ultralytics) echo "ultralytics" ;;
        openvino) echo "openvino==2026.2.1" ;;
        *) echo "" ;;
    esac
}

install_missing_packages() {
    local missing="$1"
    local packages=()
    local mod
    local pkg

    for mod in $missing; do
        pkg="$(module_to_package "$mod")"
        if [[ -z "$pkg" ]]; then
            continue
        fi
        packages+=("$pkg")
    done

    if [[ ${#packages[@]} -eq 0 ]]; then
        return 0
    fi

    echo "📦 Installing runtime dependencies: ${packages[*]}"
    "$PYTHON" -m pip install --upgrade pip
    "$PYTHON" -m pip install "${packages[@]}"
}

recreate_venv_with() {
    local pybin="$1"
    local backup_path
    echo "🔧 Creating virtual environment using $pybin..."
    if [[ -d "$VENV_PATH" ]]; then
        if ! rm -rf "$VENV_PATH"; then
            backup_path="${VENV_PATH}.stale.$(date +%s)"
            echo "⚠️ Could not fully remove $VENV_PATH; moving it to $backup_path"
            mv "$VENV_PATH" "$backup_path"
        fi
    fi
    "$pybin" -m venv "$VENV_PATH"
    PYTHON="$VENV_PATH/bin/python"
    echo "♻️ .venv created."
}

if [[ ! -x "$PYTHON" ]]; then
    BOOTSTRAP_PYTHON="$(pick_bootstrap_python || true)"
    if [[ -z "${BOOTSTRAP_PYTHON:-}" ]]; then
        echo "❌ Could not find a usable python3 interpreter (tried: python3.12, python3.11, python3.10, python3)." >&2
        exit 1
    fi
    recreate_venv_with "$BOOTSTRAP_PYTHON"
else
    echo "♻️ .venv already present."
fi

VENV_MM="$("$PYTHON" -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')"
if [[ "$VENV_MM" =~ ^3\.(1[3-9]|[2-9][0-9])$ ]]; then
    BOOTSTRAP_PYTHON="$(pick_bootstrap_python || true)"
    if [[ -n "${BOOTSTRAP_PYTHON:-}" && "$("$BOOTSTRAP_PYTHON" -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')" != "$VENV_MM" ]]; then
        echo "⚠️ Existing .venv uses Python $VENV_MM (often incompatible with opencv-python wheels). Recreating with $BOOTSTRAP_PYTHON."
        recreate_venv_with "$BOOTSTRAP_PYTHON"
    fi
fi

MISSING_IMPORTS="$(check_missing_imports)"
if [[ -n "$MISSING_IMPORTS" ]]; then
    echo "🔧 Missing modules: $MISSING_IMPORTS"
    install_missing_packages "$MISSING_IMPORTS"
fi

MISSING_IMPORTS="$(check_missing_imports)"
if [[ -n "$MISSING_IMPORTS" ]]; then
    echo "❌ Dependency bootstrap failed. Still missing: $MISSING_IMPORTS" >&2
    echo "   Python in use: $("$PYTHON" --version 2>&1)" >&2
    exit 1
fi

if ! command -v ffmpeg >/dev/null 2>&1; then
    echo "⚠️ warning: ffmpeg not found on PATH — video/audio processing will fail." >&2
fi

exec "$PYTHON" main.py "$@"
