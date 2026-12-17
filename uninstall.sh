#!/usr/bin/env bash
set -euo pipefail

PURGE=0
YES=0
for arg in "$@"; do
    case "$arg" in
        --purge) PURGE=1 ;;
        -y|--yes) YES=1 ;;
        -h|--help)
            echo "Usage: uninstall.sh [--purge] [-y|--yes]"
            echo "  --purge   Also delete ~/.config/hyperion (including workspaces.conf & backups)"
            echo "  -y, --yes Skip confirmation prompts"
            exit 0
            ;;
    esac
done

C_DIM=$'\033[38;2;110;118;129m'
C_WHT=$'\033[1;38;2;240;246;252m'
C_GRN=$'\033[38;2;86;211;100m'
C_AMB=$'\033[38;2;227;179;65m'
C_RST=$'\033[0m'

CONF_DIR="$HOME/.config/hyperion"
LOCAL_BIN="$HOME/.local/bin"

printf '\n%sHYPERION%s %sUninstaller%s\n' "$C_WHT" "$C_RST" "$C_DIM" "$C_RST"

if [ "$YES" -eq 0 ] && [ -t 0 ]; then
    read -rp "  Remove Hyperion binaries and shell hooks? [y/N]: " ans
    case "${ans,,}" in
        y|yes) ;;
        *)
            printf '  %sCancelled.%s\n\n' "$C_DIM" "$C_RST"
            exit 0
            ;;
    esac
fi

# 1. Lock any mounted project vaults & remove installed binaries
if [ -x "$LOCAL_BIN/hyperion-vault" ]; then
    "$LOCAL_BIN/hyperion-vault" lock-all --lazy --quiet || true
    "$LOCAL_BIN/hyperion-vault" core-lock >/dev/null 2>&1 || true
fi
rm -f \
    "$LOCAL_BIN/hyperion" \
    "$LOCAL_BIN/hyperion-boot.py" \
    "$LOCAL_BIN/hyperion-gate" \
    "$LOCAL_BIN/hyperion-launch.sh" \
    "$LOCAL_BIN/hyperion-paste.sh" \
    "$LOCAL_BIN/hyperion-reload" \
    "$LOCAL_BIN/hyperion-top.py" \
    "$LOCAL_BIN/hyperion-vault" \
    "$LOCAL_BIN/tmux-clip"
printf '  %s✓%s Removed binaries from ~/.local/bin\n' "$C_GRN" "$C_RST"

# 2. Cleanly strip only Hyperion block from ~/.bashrc (preserve everything else)
if [ -f "$HOME/.bashrc" ] && command -v python3 >/dev/null 2>&1; then
    python3 - "$HOME/.bashrc" << 'PYEOF'
import sys
from pathlib import Path

p = Path(sys.argv[1])
lines = p.read_text(encoding="utf-8", errors="ignore").splitlines()
out = []
i = 0
while i < len(lines):
    s = lines[i].strip()
    if s in ("# >>> hyperion initialize >>>", "# >>> hyperion stealth gate >>>"):
        end_tag = "# <<< hyperion initialize <<<" if "initialize" in s else "# <<< hyperion stealth gate <<<"
        i += 1
        while i < len(lines) and lines[i].strip() != end_tag:
            i += 1
        if i < len(lines) and lines[i].strip() == end_tag:
            i += 1
        continue
    if s in ("# === HYPERION WORKSTATION ===", "# === HYPERION PERSISTENT HUD ==="):
        i += 1
        if i < len(lines) and ".config/hyperion/bashrc.sh" in lines[i]:
            i += 1
        continue
    out.append(lines[i])
    i += 1

while out and out[-1].strip() == "":
    out.pop()
with open(p, "w", encoding="utf-8", newline="\n") as f:
    if out:
        f.write("\n".join(out) + "\n")
PYEOF
    printf '  %s✓%s Cleaned Hyperion hook from ~/.bashrc\n' "$C_GRN" "$C_RST"
fi

# 3. Restore latest starship.toml backup if available
LATEST_STARSHIP=""
if [ -d "$CONF_DIR/backups" ]; then
    LATEST_STARSHIP=$(find "$CONF_DIR/backups" -maxdepth 2 -name "starship.toml" -type f 2>/dev/null | sort | tail -n 1 || true)
fi
if [ -n "$LATEST_STARSHIP" ] && [ -f "$LATEST_STARSHIP" ]; then
    cp "$LATEST_STARSHIP" "$HOME/.config/starship.toml"
    printf '  %s✓%s Restored previous ~/.config/starship.toml from backup\n' "$C_GRN" "$C_RST"
fi

# 4. Handle config directory (~/.config/hyperion)
if [ -d "$CONF_DIR" ]; then
    if [ "$PURGE" -eq 0 ] && [ "$YES" -eq 0 ] && [ -t 0 ]; then
        read -rp "  Also remove ~/.config/hyperion (including workspaces.conf & backups)? [y/N]: " pans
        case "${pans,,}" in
            y|yes) PURGE=1 ;;
        esac
    fi
    if [ "$PURGE" -eq 1 ]; then
        rm -rf "$CONF_DIR"
        printf '  %s✓%s Purged ~/.config/hyperion\n' "$C_GRN" "$C_RST"
    else
        printf '  %s!%s Preserved ~/.config/hyperion (pass --purge to remove configs & backups)\n' "$C_AMB" "$C_RST"
    fi
fi

printf '\n  %sHyperion uninstalled.%s Open a new terminal or run: %sexec bash%s\n\n' \
    "$C_GRN" "$C_RST" "$C_WHT" "$C_RST"
