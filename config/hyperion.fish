# === HYPERION SHELL MODULE (FISH — CachyOS / Arch / Native Fish) ===
if not contains "$HOME/.local/bin" $PATH
    set -gx PATH "$HOME/.local/bin" $PATH
end

function _hyperion_load_env_file
    set -l f $argv[1]
    if test -z "$f"; or not test -f "$f"
        return
    end
    while read -l line
        set -l trimmed (string trim -- "$line")
        if test -z "$trimmed"; or string match -qr '^#' -- "$trimmed"
            continue
        end
        set -l kv (string split -m 1 '=' -- "$trimmed")
        if test (count $kv) -eq 2
            set -l k (string trim -- "$kv[1]")
            set -l v (string trim -- "$kv[2]")
            set v (string replace -r '^"(.*)"$' '$1' -- "$v")
            set v (string replace -r "^'(.*)'\$" '$1' -- "$v")
            if string match -qr '^[A-Za-z_][A-Za-z0-9_]*$' -- "$k"
                set -gx $k "$v"
            end
        end
    end < "$f"
end

_hyperion_load_env_file "$HOME/.config/hyperion/hyperion.env"
if set -q HYPERION_CORE_MOUNT; and test -n "$HYPERION_CORE_MOUNT"
    _hyperion_load_env_file "$HYPERION_CORE_MOUNT/hyperion.env"
end

# Stealth mode: invoke cryptographic AUTH GATE directly on operator login, or exit into 0ms vanilla Fish
if test "$HYPERION_STEALTH" = "1"; and test "$HYPERION_STEALTH_BYPASS" != "1"; and test "$HYPERION_AUTH_SESSION" != "1"
    if test "$HYPERION_STEALTH_GATE_ON_LOGIN" = "1"; and status is-interactive; and not set -q TMUX; and test "$TERM_PROGRAM" != "vscode"; and not set -q VSCODE_IPC_HOOK_CLI; and test -x "$HOME/.local/bin/hyperion-gate"
        "$HOME/.local/bin/hyperion-gate" --operator --strict
        exit $status
    end
    return 0
end

# Isolate Hyperion's Starship theme so distro configs (~/.config/starship.toml) are never overwritten
if test -f "$HOME/.config/hyperion/starship.toml"
    set -gx STARSHIP_CONFIG "$HOME/.config/hyperion/starship.toml"
end
if not set -q STARSHIP_LOG
    set -gx STARSHIP_LOG error
end

function _hyperion_sync_identity
    set -gx HYPERION_USER ""
    set -gx HYPERION_HOST ""
    _hyperion_load_env_file "$HOME/.config/hyperion/hyperion.env"
    if set -q HYPERION_CORE_MOUNT; and test -n "$HYPERION_CORE_MOUNT"
        _hyperion_load_env_file "$HYPERION_CORE_MOUNT/hyperion.env"
    end
    if test -n "$HYPERION_USER"
        set -gx HYPERION_PROMPT_USER "$HYPERION_USER"
    else if test -n "$USER"
        set -gx HYPERION_PROMPT_USER "$USER"
    else
        set -gx HYPERION_PROMPT_USER (id -un 2>/dev/null; or echo user)
    end
    if test -n "$HYPERION_HOST"
        set -gx HYPERION_PROMPT_HOST "$HYPERION_HOST"
    else if set -q hostname; and test -n "$hostname"
        set -gx HYPERION_PROMPT_HOST "$hostname"
    else
        set -gx HYPERION_PROMPT_HOST (hostname 2>/dev/null; or echo localhost)
    end
end

_hyperion_sync_identity

function hyperion --description "Hyperion CLI with live identity sync"
    set -l bin "$HOME/.local/bin/hyperion"
    if test -x "$bin"
        "$bin" $argv
    else
        command hyperion $argv
    end
    set -l rc $status
    if test $rc -eq 0; and test (count $argv) -ge 1
        switch $argv[1]
            case user host config update upgrade
                _hyperion_sync_identity
        end
    end
    return $rc
end

# Auto-launch persistent HUD or boot splash on interactive top-level shells
if status is-interactive; and not set -q TMUX; and test -z "$CORAX_MODE"; and test "$TERM_PROGRAM" != "vscode"; and not set -q VSCODE_IPC_HOOK_CLI
    if test "$HYPERION_HUD_ENABLED" != "0"; and command -sq tmux; and test -x "$HOME/.local/bin/hyperion-launch.sh"
        "$HOME/.local/bin/hyperion-launch.sh"; and exit
    else if test "$HYPERION_BOOT_ENABLED" != "0"; and not set -q _HYPERION_BOOTED; and test -x "$HOME/.local/bin/hyperion-boot.py"
        if not set -q SSH_TTY; or test "$HYPERION_BOOT_SSH" = "1"
            set -gx _HYPERION_BOOTED 1
            python3 "$HOME/.local/bin/hyperion-boot.py"
        end
    end
