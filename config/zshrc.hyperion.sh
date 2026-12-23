# === HYPERION SHELL MODULE (ZSH) ===
case ":$PATH:" in
    *":$HOME/.local/bin:"*) ;;
    *) export PATH="$HOME/.local/bin:$PATH" ;;
esac

if [ -f "$HOME/.config/hyperion/hyperion.env" ]; then
    set -a
    source "$HOME/.config/hyperion/hyperion.env"
    set +a
fi

if [ -n "${HYPERION_CORE_MOUNT:-}" ] && [ -f "$HYPERION_CORE_MOUNT/hyperion.env" ]; then
    set -a
    source "$HYPERION_CORE_MOUNT/hyperion.env"
    set +a
fi

# Stealth mode: invoke cryptographic AUTH GATE directly on operator login, or exit into 0ms vanilla Zsh
if [ "${HYPERION_STEALTH:-0}" = "1" ] && [ "${HYPERION_STEALTH_BYPASS:-0}" != "1" ] && [ "${HYPERION_AUTH_SESSION:-0}" != "1" ]; then
    if [ "${HYPERION_STEALTH_GATE_ON_LOGIN:-0}" = "1" ] && [[ -o interactive ]] && [ -t 0 ] && [ -t 1 ] && [ -z "${TMUX:-}" ] && [ "${TERM_PROGRAM:-}" != "vscode" ] && [ -z "${VSCODE_IPC_HOOK_CLI:-}" ] && [ -x "$HOME/.local/bin/hyperion-gate" ]; then
        "$HOME/.local/bin/hyperion-gate" --operator --strict
        exit $?
    fi
    return 0
fi

# Isolate Hyperion's Starship theme so distro configs (~/.config/starship.toml) are never overwritten
if [ -f "$HOME/.config/hyperion/starship.toml" ]; then
    export STARSHIP_CONFIG="$HOME/.config/hyperion/starship.toml"
fi
export STARSHIP_LOG="${STARSHIP_LOG:-error}"

_hyperion_sync_identity() {
    local _u="" _h="" _k _v _env_src="$HOME/.config/hyperion/hyperion.env"
    [ -n "${HYPERION_CORE_MOUNT:-}" ] && [ -f "$HYPERION_CORE_MOUNT/hyperion.env" ] && _env_src="$HYPERION_CORE_MOUNT/hyperion.env"
    if [ -f "$_env_src" ]; then
        while IFS='=' read -r _k _v || [ -n "$_k" ]; do
            case "$_k" in
                HYPERION_USER)
                    _v="${_v#\"}"; _v="${_v%\"}"
                    _v="${_v#\'}"; _v="${_v%\'}"
                    _u="$_v"
                    ;;
                HYPERION_HOST)
                    _v="${_v#\"}"; _v="${_v%\"}"
                    _v="${_v#\'}"; _v="${_v%\'}"
                    _h="$_v"
                    ;;
            esac
        done < "$_env_src"
    fi
    export HYPERION_USER="$_u"
    export HYPERION_HOST="$_h"
    export HYPERION_PROMPT_USER="${_u:-${USER:-$(id -un 2>/dev/null || echo user)}}"
    export HYPERION_PROMPT_HOST="${_h:-${HOST:-$(hostname 2>/dev/null || echo localhost)}}"
}

_hyperion_sync_identity

hyperion() {
    local _bin="$HOME/.local/bin/hyperion"
    if [ -x "$_bin" ]; then
        "$_bin" "$@"
    else
        command hyperion "$@"
    fi
    local _rc=$?
    if [ "$_rc" -eq 0 ]; then
        case "${1:-}" in
            user|host|config|update|upgrade)
                _hyperion_sync_identity
                ;;
        esac
    fi
    return "$_rc"
}

# Auto-launch persistent HUD or boot splash on interactive top-level shells
if [[ -o interactive ]] && [ -z "${TMUX:-}" ] && [ -z "${CORAX_MODE:-}" ] && [ "${TERM_PROGRAM:-}" != "vscode" ] && [ -z "${VSCODE_IPC_HOOK_CLI:-}" ]; then
    if [ "${HYPERION_HUD_ENABLED:-1}" = "1" ] && command -v tmux >/dev/null 2>&1 && [ -x "$HOME/.local/bin/hyperion-launch.sh" ]; then
        "$HOME/.local/bin/hyperion-launch.sh" && exit
    elif [ "${HYPERION_BOOT_ENABLED:-1}" = "1" ] && [ -z "${_HYPERION_BOOTED:-}" ] && [ -x "$HOME/.local/bin/hyperion-boot.py" ]; then
        if [ -z "${SSH_TTY:-}" ] || [ "${HYPERION_BOOT_SSH:-0}" = "1" ]; then
            export _HYPERION_BOOTED=1
            python3 "$HOME/.local/bin/hyperion-boot.py"
        fi
    fi
fi

# Track session ID for per-session project vault auto-lock on exit (non-tmux shells)
if [ -z "${HYPERION_SESSION_ID:-}" ]; then
    export HYPERION_SESSION_ID="shell-$$"
