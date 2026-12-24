#!/usr/bin/env bash
set -u

# Resolve runtime directories (per-user first, root-owned system fallback for `wsl -u root` & multi-user)
if [ -x "$HOME/.local/bin/hyperion-top.py" ] || [ -f "$HOME/.local/bin/hyperion-top.py" ]; then
    HYPERION_BIN_DIR="$HOME/.local/bin"
elif [ -f "/usr/local/bin/hyperion-top.py" ]; then
    HYPERION_BIN_DIR="/usr/local/bin"
else
    HYPERION_BIN_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
fi

if [ -f "$HOME/.config/hyperion/hyperion.env" ]; then
    HYPERION_CONF_DIR="$HOME/.config/hyperion"
elif [ -f "/etc/hyperion/hyperion.env" ]; then
    HYPERION_CONF_DIR="/etc/hyperion"
else
    HYPERION_CONF_DIR="$HOME/.config/hyperion"
fi

if [ -f "$HYPERION_CONF_DIR/hyperion.env" ]; then
    set -a
    # shellcheck disable=SC1090
    source "$HYPERION_CONF_DIR/hyperion.env"
    set +a
fi

if [ -n "${HYPERION_CORE_MOUNT:-}" ] && [ -f "$HYPERION_CORE_MOUNT/hyperion.env" ]; then
    set -a
    # shellcheck disable=SC1090
    source "$HYPERION_CORE_MOUNT/hyperion.env"
    set +a
fi

# Avoid landing in slow Windows NTFS system/profile root (e.g. /mnt/c/Windows/System32) inherited from PowerShell
_cwd_low=$(printf '%s' "$PWD" | tr '[:upper:]' '[:lower:]')
if [[ "$_cwd_low" =~ ^/mnt/[a-z]/windows(/.*)?$ ]] || [[ "$_cwd_low" =~ ^/mnt/[a-z]/users(/[^/]+)?/?$ ]]; then
    cd "$HOME" 2>/dev/null || true
fi

SESSION="hyperion-$$"
export HYPERION_SESSION_ID="$SESSION"

# Session-scoped live Windows Terminal background (same tab, zero leak when idle, multi-tab refcounted)
_HYPERION_WT_BG_ACTIVE=0
_hyperion_cleanup_wt_bg() {
    if [ "$_HYPERION_WT_BG_ACTIVE" -eq 1 ] && [ -x "$HYPERION_BIN_DIR/hyperion" ]; then
        _HYPERION_WT_BG_ACTIVE=0
        "$HYPERION_BIN_DIR/hyperion" _wt-bg off "$SESSION" >/dev/null 2>&1 || true
    fi
}

if [ -n "${WSL_DISTRO_NAME:-}${WSL_INTEROP:-}" ] && [ -x "$HYPERION_BIN_DIR/hyperion" ]; then
    "$HYPERION_BIN_DIR/hyperion" _wt-bg on "$SESSION" "$$" >/dev/null 2>&1 || true
    _HYPERION_WT_BG_ACTIVE=1
    trap '_hyperion_cleanup_wt_bg' EXIT HUP TERM
fi

# Clear parent PowerShell/CMD residue cleanly before rendering boot splash in the same tab
if [ -t 1 ]; then
    printf '\033[2J\033[H'
fi

# Auto-skip heavy 60 FPS boot splash on headless SSH unless explicitly forced
if [ "${HYPERION_BOOT_ENABLED:-1}" = "1" ] && [ -x "$HYPERION_BIN_DIR/hyperion-boot.py" ]; then
    if [ -z "${SSH_TTY:-}" ] || [ "${HYPERION_BOOT_SSH:-0}" = "1" ]; then
        python3 "$HYPERION_BIN_DIR/hyperion-boot.py"
    fi
fi

if command -v clip.exe >/dev/null 2>&1 || [ -x "/mnt/c/Windows/System32/clip.exe" ]; then
    if [ -x "$HYPERION_BIN_DIR/tmux-clip" ]; then
        COPY_CMD="$HYPERION_BIN_DIR/tmux-clip"
    elif [ -x "/usr/local/bin/tmux-clip" ]; then
        COPY_CMD="/usr/local/bin/tmux-clip"
    elif command -v clip.exe >/dev/null 2>&1; then
        COPY_CMD="clip.exe"
    else
        COPY_CMD="/mnt/c/Windows/System32/clip.exe"
    fi
elif [ -n "${WAYLAND_DISPLAY:-}" ] && command -v wl-copy >/dev/null 2>&1; then
    COPY_CMD="wl-copy"
elif [ -n "${DISPLAY:-}" ] && command -v xclip >/dev/null 2>&1; then
    COPY_CMD="xclip -in -selection clipboard"
elif [ -n "${DISPLAY:-}" ] && command -v xsel >/dev/null 2>&1; then
    COPY_CMD="xsel --clipboard --input"
elif command -v wl-copy >/dev/null 2>&1; then
    COPY_CMD="wl-copy"
