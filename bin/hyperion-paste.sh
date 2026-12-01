#!/usr/bin/env bash
if command -v powershell.exe >/dev/null 2>&1; then
    DATA=$(powershell.exe -NoProfile -Command '[Console]::OutputEncoding=[System.Text.Encoding]::UTF8; $t=Get-Clipboard -Raw; if($t){[Console]::Write($t)}' 2>/dev/null | tr -d '\r')
elif command -v wl-paste >/dev/null 2>&1; then
    DATA=$(wl-paste -n 2>/dev/null)
elif command -v xclip >/dev/null 2>&1; then
    DATA=$(xclip -o -selection clipboard 2>/dev/null)
fi
if [ -n "$DATA" ]; then
    printf '%s' "$DATA" | tmux load-buffer -
    tmux send-keys -X cancel 2>/dev/null || true
    tmux paste-buffer -p
fi