end

# Track session ID for per-session project vault auto-lock on exit (non-tmux shells)
if not set -q HYPERION_SESSION_ID; or test -z "$HYPERION_SESSION_ID"
    set -gx HYPERION_SESSION_ID "shell-$fish_pid"
end
if not set -q TMUX; and test -x "$HOME/.local/bin/hyperion-vault"
    function _hyperion_fish_exit --on-event fish_exit
        "$HOME/.local/bin/hyperion-vault" session-cleanup "$HYPERION_SESSION_ID" >/dev/null 2>&1; or true
    end
end

# Semantic CLI aliases with portable fallbacks (CachyOS/Arch eza -> lsd -> GNU ls)
if status is-interactive
    if command -sq eza
        alias ls='eza --icons=auto --group-directories-first'
        alias ll='eza -lh --icons=auto --group-directories-first'
        alias la='eza -lah --icons=auto --group-directories-first'
    else if command -sq lsd
        alias ls='lsd --group-directories-first'
        alias ll='lsd -lh --group-directories-first'
        alias la='lsd -lah --group-directories-first'
    else if command ls --color=auto --group-directories-first /dev/null >/dev/null 2>&1
        alias ls='ls --color=auto --group-directories-first'
        alias ll='ls -lh --color=auto --group-directories-first'
        alias la='ls -lah --color=auto --group-directories-first'
    end
    if command -sq bat
        alias cat='bat --paging=never --theme="OneHalfDark" --style=plain'
    else if command -sq batcat
        alias cat='batcat --paging=never --theme="OneHalfDark" --style=plain'
    end
end

function _hws_reg_file
    if set -q HYPERION_CORE_MOUNT; and test -n "$HYPERION_CORE_MOUNT"; and test -d "$HYPERION_CORE_MOUNT"
        echo "$HYPERION_CORE_MOUNT/workspaces.conf"
    else
        echo "$HOME/.config/hyperion/workspaces.conf"
    end
end

function _hws_sync_commands
    if set -q _HWS_REGISTERED_CMDS
        for old_cmd in $_HWS_REGISTERED_CMDS
            functions -e "$old_cmd" 2>/dev/null
        end
    end
    set -g _HWS_REGISTERED_CMDS
    set -l reg (_hws_reg_file)
    if not test -f "$reg"
        return
    end
    while read -l raw_line
        set -l trimmed (string trim -- "$raw_line")
        if test -z "$trimmed"; or string match -qr '^#' -- "$trimmed"
            continue
        end
        set -l f (string split '|' -- "$raw_line")
        if test (count $f) -lt 4
            continue
        end
        set -l wn "$f[1]"
        set -l we "$f[4]"
        if not string match -qr '^[a-zA-Z_][a-zA-Z0-9_-]*$' -- "$wn"
            continue
        end
        if test "$HYPERION_WS_ENABLED" != "0"; and test "$we" = "1"
            eval "function $wn; hws use '$wn'; end"
            set -ga _HWS_REGISTERED_CMDS "$wn"
        end
    end < "$reg"
end