elif command -v xclip >/dev/null 2>&1; then
    COPY_CMD="xclip -in -selection clipboard"
elif command -v xsel >/dev/null 2>&1; then
    COPY_CMD="xsel --clipboard --input"
else
    COPY_CMD="cat >/dev/null"
fi

# Dedicated tmux server socket keeps Hyperion keybindings isolated from personal tmux sessions
TMUX_SOCK="${HYPERION_TMUX_SOCKET:-hyperion}"
TMUX_BIN=(tmux -L "$TMUX_SOCK")

COLS=$(tput cols 2>/dev/null || echo 150)
LINES=$(tput lines 2>/dev/null || echo 40)

SHELL_CMD="${SHELL:-/bin/bash}"
NEW_SESS_ENV=(-e "HYPERION_SESSION_ID=$SESSION" -e "PATH=$HOME/.local/bin:/usr/local/bin:$PATH")
[ -n "${HYPERION_AUTH_SESSION:-}" ] && NEW_SESS_ENV+=(-e "HYPERION_AUTH_SESSION=$HYPERION_AUTH_SESSION")
[ -n "${HYPERION_STEALTH_BYPASS:-}" ] && NEW_SESS_ENV+=(-e "HYPERION_STEALTH_BYPASS=$HYPERION_STEALTH_BYPASS")
[ -n "${HYPERION_CORE_MOUNT:-}" ] && NEW_SESS_ENV+=(-e "HYPERION_CORE_MOUNT=$HYPERION_CORE_MOUNT")
[ -n "${WT_PROFILE_ID:-}" ] && NEW_SESS_ENV+=(-e "WT_PROFILE_ID=$WT_PROFILE_ID")
[ -n "${WT_SESSION:-}" ] && NEW_SESS_ENV+=(-e "WT_SESSION=$WT_SESSION")
MAIN_PANE=$("${TMUX_BIN[@]}" new-session -d -P -F "#{pane_id}" -s "$SESSION" -x "$COLS" -y "$LINES" "${NEW_SESS_ENV[@]}" "$SHELL_CMD")

"${TMUX_BIN[@]}" set-option -g default-terminal "tmux-256color"
"${TMUX_BIN[@]}" set-option -ga terminal-overrides ",*:Tc,xterm-256color:Tc,ms-terminal:Tc"
"${TMUX_BIN[@]}" set-option -as terminal-features ",*:RGB" 2>/dev/null || true
"${TMUX_BIN[@]}" set-option -sg escape-time 10
"${TMUX_BIN[@]}" set-option -t "$SESSION" default-command "$SHELL_CMD"
"${TMUX_BIN[@]}" set-environment -t "$SESSION" HYPERION_SESSION_ID "$SESSION"
if [ -n "${HYPERION_AUTH_SESSION:-}" ]; then
    "${TMUX_BIN[@]}" set-environment -t "$SESSION" HYPERION_AUTH_SESSION "$HYPERION_AUTH_SESSION"
fi
if [ -n "${HYPERION_STEALTH_BYPASS:-}" ]; then
    "${TMUX_BIN[@]}" set-environment -t "$SESSION" HYPERION_STEALTH_BYPASS "$HYPERION_STEALTH_BYPASS"
fi
if [ -n "${HYPERION_CORE_MOUNT:-}" ]; then
    "${TMUX_BIN[@]}" set-environment -t "$SESSION" HYPERION_CORE_MOUNT "$HYPERION_CORE_MOUNT"
fi
if [ -n "${WT_PROFILE_ID:-}" ]; then
    "${TMUX_BIN[@]}" set-environment -t "$SESSION" WT_PROFILE_ID "$WT_PROFILE_ID"
fi
if [ -n "${WT_SESSION:-}" ]; then
    "${TMUX_BIN[@]}" set-environment -t "$SESSION" WT_SESSION "$WT_SESSION"
fi
"${TMUX_BIN[@]}" set-option -t "$SESSION" status off
"${TMUX_BIN[@]}" set-option -t "$SESSION" history-limit 50000
"${TMUX_BIN[@]}" set-option -t "$SESSION" mouse on
"${TMUX_BIN[@]}" set-option -t "$SESSION" set-clipboard on
"${TMUX_BIN[@]}" set-option -t "$SESSION" pane-border-style "fg=#21262D"
"${TMUX_BIN[@]}" set-option -t "$SESSION" pane-active-border-style "fg=#30363D"

HUD_CMD="sh -c 'set -a; [ -f \"$HYPERION_CONF_DIR/hyperion.env\" ] && . \"$HYPERION_CONF_DIR/hyperion.env\"; [ -n \"\${HYPERION_CORE_MOUNT:-}\" ] && [ -f \"\$HYPERION_CORE_MOUNT/hyperion.env\" ] && . \"\$HYPERION_CORE_MOUNT/hyperion.env\"; set +a; exec python3 \"$HYPERION_BIN_DIR/hyperion-top.py\"'"
TOP_PANE=$("${TMUX_BIN[@]}" split-window -t "$MAIN_PANE" -v -b -l 15 -P -F "#{pane_id}" "$HUD_CMD")
"${TMUX_BIN[@]}" set-option -p -t "$TOP_PANE" @is_hud 1

