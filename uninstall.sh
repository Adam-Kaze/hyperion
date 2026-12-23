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

# 1. Lock any mounted project vaults, clean Windows WSL handoff if invoked directly & remove binaries
if [ -n "${WSL_DISTRO_NAME:-}" ] && [ "${HYPERION_HANDOFF_CLEANED:-0}" != "1" ] && [ -x "$LOCAL_BIN/hyperion" ] && command -v python3 >/dev/null 2>&1; then
    python3 - "$LOCAL_BIN/hyperion" << 'PYEOF' >/dev/null 2>&1 || true
import importlib.machinery, importlib.util, sys
loader = importlib.machinery.SourceFileLoader("_hyp_un", sys.argv[1])
spec = importlib.util.spec_from_loader("_hyp_un", loader)
mod = importlib.util.module_from_spec(spec)
loader.exec_module(mod)
wp = mod._get_win_profile_paths()
if wp:
    mod.remove_windows_wsl_handoff(wp)
PYEOF
fi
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

# 2. Cleanly strip only Hyperion hooks from Bash, Zsh, and Fish (preserve everything else)
CLEANED_SHELLS=()
if command -v python3 >/dev/null 2>&1; then
    for rc_file in "$HOME/.bashrc" "$HOME/.zshrc"; do
        if [ -f "$rc_file" ]; then
            if python3 - "$rc_file" << 'PYEOF'
import sys
from pathlib import Path

p = Path(sys.argv[1])
orig = p.read_text(encoding="utf-8", errors="ignore")
lines = orig.splitlines()
out = []
i = 0
removed = False
while i < len(lines):
    s = lines[i].strip()
    if s in ("# >>> hyperion initialize >>>", "# >>> hyperion stealth gate >>>"):
        removed = True
        end_tag = "# <<< hyperion initialize <<<" if "initialize" in s else "# <<< hyperion stealth gate <<<"
        i += 1
        while i < len(lines) and lines[i].strip() != end_tag:
            i += 1
        if i < len(lines) and lines[i].strip() == end_tag:
            i += 1
        continue
    if s in ("# === HYPERION WORKSTATION ===", "# === HYPERION PERSISTENT HUD ==="):
        removed = True
        i += 1
        if i < len(lines) and (".config/hyperion/bashrc.sh" in lines[i] or ".config/hyperion/zshrc.sh" in lines[i]):
            i += 1
        continue
    out.append(lines[i])
    i += 1

if removed:
    while out and out[-1].strip() == "":
        out.pop()
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        if out:
            f.write("\n".join(out) + "\n")
    sys.exit(0)
sys.exit(1)
PYEOF
            then
                CLEANED_SHELLS+=("$(basename "$rc_file")")
            fi
        fi
    done
fi

FISH_CONF="$HOME/.config/fish/conf.d/hyperion.fish"
if [ -f "$FISH_CONF" ]; then
    rm -f "$FISH_CONF"
    CLEANED_SHELLS+=("fish/conf.d/hyperion.fish")
fi

if [ "${#CLEANED_SHELLS[@]}" -gt 0 ]; then
    printf '  %s✓%s Cleaned Hyperion hook(s): %s\n' "$C_GRN" "$C_RST" "${CLEANED_SHELLS[*]}"
fi

# 2b. Clean global root-owned hooks if running as root or passwordless sudo is active
if [ -d "/etc/hyperion" ] && { [ "$(id -u)" -eq 0 ] || sudo -n true >/dev/null 2>&1; }; then
    SUDO_CMD=()
    [ "$(id -u)" -ne 0 ] && SUDO_CMD=(sudo)
    "${SUDO_CMD[@]}" python3 - /etc/bash.bashrc /root/.bashrc << 'PYEOF' || true
import sys
from pathlib import Path
S, E = "# >>> hyperion global >>>", "# <<< hyperion global <<<"
for raw_p in sys.argv[1:]:
    p = Path(raw_p)
    if not p.is_file():
        continue
    lines = p.read_text(encoding="utf-8", errors="ignore").splitlines()
    out, i, changed = [], 0, False
    while i < len(lines):
        if lines[i].strip() == S:
            changed = True
            i += 1
            while i < len(lines) and lines[i].strip() != E:
                i += 1
            i += 1
            continue
        out.append(lines[i])
        i += 1
    if changed:
        while out and out[-1].strip() == "":
            out.pop()
        with open(p, "w", encoding="utf-8", newline="\n") as f:
            if out:
                f.write("\n".join(out) + "\n")
PYEOF
    "${SUDO_CMD[@]}" rm -rf /etc/hyperion /etc/profile.d/hyperion.sh \
        /usr/local/bin/hyperion /usr/local/bin/hyperion-boot.py /usr/local/bin/hyperion-gate \
        /usr/local/bin/hyperion-launch.sh /usr/local/bin/hyperion-paste.sh /usr/local/bin/hyperion-reload \
        /usr/local/bin/hyperion-top.py /usr/local/bin/hyperion-vault /usr/local/bin/tmux-clip || true
    printf '  %s✓%s Cleaned global /etc/hyperion & /root/.bashrc hooks\n' "$C_GRN" "$C_RST"
fi

# 3. Restore legacy v1.0.0 ~/.config/starship.toml ONLY if Hyperion previously overwrote it
if [ -f "$HOME/.config/starship.toml" ] && grep -q "HYPERION_PROMPT_USER" "$HOME/.config/starship.toml" 2>/dev/null; then
    LATEST_STARSHIP=""
    if [ -d "$CONF_DIR/backups" ]; then
        LATEST_STARSHIP=$(find "$CONF_DIR/backups" -maxdepth 2 -name "starship.toml" -type f 2>/dev/null | sort | tail -n 1 || true)
    fi
    if [ -n "$LATEST_STARSHIP" ] && [ -f "$LATEST_STARSHIP" ]; then
        cp "$LATEST_STARSHIP" "$HOME/.config/starship.toml"
        printf '  %s✓%s Restored previous ~/.config/starship.toml from backup\n' "$C_GRN" "$C_RST"
    fi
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

SHELL_BASENAME=$(basename "${SHELL:-bash}")
printf '\n  %sHyperion uninstalled.%s Open a new terminal or run: %sexec %s%s\n\n' \
    "$C_GRN" "$C_RST" "$C_WHT" "$SHELL_BASENAME" "$C_RST"