function hws --description "Hyperion Workspaces (hws) engine"
    set -l cmd "status"
    if test (count $argv) -ge 1
        set cmd "$argv[1]"
    end
    set -l reg (_hws_reg_file)

    switch "$cmd"
        case use
            if test (count $argv) -lt 2
                echo "Usage: hws use <workspace_name>"
                return 1
            end
            if test "$HYPERION_WS_ENABLED" = "0"
                echo "[HWS] Globally disabled. Enable with: hws on"
                return 1
            end
            set -l target "$argv[2]"
            set -l hit ""
            if test -f "$reg"
                while read -l raw_line
                    if string match -q "$target|*" -- "$raw_line"
                        set hit "$raw_line"
                        break
                    end
                end < "$reg"
            end
            if test -z "$hit"
                echo "[ERROR] Workspace '$target' not found."
                return 1
            end
            set -l f (string split '|' -- "$hit")
            set -l wn "$f[1]"
            set -l wm "$f[2]"
            set -l wp "$f[3]"
            set -l we "$f[4]"
            set -l wt ""
            set -l wc ""
            if test (count $f) -ge 6
                set wt "$f[5]"
                set wc "$f[6]"
            end
            if test "$we" != "1"
                echo "[HWS] Workspace '$wn' is DISABLED. Enable with: hws enable $wn"
                return 1
            end
            if test "$wt" = "vault"
                set -l vbin "$HOME/.local/bin/hyperion-vault"
                if not "$vbin" is-unlocked "$wp" >/dev/null 2>&1
                    "$vbin" unlock "$wc" "$wp" "$HYPERION_SESSION_ID" "$wn"; or return 1
                end
            else if not test -d "$wp"
                echo "[ERROR] Directory '$wp' no longer exists."
                return 1
            end
            set -gx HWS_ACTIVE_NAME "$wn"
            set -gx HWS_ACTIVE_MASK "$wm"
            set -gx HWS_ACTIVE_ROOT "$wp"
            cd "$wp"; or return 1
            _hyperion_pwd_hook
            return 0

        case leave exit
            set -e HWS_ACTIVE_NAME HWS_ACTIVE_MASK HWS_ACTIVE_ROOT
            if test (count $argv) -ge 2; and test "$argv[2]" = "--home"
                cd "$HOME"
            end
            _hyperion_pwd_hook
            printf '\033[38;2;110;118;129m[HWS]\033[0m Cloak mode deactivated for this session.\n'
            return 0

        case '*'
            if test -f "$HOME/.config/hyperion/hws.sh"
                bash -c 'source "$HOME/.config/hyperion/hws.sh" && hws "$@"' _ $argv
                set -l rc $status
                if test $rc -eq 0
                    switch "$cmd"
                        case lock
                            if test (count $argv) -ge 2; and contains -- "$argv[2]" "--all" "-a" "$HWS_ACTIVE_NAME"
                                if set -q HWS_ACTIVE_ROOT; and string match -q "$HWS_ACTIVE_ROOT*" -- "$PWD"
                                    cd "$HOME"
                                end
                                set -e HWS_ACTIVE_NAME HWS_ACTIVE_MASK HWS_ACTIVE_ROOT
                            end
                        case off disable rm remove del
                            if test "$cmd" = "off"; or begin; test (count $argv) -ge 2; and test "$argv[2]" = "$HWS_ACTIVE_NAME"; end
                                set -e HWS_ACTIVE_NAME HWS_ACTIVE_MASK HWS_ACTIVE_ROOT
                            end
                    end
                    _hyperion_load_env_file "$HOME/.config/hyperion/hyperion.env"
                    _hws_sync_commands
                    _hyperion_pwd_hook
                end
                return $rc
            else
                echo "[ERROR] ~/.config/hyperion/hws.sh not found."
                return 1
            end
    end
end

function _hyperion_pwd_hook --on-variable PWD
    set -l cache_key "$PWD|$HWS_ACTIVE_ROOT|$HWS_ACTIVE_MASK|$HYPERION_WS_ENABLED"
    if test "$_HYPERION_LAST_KEY" = "$cache_key"; and test -n "$HYPERION_DIR"
        return
    end
    set -g _HYPERION_LAST_KEY "$cache_key"

    if test "$HYPERION_WS_ENABLED" != "0"; and set -q HWS_ACTIVE_ROOT; and test -n "$HWS_ACTIVE_ROOT"
        if test "$PWD" = "$HWS_ACTIVE_ROOT"
            set -gx HYPERION_DIR "$HWS_ACTIVE_MASK"
            return
        else if string match -q "$HWS_ACTIVE_ROOT/*" -- "$PWD"
            set -l suffix (string replace -- "$HWS_ACTIVE_ROOT" "" "$PWD")
            set -gx HYPERION_DIR "$HWS_ACTIVE_MASK$suffix"
            return
        end
    end

    set -l p "$PWD"
    if test "$p" = "$HOME"
        set -gx HYPERION_DIR "~"
    else if string match -q "$HOME/*" -- "$p"
        set -l rel (string replace -- "$HOME/" "" "$p")
        set -l parts (string split '/' -- "$rel")
        if test (count $parts) -le 2
            set -gx HYPERION_DIR "~/$rel"
        else
            set -gx HYPERION_DIR "/$parts[-2]/$parts[-1]"
        end
    else
        set -l stripped (string trim -l -c '/' -- "$p")
        set -l parts (string split '/' -- "$stripped")
        if test (count $parts) -le 2
            set -gx HYPERION_DIR "$p"
        else
            set -gx HYPERION_DIR "/$parts[-2]/$parts[-1]"
        end
    end
end

_hws_sync_commands
_hyperion_pwd_hook

if status is-interactive; and test "$CORAX_MODE" != "1"; and command -sq starship
    starship init fish | source
end
