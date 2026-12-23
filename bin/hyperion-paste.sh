#!/usr/bin/env bash
DATA=""
PS_BIN=""
if command -v win32yank.exe >/dev/null 2>&1; then
    DATA=$(win32yank.exe -o --lf 2>/dev/null)
else
    if command -v powershell.exe >/dev/null 2>&1; then
        PS_BIN="powershell.exe"
    elif [ -x "/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe" ]; then
        PS_BIN="/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe"
    fi

    if [ -n "$PS_BIN" ]; then
        DATA=$("$PS_BIN" -NoProfile -NonInteractive -Command '[Console]::OutputEncoding=[System.Text.Encoding]::UTF8; $t=Get-Clipboard -Raw; if($t){[Console]::Write($t)}' 2>/dev/null | tr -d '\r')
    else
        # Wayland/X11-aware native Linux clipboard read with graceful fallback chain
        if [ -n "${WAYLAND_DISPLAY:-}" ] && command -v wl-paste >/dev/null 2>&1; then
            DATA=$(wl-paste -n 2>/dev/null)
        fi
        if [ -z "$DATA" ] && [ -n "${DISPLAY:-}" ]; then
            if command -v xclip >/dev/null 2>&1; then
                DATA=$(xclip -o -selection clipboard 2>/dev/null)
            elif command -v xsel >/dev/null 2>&1; then
                DATA=$(xsel --clipboard --output 2>/dev/null)
            fi
        fi
        if [ -z "$DATA" ]; then
            if command -v wl-paste >/dev/null 2>&1; then
                DATA=$(wl-paste -n 2>/dev/null)
            elif command -v xclip >/dev/null 2>&1; then
                DATA=$(xclip -o -selection clipboard 2>/dev/null)
            elif command -v xsel >/dev/null 2>&1; then
                DATA=$(xsel --clipboard --output 2>/dev/null)
            fi
        fi
    fi
fi

if [ -n "$DATA" ]; then
    if [ -n "${TMUX:-}" ]; then
        TMUX_CMD=(tmux)
    else
        TMUX_CMD=(tmux -L "${HYPERION_TMUX_SOCKET:-hyperion}")
    fi
    printf '%s' "$DATA" | "${TMUX_CMD[@]}" load-buffer -
    "${TMUX_CMD[@]}" send-keys -X cancel 2>/dev/null || true
    "${TMUX_CMD[@]}" paste-buffer -p
fi