fi
if [ -z "${TMUX:-}" ] && [ -x "$HOME/.local/bin/hyperion-vault" ]; then
    _hyperion_zshexit() {
        "$HOME/.local/bin/hyperion-vault" session-cleanup "$HYPERION_SESSION_ID" >/dev/null 2>&1 || true
    }
    autoload -Uz add-zsh-hook 2>/dev/null && add-zsh-hook zshexit _hyperion_zshexit
fi

if command -v dircolors >/dev/null 2>&1; then
    eval "$(dircolors -b)"
fi
export LS_COLORS="$(printf '%s' "${LS_COLORS:-}" | sed -E 's/(ow|tw|st)=[^:]*//g; s/::*/:/g; s/:$//'):di=01;34:ow=01;34:tw=01;34:st=01;34:"

# Semantic CLI aliases with portable fallbacks (CachyOS/Arch eza -> lsd -> GNU ls -> POSIX ls)
if command -v eza >/dev/null 2>&1; then
    alias ls='eza --icons=auto --group-directories-first'
    alias ll='eza -lh --icons=auto --group-directories-first'
    alias la='eza -lah --icons=auto --group-directories-first'
elif command -v lsd >/dev/null 2>&1; then
    alias ls='lsd --group-directories-first'
    alias ll='lsd -lh --group-directories-first'
    alias la='lsd -lah --group-directories-first'
elif ls --color=auto --group-directories-first /dev/null >/dev/null 2>&1; then
    alias ls='ls --color=auto --group-directories-first'
    alias ll='ls -lh --color=auto --group-directories-first'
    alias la='ls -lah --color=auto --group-directories-first'
else
    alias ls='ls --color=auto'
    alias ll='ls -lh --color=auto'
    alias la='ls -lah --color=auto'
fi
if command -v bat >/dev/null 2>&1; then
    alias cat='bat --paging=never --theme="OneHalfDark" --style=plain'
elif command -v batcat >/dev/null 2>&1; then
    alias cat='batcat --paging=never --theme="OneHalfDark" --style=plain'
fi

# Load Hyperion Workspaces (hws) engine
[ -f "$HOME/.config/hyperion/hws.sh" ] && source "$HOME/.config/hyperion/hws.sh"

# Pure-Zsh 0ms prompt path resolver + Passive Active-HWS Directory Detector
_hyperion_pwd_hook() {
    local _cache_key="${PWD}|${HWS_ACTIVE_ROOT:-}|${HWS_ACTIVE_MASK:-}|${HYPERION_WS_ENABLED:-1}"
    if [ "${_HYPERION_LAST_KEY:-}" = "$_cache_key" ] && [ -n "${HYPERION_DIR:-}" ]; then
        return
    fi
    _HYPERION_LAST_KEY="$_cache_key"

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

    if [ "${HYPERION_WS_ENABLED:-1}" = "1" ] && [ "${HYPERION_HWS_NOTIFY:-1}" = "1" ] && typeset -f _hws_detect_path >/dev/null 2>&1; then
        local hit
        if hit=$(_hws_detect_path "$PWD"); then
            IFS='|' read -r _dn _dm _dp _de _dt _dc <<< "$hit"
            if [ "$_de" = "1" ] && [ "${HWS_ACTIVE_NAME:-}" != "$_dn" ] && [ "${_HWS_LAST_WARN_DIR:-}" != "$_dp" ]; then
                printf '\033[38;2;227;179;65m[hws]\033[0m Directory is bound to active workspace \033[1m'\''%s'\''\033[0m (\033[38;2;108;182;255m%s\033[0m) — run \033[1m%s\033[0m or \033[1mhws disable %s\033[0m.\n' \
                    "$_dn" "$_dm" "$_dn" "$_dn" >&2
                _HWS_LAST_WARN_DIR="$_dp"
            fi
        else
            _HWS_LAST_WARN_DIR=""
        fi
    fi

    local p="$PWD"
    local -a parts
    if [ "$p" = "$HOME" ]; then
        export HYPERION_DIR="~"
    elif [[ "$p" == "$HOME"/* ]]; then
        local rel="${p#"$HOME/"}"
        parts=("${(@s:/:)rel}")
        if [ "${#parts[@]}" -le 2 ]; then
            export HYPERION_DIR="~/$rel"
        else
            export HYPERION_DIR="/${parts[-2]}/${parts[-1]}"
        fi
    else
        local stripped="${p#/}"
        parts=("${(@s:/:)stripped}")
        if [ "${#parts[@]}" -le 2 ]; then
            export HYPERION_DIR="$p"
        else
            export HYPERION_DIR="/${parts[-2]}/${parts[-1]}"
        fi
    fi
}

_hyperion_pwd_hook
autoload -Uz add-zsh-hook 2>/dev/null && add-zsh-hook precmd _hyperion_pwd_hook

if [ "${CORAX_MODE:-0}" != "1" ] && command -v starship >/dev/null 2>&1; then
    eval "$(starship init zsh)"
fi
