#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if [[ "${1:-}" == "--uninstall" ]]; then
    shift
    exec bash "$SCRIPT_DIR/uninstall.sh" "$@"
fi

# Bootstrap python3 first if missing on minimal Linux images
if ! command -v python3 >/dev/null 2>&1; then
    echo "[HYPERION] Python 3 is required for the installer. Installing python3..."
    if command -v apt-get >/dev/null 2>&1; then
        sudo apt-get update -qq && sudo apt-get install -y python3
    elif command -v pacman >/dev/null 2>&1; then
        sudo pacman -S --needed --noconfirm python
    elif command -v dnf >/dev/null 2>&1; then
        sudo dnf install -y python3
    elif command -v zypper >/dev/null 2>&1; then
        sudo zypper install -y python3
    elif command -v apk >/dev/null 2>&1; then
        sudo apk add --no-cache python3
    elif command -v xbps-install >/dev/null 2>&1; then
        sudo xbps-install -y python3
    else
        echo "[ERROR] Please install python3 first, then re-run ./install.sh"
        exit 1
    fi
fi

set +e
python3 "$SCRIPT_DIR/bin/hyperion-installer.py" --repo-dir "$SCRIPT_DIR" "$@"
RC=$?
set -e

if [ "$RC" -eq 42 ]; then
    export PATH="$HOME/.local/bin:$PATH"
    if [ -x "$HOME/.local/bin/hyperion-launch.sh" ]; then
        exec "$HOME/.local/bin/hyperion-launch.sh"
    fi
    exit 0
fi

exit "$RC"
