#!/usr/bin/env bash

if [ -f "$HOME/.config/hyperion/hyperion.env" ]; then
    set -a
    # shellcheck disable=SC1090
    source "$HOME/.config/hyperion/hyperion.env"
    set +a
fi

if [ "${HYPERION_BOOT_ENABLED:-1}" = "1" ] && [ -x "$HOME/.local/bin/hyperion-boot.py" ]; then
    python3 "$HOME/.local/bin/hyperion-boot.py"
fi

if command -v clip.exe >/dev/null 2>&1; then
    COPY_CMD="clip.exe"
elif command -v wl-copy >/dev/null 2>&1; then
    COPY_CMD="wl-copy"
elif command -v xclip >/dev/null 2>&1; then
    COPY_CMD="xclip -in -selection clipboard"
else
    COPY_CMD="cat >/dev/null"
fi

SESSION="hyperion-$$"
COLS=$(tput cols 2>/dev/null || echo 150)
LINES=$(tput lines 2>/dev/null || echo 40)

MAIN_PANE=$(tmux new-session -d -P -F "#{pane_id}" -s "$SESSION" -x "$COLS" -y "$LINES")

tmux set-option -g default-terminal "tmux-256color"
tmux set-option -ga terminal-overrides ",xterm-256color:Tc,ms-terminal:Tc"
tmux set-option -t "$SESSION" status off
tmux set-option -t "$SESSION" history-limit 50000
tmux set-option -t "$SESSION" mouse on
tmux set-option -t "$SESSION" set-clipboard on
tmux set-option -t "$SESSION" pane-border-style "fg=#21262D"
tmux set-option -t "$SESSION" pane-active-border-style "fg=#30363D"

TOP_PANE=$(tmux split-window -t "$MAIN_PANE" -v -b -l 15 -P -F "#{pane_id}" "python3 $HOME/.local/bin/hyperion-top.py")
tmux set-option -p -t "$TOP_PANE" @is_hud 1

tmux select-pane -t "$MAIN_PANE"

tmux set-hook -t "$SESSION" pane-focus-in 'if-shell -F "#{==:#{@is_hud},1}" "select-pane -D"'
tmux unbind-key -T root MouseDrag1Border
tmux bind-key -T root MouseDown1Pane if-shell -t = -F "#{==:#{@is_hud},1}" "" "select-pane -t = ; send-keys -M"
tmux bind-key -T root MouseDrag1Pane if-shell -t = -F "#{==:#{@is_hud},1}" "copy-mode -t = -M" "if-shell -t = -F '#{||:#{pane_in_mode},#{mouse_any_flag}}' 'send-keys -M' 'select-pane -t = ; copy-mode -M'"
tmux bind-key -T root DoubleClick1Pane if-shell -t = -F "#{==:#{@is_hud},1}" "copy-mode -t = -H ; send-keys -t = -X select-word ; send-keys -t = -X copy-pipe-and-cancel '$COPY_CMD'" "select-pane -t = ; copy-mode -H ; send-keys -X select-word ; send-keys -X copy-pipe-and-cancel '$COPY_CMD'"
tmux bind-key -T copy-mode MouseDragEnd1Pane if-shell -t = -F "#{==:#{@is_hud},1}" "send-keys -t = -X copy-pipe-and-cancel '$COPY_CMD'" "send-keys -t = -X copy-pipe-no-clear '$COPY_CMD'"
tmux bind-key -T copy-mode-vi MouseDragEnd1Pane if-shell -t = -F "#{==:#{@is_hud},1}" "send-keys -t = -X copy-pipe-and-cancel '$COPY_CMD'" "send-keys -t = -X copy-pipe-no-clear '$COPY_CMD'"
tmux bind-key -T copy-mode C-c if-shell -F "#{selection_present}" "send-keys -X copy-pipe-and-cancel '$COPY_CMD'" "send-keys -X cancel"
tmux bind-key -T copy-mode-vi C-c if-shell -F "#{selection_present}" "send-keys -X copy-pipe-and-cancel '$COPY_CMD'" "send-keys -X cancel"
tmux bind-key -T copy-mode Enter if-shell -F "#{selection_present}" "send-keys -X copy-pipe-and-cancel '$COPY_CMD'" "send-keys -X cancel"
tmux bind-key -T copy-mode-vi Enter if-shell -F "#{selection_present}" "send-keys -X copy-pipe-and-cancel '$COPY_CMD'" "send-keys -X cancel"
tmux bind-key -T root WheelUpPane if-shell -t = -F "#{==:#{@is_hud},1}" "" "if-shell -F '#{||:#{pane_in_mode},#{mouse_any_flag}}' 'send-keys -M' 'copy-mode -e; send-keys -M'"
tmux bind-key -T root WheelDownPane if-shell -t = -F "#{==:#{@is_hud},1}" "" "send-keys -M"
tmux unbind-key -T root MouseDown3Pane
tmux bind-key -T root MouseDown3Pane if-shell -t = -F "#{==:#{@is_hud},1}" "" "run-shell -b '$HOME/.local/bin/hyperion-paste.sh'"
tmux bind-key -n M-z if-shell -F "#{==:#{@is_hud},1}" "select-pane -D ; resize-pane -Z" "resize-pane -Z"
tmux set-hook -t "$SESSION" pane-exited "run-shell 'if [ \$(tmux list-panes -s -t $SESSION -F \"#{?@is_hud,HUD,SHELL}\" | grep -c \"^SHELL\$\") -eq 0 ]; then tmux kill-session -t $SESSION; fi'"

exec tmux attach-session -t "$SESSION"
