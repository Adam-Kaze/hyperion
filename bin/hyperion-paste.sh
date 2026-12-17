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
    elif command -v wl-paste >/dev/null 2>&1; then
        DATA=$(wl-paste -n 2>/dev/null)
    elif command -v xclip >/dev/null 2>&1; then
        DATA=$(xclip -o -selection clipboard 2>/dev/null)
    fi
fi

if [ -n "$DATA" ]; then
    printf '%s' "$DATA" | tmux load-buffer -
    tmux send-keys -X cancel 2>/dev/null || true
    tmux paste-buffer -p
fi