"${TMUX_BIN[@]}" select-pane -t "$MAIN_PANE"

"${TMUX_BIN[@]}" set-hook -t "$SESSION" pane-focus-in 'if-shell -F "#{==:#{@is_hud},1}" "select-pane -D"'
"${TMUX_BIN[@]}" unbind-key -T root MouseDrag1Border
"${TMUX_BIN[@]}" bind-key -T root MouseDown1Pane if-shell -t = -F "#{==:#{@is_hud},1}" "" "select-pane -t = ; send-keys -M"
"${TMUX_BIN[@]}" bind-key -T root MouseDrag1Pane if-shell -t = -F "#{==:#{@is_hud},1}" "copy-mode -t = -M" "if-shell -t = -F '#{||:#{pane_in_mode},#{mouse_any_flag}}' 'send-keys -M' 'select-pane -t = ; copy-mode -M'"
"${TMUX_BIN[@]}" bind-key -T root DoubleClick1Pane if-shell -t = -F "#{==:#{@is_hud},1}" "copy-mode -t = -H ; send-keys -t = -X select-word ; send-keys -t = -X copy-pipe-and-cancel '$COPY_CMD'" "select-pane -t = ; copy-mode -H ; send-keys -X select-word ; send-keys -X copy-pipe-and-cancel '$COPY_CMD'"
"${TMUX_BIN[@]}" bind-key -T copy-mode MouseDragEnd1Pane if-shell -t = -F "#{==:#{@is_hud},1}" "send-keys -t = -X copy-pipe-and-cancel '$COPY_CMD'" ""
"${TMUX_BIN[@]}" bind-key -T copy-mode-vi MouseDragEnd1Pane if-shell -t = -F "#{==:#{@is_hud},1}" "send-keys -t = -X copy-pipe-and-cancel '$COPY_CMD'" ""
"${TMUX_BIN[@]}" bind-key -T copy-mode C-c if-shell -F "#{selection_present}" "send-keys -X copy-pipe-and-cancel '$COPY_CMD'" "send-keys -X cancel"
"${TMUX_BIN[@]}" bind-key -T copy-mode-vi C-c if-shell -F "#{selection_present}" "send-keys -X copy-pipe-and-cancel '$COPY_CMD'" "send-keys -X cancel"
"${TMUX_BIN[@]}" bind-key -T copy-mode Enter if-shell -F "#{selection_present}" "send-keys -X copy-pipe-and-cancel '$COPY_CMD'" "send-keys -X cancel"
"${TMUX_BIN[@]}" bind-key -T copy-mode-vi Enter if-shell -F "#{selection_present}" "send-keys -X copy-pipe-and-cancel '$COPY_CMD'" "send-keys -X cancel"
"${TMUX_BIN[@]}" bind-key -T root WheelUpPane if-shell -t = -F "#{==:#{@is_hud},1}" "" "if-shell -F '#{||:#{pane_in_mode},#{mouse_any_flag}}' 'send-keys -M' 'copy-mode -e; send-keys -M'"
"${TMUX_BIN[@]}" bind-key -T root WheelDownPane if-shell -t = -F "#{==:#{@is_hud},1}" "" "send-keys -M"
"${TMUX_BIN[@]}" unbind-key -T root MouseDown3Pane
"${TMUX_BIN[@]}" bind-key -T root MouseDown3Pane if-shell -t = -F "#{==:#{@is_hud},1}" "" "run-shell -b '$HYPERION_BIN_DIR/hyperion-paste.sh'"
"${TMUX_BIN[@]}" bind-key -n M-z if-shell -F "#{==:#{@is_hud},1}" "select-pane -D ; resize-pane -Z" "resize-pane -Z"
"${TMUX_BIN[@]}" set-hook -t "$SESSION" pane-exited "run-shell 'if [ \$(tmux -L $TMUX_SOCK list-panes -s -t $SESSION -F \"#{?@is_hud,HUD,SHELL}\" | grep -c \"^SHELL\$\") -eq 0 ]; then [ -x \"$HYPERION_BIN_DIR/hyperion-vault\" ] && \"$HYPERION_BIN_DIR/hyperion-vault\" session-cleanup $SESSION >/dev/null 2>&1 || true; tmux -L $TMUX_SOCK kill-session -t $SESSION; fi'"

"${TMUX_BIN[@]}" attach-session -t "$SESSION"
RC=$?
_hyperion_cleanup_wt_bg
# Wipe boot splash residue, [exited] notice & scrollback so parent shell returns spotless
printf '\033[?1049l\033[3J\033[2J\033[H\033[0m\033[?25h\033]0;\007'
exit "$RC"
