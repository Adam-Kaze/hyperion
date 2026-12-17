# === HYPERION SHELL MODULE ===
case ":$PATH:" in
    *":$HOME/.local/bin:"*) ;;
    *) export PATH="$HOME/.local/bin:$PATH" ;;
esac

if [ -f "$HOME/.config/hyperion/hyperion.env" ]; then
    set -a
    # shellcheck disable=SC1090
    source "$HOME/.config/hyperion/hyperion.env"
    set +a
fi

# Auto-launch persistent HUD or boot splash on interactive top-level shells
if [[ $- == *i* ]] && [ -z "${TMUX:-}" ] && [ -z "${CORAX_MODE:-}" ] && [ "${TERM_PROGRAM:-}" != "vscode" ] && [ -z "${VSCODE_IPC_HOOK_CLI:-}" ]; then
    if [ "${HYPERION_HUD_ENABLED:-1}" = "1" ] && command -v tmux >/dev/null 2>&1 && [ -x "$HOME/.local/bin/hyperion-launch.sh" ]; then
        "$HOME/.local/bin/hyperion-launch.sh" && exit
    elif [ "${HYPERION_BOOT_ENABLED:-1}" = "1" ] && [ -z "${_HYPERION_BOOTED:-}" ] && [ -x "$HOME/.local/bin/hyperion-boot.py" ]; then
        if [ -z "${SSH_TTY:-}" ] || [ "${HYPERION_BOOT_SSH:-0}" = "1" ]; then
            export _HYPERION_BOOTED=1
            python3 "$HOME/.local/bin/hyperion-boot.py"
        fi
    fi
fi

# Remove loud green background highlight on 777 directories (NTFS / WSL)
if command -v dircolors >/dev/null 2>&1; then
    eval "$(dircolors -b)"
fi
export LS_COLORS="$(printf '%s' "${LS_COLORS:-}" | sed -E 's/(ow|tw|st)=[^:]*//g; s/::*/:/g; s/:$//'):di=01;34:ow=01;34:tw=01;34:st=01;34:"

# Semantic CLI aliases with portable fallbacks
if command -v lsd >/dev/null 2>&1; then
    alias ls='lsd --group-directories-first'
    alias ll='lsd -lh --group-directories-first'
    alias la='lsd -lah --group-directories-first'
else
    alias ls='ls --color=auto --group-directories-first'
    alias ll='ls -lh --color=auto --group-directories-first'
    alias la='ls -lah --color=auto --group-directories-first'
fi
if command -v bat >/dev/null 2>&1; then
    alias cat='bat --paging=never --theme="OneHalfDark" --style=plain'
elif command -v batcat >/dev/null 2>&1; then
    alias cat='batcat --paging=never --theme="OneHalfDark" --style=plain'
fi

# Load Hyperion Workspaces (hws) engine
[ -f "$HOME/.config/hyperion/hws.sh" ] && source "$HOME/.config/hyperion/hws.sh"

# Pure-Bash 0ms prompt path resolver + Passive Active-HWS Directory Detector
_hyperion_pwd_hook() {
    # 1. Active HWS cloak mode while inside workspace root
    if [ "${HYPERION_WS_ENABLED:-1}" = "1" ] && [ -n "${HWS_ACTIVE_ROOT:-}" ]; then
        case "$PWD" in
            "$HWS_ACTIVE_ROOT")
                export HYPERION_DIR="${HWS_ACTIVE_MASK}"
                return
                ;;
            "$HWS_ACTIVE_ROOT"/*)
                export HYPERION_DIR="${HWS_ACTIVE_MASK}${PWD#"$HWS_ACTIVE_ROOT"}"
                return
                ;;
        esac
    fi

    # 2. Passive detector: single non-intrusive notice when cd-ing into a bound workspace
    if [ "${HYPERION_WS_ENABLED:-1}" = "1" ] && [ "${HYPERION_HWS_NOTIFY:-1}" = "1" ] && declare -F _hws_detect_path >/dev/null 2>&1; then
        local hit
        if hit=$(_hws_detect_path "$PWD"); then
            IFS='|' read -r _dn _dm _dp _de <<< "$hit"
            if [ "$_de" = "1" ] && [ "${HWS_ACTIVE_NAME:-}" != "$_dn" ] && [ "${_HWS_LAST_WARN_DIR:-}" != "$_dp" ]; then
                printf '\033[38;2;227;179;65m[hws]\033[0m Directory is bound to active workspace \033[1m'\''%s'\''\033[0m (\033[38;2;108;182;255m%s\033[0m) — run \033[1m%s\033[0m or \033[1mhws disable %s\033[0m.\n' \
                    "$_dn" "$_dm" "$_dn" "$_dn" >&2
                _HWS_LAST_WARN_DIR="$_dp"
            fi
        else
            _HWS_LAST_WARN_DIR=""
        fi
    fi

    # 3. Compact standard path formatting outside cloak mode
    local p="$PWD"
    if [ "$p" = "$HOME" ]; then
        export HYPERION_DIR="~"
    elif [[ "$p" == "$HOME"/* ]]; then
        local rel="${p#"$HOME/"}"
        IFS='/' read -ra parts <<< "$rel"
        if [ "${#parts[@]}" -le 2 ]; then
            export HYPERION_DIR="~/$rel"
        else
            export HYPERION_DIR="/${parts[-2]}/${parts[-1]}"
        fi
    else
        IFS='/' read -ra parts <<< "${p#/}"
        if [ "${#parts[@]}" -le 2 ]; then
            export HYPERION_DIR="$p"
        else
            export HYPERION_DIR="/${parts[-2]}/${parts[-1]}"
        fi
    fi
}

_hyperion_pwd_hook
starship_precmd_user_func="_hyperion_pwd_hook"

if [ "${CORAX_MODE:-0}" != "1" ] && command -v starship >/dev/null 2>&1; then
    eval "$(starship init bash)"
fi
