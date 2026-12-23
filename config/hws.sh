# === HYPERION WORKSPACES (hws) ENGINE — WITH ENCRYPTED VAULT SUPPORT ===
HWS_CONF_DIR="$HOME/.config/hyperion"
HWS_ENV_FILE="$HWS_CONF_DIR/hyperion.env"
if [ -n "${HYPERION_CORE_MOUNT:-}" ] && [ -d "${HYPERION_CORE_MOUNT}" ]; then
    HWS_REG_FILE="$HYPERION_CORE_MOUNT/workspaces.conf"
else
    HWS_REG_FILE="$HWS_CONF_DIR/workspaces.conf"
fi
HWS_VAULT_BIN="$HOME/.local/bin/hyperion-vault"

_HWS_C_RST=$'\033[0m'
_HWS_C_DIM=$'\033[38;2;110;118;129m'
_HWS_C_WHT=$'\033[1;38;2;240;246;252m'
_HWS_C_BLU=$'\033[38;2;108;182;255m'
_HWS_C_CYN=$'\033[38;2;57;197;207m'
_HWS_C_GRN=$'\033[38;2;86;211;100m'
_HWS_C_AMB=$'\033[38;2;227;179;65m'
_HWS_C_RED=$'\033[38;2;248;81;73m'

_hws_ensure_files() {
    mkdir -p "$HWS_CONF_DIR" "$(dirname "$HWS_REG_FILE")"
    [ -f "$HWS_REG_FILE" ] || : > "$HWS_REG_FILE"
    [ -f "$HWS_ENV_FILE" ] || : > "$HWS_ENV_FILE"
}

_hws_set_env() {
    local key="$1" val="$2"
    _hws_ensure_files
    local tmp
    tmp=$(mktemp)
    local found=0
    while IFS= read -r line || [ -n "$line" ]; do
        if [[ "$line" == "${key}="* ]]; then
            printf '%s=%s\n' "$key" "$val" >> "$tmp"
            found=1
        else
            printf '%s\n' "$line" >> "$tmp"
        fi
    done < "$HWS_ENV_FILE"
    [ "$found" -eq 0 ] && printf '%s=%s\n' "$key" "$val" >> "$tmp"
    mv "$tmp" "$HWS_ENV_FILE"
    export "$key=$val"
}

_hws_valid_name() {
    local n="$1"
    [[ "$n" =~ ^[a-zA-Z_][a-zA-Z0-9_-]*$ ]] || return 1
    case "$n" in
        hws|hyperion|cd|ls|ll|la|rm|mv|cp|cat|git|sudo|exit|clear|tmux|ssh|python|python3|bash|sh|uv)
            return 1 ;;
    esac
    return 0
}

_hws_norm_path() {
    local raw="$1"
    raw="${raw/#\~/$HOME}"
    if [ -d "$raw" ]; then
        (cd "$raw" 2>/dev/null && pwd -P)
    else
        printf '%s\n' "${raw%/}"
    fi
}

_hws_norm_mask() {
    local m="$1"
    [[ "$m" == /* ]] || m="/$m"
    m="${m%/}"
    [ -z "$m" ] && m="/"
    printf '%s\n' "$m"
}

_hws_refresh_prompt() {
    typeset -f _hyperion_pwd_hook >/dev/null 2>&1 && _hyperion_pwd_hook
}

_hws_vault_is_unlocked() {
    local mnt="$1"
    [ -x "$HWS_VAULT_BIN" ] && "$HWS_VAULT_BIN" is-unlocked "$mnt" >/dev/null 2>&1
}

_hws_fmt_record() {
    local w_name="$1" w_mask="$2" w_path="$3" w_en="$4" w_type="${5:-}" w_cipher="${6:-}"
    if [ "$w_type" = "vault" ] && [ -n "$w_cipher" ]; then
        printf '%s|%s|%s|%s|vault|%s\n' "$w_name" "$w_mask" "$w_path" "$w_en" "$w_cipher"
    else
        printf '%s|%s|%s|%s\n' "$w_name" "$w_mask" "$w_path" "$w_en"
    fi
}

# Register workspace shortcut functions in the active shell (0ms overhead)
_hws_sync_commands() {
    [ -n "${ZSH_VERSION:-}" ] && setopt local_options sh_word_split
    _hws_ensure_files
    local old_cmd
    for old_cmd in ${_HWS_REGISTERED_CMDS:-}; do
        unset -f "$old_cmd" 2>/dev/null || true
    done
    _HWS_REGISTERED_CMDS=""

    local raw_line w_name w_mask w_path w_en w_type w_cipher
    while IFS= read -r raw_line || [ -n "$raw_line" ]; do
        [[ -z "$raw_line" || "$raw_line" == \#* ]] && continue
        IFS='|' read -r w_name w_mask w_path w_en w_type w_cipher <<< "$raw_line"
        _hws_valid_name "$w_name" || continue
        if [ "${HYPERION_WS_ENABLED:-1}" = "1" ] && [ "$w_en" = "1" ]; then
            unalias "$w_name" 2>/dev/null || true
            eval "${w_name}() { hws use '${w_name}'; }"
            _HWS_REGISTERED_CMDS="${_HWS_REGISTERED_CMDS} ${w_name}"
        else
            unalias "$w_name" 2>/dev/null || true
            unset -f "$w_name" 2>/dev/null || true
        fi
    done < "$HWS_REG_FILE"
}

# Detect whether a filesystem path is bound to a registered workspace
_hws_detect_path() {
    local target="$1"
    local best_name="" best_mask="" best_path="" best_en="" best_type="" best_cipher="" best_len=0
    local raw_line w_name w_mask w_path w_en w_type w_cipher
    while IFS= read -r raw_line || [ -n "$raw_line" ]; do
        [[ -z "$raw_line" || "$raw_line" == \#* ]] && continue
        IFS='|' read -r w_name w_mask w_path w_en w_type w_cipher <<< "$raw_line"
        if [ "$target" = "$w_path" ] || [[ "$target" == "$w_path/"* ]]; then
            if [ "${#w_path}" -gt "$best_len" ]; then
                best_name="$w_name"
                best_mask="$w_mask"
                best_path="$w_path"
                best_en="$w_en"
                best_type="$w_type"
                best_cipher="$w_cipher"
                best_len="${#w_path}"
            fi
        fi
    done < "$HWS_REG_FILE"

    if [ -n "$best_name" ]; then
        printf '%s|%s|%s|%s|%s|%s\n' "$best_name" "$best_mask" "$best_path" "$best_en" "$best_type" "$best_cipher"
        return 0
    fi
    return 1
}

hws() {
    _hws_ensure_files
    local cmd="${1:-status}"
    shift 2>/dev/null || true

    case "$cmd" in
        ls|list|status|audit)
            local g_st="${_HWS_C_GRN}ON${_HWS_C_RST}"
            [ "${HYPERION_WS_ENABLED:-1}" != "1" ] && g_st="${_HWS_C_RED}OFF${_HWS_C_RST}"
            local act_st="${_HWS_C_DIM}None${_HWS_C_RST}"
            [ -n "${HWS_ACTIVE_NAME:-}" ] && act_st="${_HWS_C_GRN}${HWS_ACTIVE_NAME}${_HWS_C_RST} (${_HWS_C_BLU}${HWS_ACTIVE_MASK}${_HWS_C_RST})"

            printf '\n%sHYPERION WORKSPACES (hws)%s  |  Global: %s  |  Session Cloak: %s\n' \
                "$_HWS_C_WHT" "$_HWS_C_RST" "$g_st" "$act_st"

            local cur_hit
            if cur_hit=$(_hws_detect_path "$PWD"); then
                IFS='|' read -r cn cm cp ce ct cc <<< "$cur_hit"
                if [ "$ce" = "1" ]; then
                    printf '%sCurrent Dir:%s Bound to active workspace %s%s%s (%s%s%s)\n' \
                        "$_HWS_C_DIM" "$_HWS_C_RST" "$_HWS_C_WHT" "$cn" "$_HWS_C_RST" "$_HWS_C_BLU" "$cm" "$_HWS_C_RST"
                else
                    printf '%sCurrent Dir:%s Registered under %s%s%s (status: OFF)\n' \
                        "$_HWS_C_DIM" "$_HWS_C_RST" "$_HWS_C_WHT" "$cn" "$_HWS_C_RST"
                fi
            else
                printf '%sCurrent Dir:%s Not bound to any HWS workspace.\n' "$_HWS_C_DIM" "$_HWS_C_RST"
            fi

            printf '\n%s%-15s %-16s %-16s %s%s\n' "$_HWS_C_DIM" "COMMAND" "MASK" "STATUS" "LOCATION" "$_HWS_C_RST"
            printf '%s------------------------------------------------------------------------------%s\n' "$_HWS_C_DIM" "$_HWS_C_RST"

            local count=0 stale=0 raw_line w_name w_mask w_path w_en w_type w_cipher st_txt loc_txt
            while IFS= read -r raw_line || [ -n "$raw_line" ]; do
                [[ -z "$raw_line" || "$raw_line" == \#* ]] && continue
                IFS='|' read -r w_name w_mask w_path w_en w_type w_cipher <<< "$raw_line"
                count=$((count + 1))

                if [ "$w_type" = "vault" ]; then
                    if [ ! -d "$w_cipher" ] || [ ! -f "$w_cipher/gocryptfs.conf" ]; then
                        st_txt="${_HWS_C_RED}VAULT:MISSING  ${_HWS_C_RST}"
                        loc_txt="[encrypted: missing]"
                        stale=$((stale + 1))
                    elif [ "${HYPERION_WS_ENABLED:-1}" != "1" ] || [ "$w_en" != "1" ]; then
                        st_txt="${_HWS_C_DIM}VAULT:DISABLED ${_HWS_C_RST}"
                        loc_txt="[encrypted vault]"
                    elif _hws_vault_is_unlocked "$w_path"; then
                        if [ "${HWS_ACTIVE_NAME:-}" = "$w_name" ]; then
                            st_txt="${_HWS_C_GRN}VAULT:ACTIVE   ${_HWS_C_RST}"
                        else
                            st_txt="${_HWS_C_CYN}VAULT:UNLOCKED ${_HWS_C_RST}"
                        fi
                        loc_txt="[encrypted · session unlocked]"
                    else
                        st_txt="${_HWS_C_AMB}VAULT:LOCKED   ${_HWS_C_RST}"
                        loc_txt="[encrypted · passphrase required]"
                    fi
                else
                    loc_txt="$w_path"
                    if [ ! -d "$w_path" ]; then
                        st_txt="${_HWS_C_RED}STALE/MISSING  ${_HWS_C_RST}"
                        stale=$((stale + 1))
                    elif [ "${HYPERION_WS_ENABLED:-1}" != "1" ] || [ "$w_en" != "1" ]; then
                        st_txt="${_HWS_C_DIM}DISABLED       ${_HWS_C_RST}"
                    elif [ "${HWS_ACTIVE_NAME:-}" = "$w_name" ]; then
                        st_txt="${_HWS_C_GRN}ACTIVE         ${_HWS_C_RST}"
                    else
                        st_txt="${_HWS_C_BLU}ENABLED        ${_HWS_C_RST}"
                    fi
                fi
                printf '%-15s %-16s %s  %s\n' "$w_name" "$w_mask" "$st_txt" "$loc_txt"
            done < "$HWS_REG_FILE"

            if [ "$count" -eq 0 ]; then
                printf '%s(No workspaces yet. Add plain: hws add <name> <path> | encrypted: hws add --locked <name>)%s\n' "$_HWS_C_DIM" "$_HWS_C_RST"
            fi
            if [ "$stale" -gt 0 ]; then
                printf '\n%s[!] Found %d missing workspace(s) (STALE). Run "hws prune" to clean up.%s\n' \
                    "$_HWS_C_AMB" "$stale" "$_HWS_C_RST"
            fi
            printf '\n'
            ;;

        check)
            local target
            target=$(_hws_norm_path "${1:-$PWD}")
            local hit
            if hit=$(_hws_detect_path "$target"); then
                IFS='|' read -r wn wm wp we wt wc <<< "$hit"
                if [ "$we" = "1" ]; then
                    local kind="Standard"
                    [ "$wt" = "vault" ] && kind="Encrypted Vault (gocryptfs)"
                    printf '%s[DETECTED - ACTIVE]%s %s\n  Workspace : %s%s%s (%s)\n  Mask      : %s%s%s\n  Root Path : %s\n  Tip       : Run %shws disable %s%s or %shws rm %s%s to unbind.\n' \
                        "$_HWS_C_AMB" "$_HWS_C_RST" "$target" \
                        "$_HWS_C_WHT" "$wn" "$_HWS_C_RST" "$kind" \
                        "$_HWS_C_BLU" "$wm" "$_HWS_C_RST" \
                        "$wp" \
                        "$_HWS_C_WHT" "$wn" "$_HWS_C_RST" \
                        "$_HWS_C_WHT" "$wn" "$_HWS_C_RST"
                else
                    printf '%s[DETECTED - DISABLED]%s %s is registered under "%s" (currently OFF).\n' \
                        "$_HWS_C_DIM" "$_HWS_C_RST" "$target" "$wn"
                fi
            else
                printf '%s[CLEAN]%s %s is not bound to any HWS workspace.\n' "$_HWS_C_GRN" "$_HWS_C_RST" "$target"
            fi
            ;;

        add)
            if [ "${1:-}" = "--locked" ] || [ "${1:-}" = "-l" ]; then
                shift
                local name="${1:-}" raw_mask="${2:-/${1:-}}"
                if [ -z "$name" ]; then
                    echo "Usage: hws add --locked <command_name> [prompt_mask]"
                    return 1
                fi
                if ! _hws_valid_name "$name"; then
                    echo "[ERROR] Name '$name' is invalid or conflicts with a system command."
                    return 1
                fi
                if grep -q "^${name}|" "$HWS_REG_FILE" 2>/dev/null; then
                    echo "[ERROR] Workspace '$name' already exists."
                    return 1
                fi
                if [ ! -x "$HWS_VAULT_BIN" ]; then
                    echo "[ERROR] $HWS_VAULT_BIN not found. Re-run ./install.sh."
                    return 1
                fi
                local norm_m
                norm_m=$(_hws_norm_mask "$raw_mask")
                if [[ "$norm_m" == *"|"* ]]; then
                    echo "[ERROR] Prompt mask cannot contain '|'."
                    return 1
                fi
                local v_out v_cipher v_mnt
                v_out=$("$HWS_VAULT_BIN" init "$name") || return 1
                IFS='|' read -r v_cipher v_mnt <<< "$v_out"
                _hws_fmt_record "$name" "$norm_m" "$v_mnt" "1" "vault" "$v_cipher" >> "$HWS_REG_FILE"
                _hws_sync_commands
                printf '%s[OK]%s Created encrypted workspace %s%s%s (%s%s%s). Type %s%s%s to unlock once for this session.\n' \
                    "$_HWS_C_GRN" "$_HWS_C_RST" "$_HWS_C_WHT" "$name" "$_HWS_C_RST" "$_HWS_C_BLU" "$norm_m" "$_HWS_C_RST" "$_HWS_C_WHT" "$name" "$_HWS_C_RST"
                return 0
            fi

            local name="${1:-}" raw_path="${2:-}" raw_mask="${3:-/${1:-}}"
            if [ -z "$name" ] || [ -z "$raw_path" ]; then
                echo "Usage: hws add <command_name> <directory_path> [prompt_mask]"
                echo "       hws add --locked <command_name> [prompt_mask]"
                return 1
            fi
            if ! _hws_valid_name "$name"; then
                echo "[ERROR] Name '$name' is invalid or conflicts with a system command."
                return 1
            fi
            local norm_p norm_m
            norm_p=$(_hws_norm_path "$raw_path")
            if [[ "$norm_p" == *"|"* ]] || [ ! -d "$norm_p" ]; then
                echo "[ERROR] Invalid or missing directory: $norm_p"
                return 1
            fi
            norm_m=$(_hws_norm_mask "$raw_mask")
            if [[ "$norm_m" == *"|"* ]]; then
                echo "[ERROR] Prompt mask cannot contain '|'."
                return 1
            fi
            if grep -q "^${name}|" "$HWS_REG_FILE" 2>/dev/null; then
                echo "[ERROR] Workspace '$name' already exists. Use 'hws set-path' or 'hws rename'."
                return 1
            fi

            _hws_fmt_record "$name" "$norm_m" "$norm_p" "1" >> "$HWS_REG_FILE"
            _hws_sync_commands
            printf '%s[OK]%s Added workspace %s%s%s (%s -> %s%s%s).\n' \
                "$_HWS_C_GRN" "$_HWS_C_RST" "$_HWS_C_WHT" "$name" "$_HWS_C_RST" "$norm_p" "$_HWS_C_BLU" "$norm_m" "$_HWS_C_RST"
            ;;

        use)
            local target_name="${1:-}"
            if [ -z "$target_name" ]; then
                echo "Usage: hws use <workspace_name>"
                return 1
            fi
            if [ "${HYPERION_WS_ENABLED:-1}" != "1" ]; then
                echo "[HWS] Globally disabled. Enable with: hws on"
                return 1
            fi
            local line
            line=$(grep "^${target_name}|" "$HWS_REG_FILE" 2>/dev/null | head -n1 || true)
            if [ -z "$line" ]; then
                echo "[ERROR] Workspace '$target_name' not found."
                return 1
            fi
            IFS='|' read -r wn wm wp we wt wc <<< "$line"
            if [ "$we" != "1" ]; then
                echo "[HWS] Workspace '$wn' is DISABLED. Enable with: hws enable $wn"
                return 1
            fi

            if [ "$wt" = "vault" ]; then
                if [ ! -x "$HWS_VAULT_BIN" ]; then
                    echo "[ERROR] $HWS_VAULT_BIN not found."
                    return 1
                fi
                # Unlock once per session; 0ms pass-through if already unlocked
                if ! _hws_vault_is_unlocked "$wp"; then
                    "$HWS_VAULT_BIN" unlock "$wc" "$wp" "${HYPERION_SESSION_ID:-shell-$$}" "$wn" || return 1
                fi
            elif [ ! -d "$wp" ]; then
                echo "[ERROR] Directory '$wp' no longer exists. Update via 'hws set-path $wn <path>' or 'hws rm $wn'."
                return 1
            fi

            export HWS_ACTIVE_NAME="$wn"
            export HWS_ACTIVE_MASK="$wm"
            export HWS_ACTIVE_ROOT="$wp"
            _HWS_LAST_WARN_DIR="$wp"
            cd "$wp" || return 1
            _hws_refresh_prompt
            ;;

        unlock)
            local target_name="${1:-}"
            if [ -z "$target_name" ]; then
                echo "Usage: hws unlock <workspace_name>"
                return 1
            fi
            local line
            line=$(grep "^${target_name}|" "$HWS_REG_FILE" 2>/dev/null | head -n1 || true)
            if [ -z "$line" ]; then
                echo "[ERROR] Workspace '$target_name' not found."
                return 1
            fi
            IFS='|' read -r wn wm wp we wt wc <<< "$line"
            if [ "$wt" != "vault" ]; then
                echo "[HWS] Workspace '$wn' is not encrypted. Lock it first with: hws lock $wn"
                return 1
            fi
            "$HWS_VAULT_BIN" unlock "$wc" "$wp" "${HYPERION_SESSION_ID:-shell-$$}" "$wn" || return 1
            ;;

        lock)
            local target_name="${1:-}"
            if [ -z "$target_name" ]; then
                echo "Usage: hws lock <workspace_name> [--keep-plain] | hws lock --all"
                return 1
            fi

            if [ "$target_name" = "--all" ] || [ "$target_name" = "-a" ]; then
                if [ -n "${HWS_ACTIVE_ROOT:-}" ]; then
                    case "$PWD" in
                        "$HWS_ACTIVE_ROOT"|"$HWS_ACTIVE_ROOT"/*) cd "$HOME" || true ;;
                    esac
                fi
                unset HWS_ACTIVE_NAME HWS_ACTIVE_MASK HWS_ACTIVE_ROOT
                _HWS_LAST_WARN_DIR=""
                _hws_refresh_prompt
                "$HWS_VAULT_BIN" lock-all
                return $?
            fi

            local keep_flag=""
            [ "${2:-}" = "--keep-plain" ] && keep_flag="--keep-plain"

            local line
            line=$(grep "^${target_name}|" "$HWS_REG_FILE" 2>/dev/null | head -n1 || true)
            if [ -z "$line" ]; then
                echo "[ERROR] Workspace '$target_name' not found."
                return 1
            fi
            IFS='|' read -r wn wm wp we wt wc <<< "$line"

            # Case A: Already an encrypted vault -> lock/unmount it right now
            if [ "$wt" = "vault" ]; then
                case "$PWD" in
                    "$wp"|"$wp"/*) cd "$HOME" || true ;;
                esac
                if [ "${HWS_ACTIVE_NAME:-}" = "$wn" ]; then
                    unset HWS_ACTIVE_NAME HWS_ACTIVE_MASK HWS_ACTIVE_ROOT
                    _HWS_LAST_WARN_DIR=""
                    _hws_refresh_prompt
                fi
                "$HWS_VAULT_BIN" lock "$wp" || return 1
                printf '%s[OK]%s Workspace %s%s%s is now LOCKED (zero plaintext on disk).\n' \
                    "$_HWS_C_GRN" "$_HWS_C_RST" "$_HWS_C_WHT" "$wn" "$_HWS_C_RST"
                return 0
            fi

            # Case B: Plain workspace -> encrypt & migrate into opaque gocryptfs vault
            if [ ! -d "$wp" ]; then
                echo "[ERROR] Directory '$wp' not found."
                return 1
            fi
            if [ ! -x "$HWS_VAULT_BIN" ]; then
                echo "[ERROR] $HWS_VAULT_BIN not found. Re-run ./install.sh."
                return 1
            fi
            printf '%s[VAULT]%s Encrypt workspace %s%s%s (%s) with gocryptfs (AES-256-GCM)?\n' \
                "$_HWS_C_AMB" "$_HWS_C_RST" "$_HWS_C_WHT" "$wn" "$_HWS_C_RST" "$wp"
            if [ -z "$keep_flag" ]; then
                printf '  %sPlaintext directory will be securely replaced after verified encryption.%s\n' "$_HWS_C_DIM" "$_HWS_C_RST"
            fi
            local ans=""
            printf '  Proceed? [y/N]: '
            read -r ans
            case "$ans" in
                [yY]|[yY][eE][sS]) ;;
                *) echo "[HWS] Cancelled."; return 0 ;;
            esac

            case "$PWD" in
                "$wp"|"$wp"/*) cd "$HOME" || true ;;
            esac

            local v_out v_cipher v_mnt
            if [ -n "$keep_flag" ]; then
                v_out=$("$HWS_VAULT_BIN" migrate "$wn" "$wp" --keep-plain) || return 1
            else
                v_out=$("$HWS_VAULT_BIN" migrate "$wn" "$wp") || return 1
            fi
            IFS='|' read -r v_cipher v_mnt <<< "$v_out"

            local tmp raw_line w_name w_mask w_path w_en w_type w_cipher
            tmp=$(mktemp)
            while IFS= read -r raw_line || [ -n "$raw_line" ]; do
                if [[ -z "$raw_line" || "$raw_line" == \#* ]]; then
                    printf '%s\n' "$raw_line" >> "$tmp"
                    continue
                fi
                IFS='|' read -r w_name w_mask w_path w_en w_type w_cipher <<< "$raw_line"
                if [ "$w_name" = "$wn" ]; then
                    _hws_fmt_record "$w_name" "$w_mask" "$v_mnt" "$w_en" "vault" "$v_cipher" >> "$tmp"
                else
                    printf '%s\n' "$raw_line" >> "$tmp"
                fi
            done < "$HWS_REG_FILE"
            mv "$tmp" "$HWS_REG_FILE"

            if [ "${HWS_ACTIVE_NAME:-}" = "$wn" ]; then
                unset HWS_ACTIVE_NAME HWS_ACTIVE_MASK HWS_ACTIVE_ROOT
                _hws_refresh_prompt
            fi
            _hws_sync_commands
            printf '%s[OK]%s Workspace %s%s%s is now ENCRYPTED & LOCKED. Type %s%s%s to unlock once per session.\n' \
                "$_HWS_C_GRN" "$_HWS_C_RST" "$_HWS_C_WHT" "$wn" "$_HWS_C_RST" "$_HWS_C_WHT" "$wn" "$_HWS_C_RST"
            ;;

        passwd)
            local target_name="${1:-}"
            if [ -z "$target_name" ]; then
                echo "Usage: hws passwd <workspace_name>"
                return 1
            fi
            local line
            line=$(grep "^${target_name}|" "$HWS_REG_FILE" 2>/dev/null | head -n1 || true)
            if [ -z "$line" ]; then
                echo "[ERROR] Workspace '$target_name' not found."
                return 1
            fi
            IFS='|' read -r wn wm wp we wt wc <<< "$line"
            if [ "$wt" != "vault" ]; then
                echo "[ERROR] Workspace '$wn' is not encrypted."
                return 1
            fi
            "$HWS_VAULT_BIN" passwd "$wc"
            ;;

        leave|exit)
            unset HWS_ACTIVE_NAME HWS_ACTIVE_MASK HWS_ACTIVE_ROOT
            _HWS_LAST_WARN_DIR=""
            if [ "${1:-}" = "--home" ]; then
                cd "$HOME" || true
            fi
            _hws_refresh_prompt
            printf '%s[HWS]%s Cloak mode deactivated for this session.\n' "$_HWS_C_DIM" "$_HWS_C_RST"
            ;;

        enable|disable)
            local target_name="${1:-}"
            local new_state=1
            [ "$cmd" = "disable" ] && new_state=0
            if [ -z "$target_name" ]; then
                echo "Usage: hws $cmd <workspace_name>"
                return 1
            fi
            local tmp found=0 raw_line w_name w_mask w_path w_en w_type w_cipher
            tmp=$(mktemp)
            while IFS= read -r raw_line || [ -n "$raw_line" ]; do
                if [[ -z "$raw_line" || "$raw_line" == \#* ]]; then
                    printf '%s\n' "$raw_line" >> "$tmp"
                    continue
                fi
                IFS='|' read -r w_name w_mask w_path w_en w_type w_cipher <<< "$raw_line"
                if [ "$w_name" = "$target_name" ]; then
                    _hws_fmt_record "$w_name" "$w_mask" "$w_path" "$new_state" "$w_type" "$w_cipher" >> "$tmp"
                    found=1
                else
                    printf '%s\n' "$raw_line" >> "$tmp"
                fi
            done < "$HWS_REG_FILE"
            if [ "$found" -eq 0 ]; then
                rm -f "$tmp"
                echo "[ERROR] Workspace '$target_name' not found."
                return 1
            fi
            mv "$tmp" "$HWS_REG_FILE"
            if [ "$new_state" -eq 0 ] && [ "${HWS_ACTIVE_NAME:-}" = "$target_name" ]; then
                unset HWS_ACTIVE_NAME HWS_ACTIVE_MASK HWS_ACTIVE_ROOT
                _hws_refresh_prompt
            fi
            _hws_sync_commands
            printf '%s[OK]%s Workspace %s%s%s is now %s.\n' \
                "$_HWS_C_GRN" "$_HWS_C_RST" "$_HWS_C_WHT" "$target_name" "$_HWS_C_RST" "$([ "$new_state" -eq 1 ] && echo ENABLED || echo DISABLED)"
            ;;

        rename)
            local old_n="${1:-}" new_n="${2:-}" new_m="${3:-}"
            if [ -z "$old_n" ] || [ -z "$new_n" ]; then
                echo "Usage: hws rename <old_name> <new_name> [new_mask]"
                return 1
            fi
            if ! _hws_valid_name "$new_n"; then
                echo "[ERROR] Name '$new_n' is invalid or conflicts with a system command."
                return 1
            fi
            if grep -q "^${new_n}|" "$HWS_REG_FILE" 2>/dev/null; then
                echo "[ERROR] Workspace '$new_n' already exists."
                return 1
            fi
            local tmp found=0 raw_line w_name w_mask w_path w_en w_type w_cipher final_m
            tmp=$(mktemp)
            while IFS= read -r raw_line || [ -n "$raw_line" ]; do
                if [[ -z "$raw_line" || "$raw_line" == \#* ]]; then
                    printf '%s\n' "$raw_line" >> "$tmp"
                    continue
                fi
                IFS='|' read -r w_name w_mask w_path w_en w_type w_cipher <<< "$raw_line"
                if [ "$w_name" = "$old_n" ]; then
                    final_m="$w_mask"
                    [ -n "$new_m" ] && final_m=$(_hws_norm_mask "$new_m")
                    _hws_fmt_record "$new_n" "$final_m" "$w_path" "$w_en" "$w_type" "$w_cipher" >> "$tmp"
                    found=1
                    if [ "${HWS_ACTIVE_NAME:-}" = "$old_n" ]; then
                        export HWS_ACTIVE_NAME="$new_n"
                        export HWS_ACTIVE_MASK="$final_m"
                    fi
                else
                    printf '%s\n' "$raw_line" >> "$tmp"
                fi
            done < "$HWS_REG_FILE"
            if [ "$found" -eq 0 ]; then
                rm -f "$tmp"
                echo "[ERROR] Workspace '$old_n' not found."
                return 1
            fi
            mv "$tmp" "$HWS_REG_FILE"
            unset -f "$old_n" 2>/dev/null || true
            _hws_sync_commands
            _hws_refresh_prompt
            printf '%s[OK]%s Renamed workspace %s -> %s%s%s.\n' "$_HWS_C_GRN" "$_HWS_C_RST" "$old_n" "$_HWS_C_WHT" "$new_n" "$_HWS_C_RST"
            ;;

        set-path)
            local target_name="${1:-}" raw_p="${2:-}"
            if [ -z "$target_name" ] || [ -z "$raw_p" ]; then
                echo "Usage: hws set-path <workspace_name> <new_path>"
                return 1
            fi
            local norm_p
            norm_p=$(_hws_norm_path "$raw_p")
            if [[ "$norm_p" == *"|"* ]] || [ ! -d "$norm_p" ]; then
                echo "[ERROR] Invalid or missing directory: $norm_p"
                return 1
            fi
            local tmp found=0 raw_line w_name w_mask w_path w_en w_type w_cipher
            tmp=$(mktemp)
            while IFS= read -r raw_line || [ -n "$raw_line" ]; do
                if [[ -z "$raw_line" || "$raw_line" == \#* ]]; then
                    printf '%s\n' "$raw_line" >> "$tmp"
                    continue
                fi
                IFS='|' read -r w_name w_mask w_path w_en w_type w_cipher <<< "$raw_line"
                if [ "$w_name" = "$target_name" ]; then
                    if [ "$w_type" = "vault" ]; then
                        rm -f "$tmp"
                        echo "[ERROR] '$target_name' is an encrypted vault; its mountpoint is managed automatically."
                        return 1
                    fi
                    _hws_fmt_record "$w_name" "$w_mask" "$norm_p" "$w_en" >> "$tmp"
                    found=1
                    [ "${HWS_ACTIVE_NAME:-}" = "$target_name" ] && export HWS_ACTIVE_ROOT="$norm_p"
                else
                    printf '%s\n' "$raw_line" >> "$tmp"
                fi
            done < "$HWS_REG_FILE"
            if [ "$found" -eq 0 ]; then
                rm -f "$tmp"
                echo "[ERROR] Workspace '$target_name' not found."
                return 1
            fi
            mv "$tmp" "$HWS_REG_FILE"
            printf '%s[OK]%s Updated path for %s%s%s -> %s.\n' "$_HWS_C_GRN" "$_HWS_C_RST" "$_HWS_C_WHT" "$target_name" "$_HWS_C_RST" "$norm_p"
            ;;

        set-mask)
            local target_name="${1:-}" raw_m="${2:-}"
            if [ -z "$target_name" ] || [ -z "$raw_m" ]; then
                echo "Usage: hws set-mask <workspace_name> <new_mask>"
                return 1
            fi
            local norm_m
            norm_m=$(_hws_norm_mask "$raw_m")
            if [[ "$norm_m" == *"|"* ]]; then
                echo "[ERROR] Prompt mask cannot contain '|'."
                return 1
            fi
            local tmp found=0 raw_line w_name w_mask w_path w_en w_type w_cipher
            tmp=$(mktemp)
            while IFS= read -r raw_line || [ -n "$raw_line" ]; do
                if [[ -z "$raw_line" || "$raw_line" == \#* ]]; then
                    printf '%s\n' "$raw_line" >> "$tmp"
                    continue
                fi
                IFS='|' read -r w_name w_mask w_path w_en w_type w_cipher <<< "$raw_line"
                if [ "$w_name" = "$target_name" ]; then
                    _hws_fmt_record "$w_name" "$norm_m" "$w_path" "$w_en" "$w_type" "$w_cipher" >> "$tmp"
                    found=1
                    [ "${HWS_ACTIVE_NAME:-}" = "$target_name" ] && export HWS_ACTIVE_MASK="$norm_m"
                else
                    printf '%s\n' "$raw_line" >> "$tmp"
                fi
            done < "$HWS_REG_FILE"
            if [ "$found" -eq 0 ]; then
                rm -f "$tmp"
                echo "[ERROR] Workspace '$target_name' not found."
                return 1
            fi
            mv "$tmp" "$HWS_REG_FILE"
            _hws_refresh_prompt
            printf '%s[OK]%s Updated mask for %s%s%s -> %s%s%s.\n' "$_HWS_C_GRN" "$_HWS_C_RST" "$_HWS_C_WHT" "$target_name" "$_HWS_C_RST" "$_HWS_C_BLU" "$norm_m" "$_HWS_C_RST"
            ;;

        rm|remove|del)
            local target_name="${1:-}"
            if [ -z "$target_name" ]; then
                echo "Usage: hws rm <workspace_name>"
                return 1
            fi
            local tmp found=0 was_vault=0 saved_cipher="" saved_mnt="" raw_line w_name w_mask w_path w_en w_type w_cipher
            tmp=$(mktemp)
            while IFS= read -r raw_line || [ -n "$raw_line" ]; do
                if [[ -z "$raw_line" || "$raw_line" == \#* ]]; then
                    printf '%s\n' "$raw_line" >> "$tmp"
                    continue
                fi
                IFS='|' read -r w_name w_mask w_path w_en w_type w_cipher <<< "$raw_line"
                if [ "$w_name" = "$target_name" ]; then
                    found=1
                    if [ "$w_type" = "vault" ]; then
                        was_vault=1
                        saved_cipher="$w_cipher"
                        saved_mnt="$w_path"
                    fi
                else
                    printf '%s\n' "$raw_line" >> "$tmp"
                fi
            done < "$HWS_REG_FILE"
            if [ "$found" -eq 0 ]; then
                rm -f "$tmp"
                echo "[ERROR] Workspace '$target_name' not found."
                return 1
            fi
            if [ "$was_vault" -eq 1 ] && [ -n "$saved_mnt" ]; then
                case "$PWD" in
                    "$saved_mnt"|"$saved_mnt"/*) cd "$HOME" || true ;;
                esac
                [ -x "$HWS_VAULT_BIN" ] && "$HWS_VAULT_BIN" lock "$saved_mnt" >/dev/null 2>&1 || true
            fi
            mv "$tmp" "$HWS_REG_FILE"
            unset -f "$target_name" 2>/dev/null || true
            if [ "${HWS_ACTIVE_NAME:-}" = "$target_name" ]; then
                unset HWS_ACTIVE_NAME HWS_ACTIVE_MASK HWS_ACTIVE_ROOT
                _hws_refresh_prompt
            fi
            _hws_sync_commands
            printf '%s[OK]%s Removed workspace %s%s%s from registry.\n' "$_HWS_C_GRN" "$_HWS_C_RST" "$_HWS_C_WHT" "$target_name" "$_HWS_C_RST"
            if [ "$was_vault" -eq 1 ]; then
                printf '  %s[i] Encrypted vault ciphertext preserved safely at: %s%s\n' "$_HWS_C_DIM" "$saved_cipher" "$_HWS_C_RST"
            fi
            ;;

        prune)
            local tmp removed=0 raw_line w_name w_mask w_path w_en w_type w_cipher
            tmp=$(mktemp)
            while IFS= read -r raw_line || [ -n "$raw_line" ]; do
                if [[ -z "$raw_line" || "$raw_line" == \#* ]]; then
                    printf '%s\n' "$raw_line" >> "$tmp"
                    continue
                fi
                IFS='|' read -r w_name w_mask w_path w_en w_type w_cipher <<< "$raw_line"
                if [ "$w_type" = "vault" ]; then
                    if [ -d "$w_cipher" ] && [ -f "$w_cipher/gocryptfs.conf" ]; then
                        printf '%s\n' "$raw_line" >> "$tmp"
                    else
                        printf '%s[PRUNED VAULT]%s %s (missing cipher)\n' "$_HWS_C_AMB" "$_HWS_C_RST" "$w_name"
                        unset -f "$w_name" 2>/dev/null || true
                        removed=$((removed + 1))
                    fi
                elif [ -d "$w_path" ]; then
                    printf '%s\n' "$raw_line" >> "$tmp"
                else
                    printf '%s[PRUNED]%s %s (%s)\n' "$_HWS_C_AMB" "$_HWS_C_RST" "$w_name" "$w_path"
                    unset -f "$w_name" 2>/dev/null || true
                    removed=$((removed + 1))
                fi
            done < "$HWS_REG_FILE"
            mv "$tmp" "$HWS_REG_FILE"
            _hws_sync_commands
            [ "$removed" -eq 0 ] && echo "[HWS] All workspaces (including locked vaults) are valid; nothing to prune."
            ;;

        on|off)
            local v=1
            [ "$cmd" = "off" ] && v=0
            _hws_set_env "HYPERION_WS_ENABLED" "$v"
            [ "$v" -eq 0 ] && unset HWS_ACTIVE_NAME HWS_ACTIVE_MASK HWS_ACTIVE_ROOT
            _hws_sync_commands
            _hws_refresh_prompt
            printf '%s[OK]%s HWS is now globally %s.\n' "$_HWS_C_GRN" "$_HWS_C_RST" "$([ "$v" -eq 1 ] && echo ON || echo OFF)"
            ;;

        help|-h|--help)
            cat << 'EOF_HELP'
Hyperion Workspaces (hws) - Dynamic Project Shortcuts, Cloaking & Encrypted Vaults

  hws status | ls | audit               List workspaces, vault lock status & stale entries
  hws check [path]                      Check whether current or target path is bound to hws
  hws add <name> <path> [mask]          Register a standard workspace (e.g. hws add app ~/proj/app /app)
  hws add --locked <name> [mask]        Create a new AES-256-GCM encrypted project vault (gocryptfs)
  hws lock <name> [--keep-plain]        Lock an unlocked vault, OR encrypt an existing plain workspace
  hws lock --all                        Lock all currently unlocked project vaults immediately
  hws unlock <name>                     Unlock an encrypted workspace for the current terminal session
  hws passwd <name>                     Change passphrase on an encrypted workspace vault
  hws use <name>  (or type <name>)      Enter workspace (unlocks once per session if encrypted)
  hws leave [--home]                    Exit prompt cloak mode (unlocked vaults stay open this session)
  hws rename <old> <new> [new_mask]     Rename workspace shortcut and optionally update mask
  hws set-path <name> <new_path>        Relocate target directory for a standard workspace
  hws set-mask <name> <new_mask>        Change prompt path mask prefix
  hws enable|disable <name>             Enable or disable a specific workspace binding
  hws rm <name>                         Remove workspace from registry (preserves encrypted ciphertext)
  hws prune                             Remove missing entries (never prunes locked encrypted vaults)
  hws on | off                          Globally enable or disable HWS
EOF_HELP
            ;;

        *)
            echo "[HWS] Unknown subcommand: '$cmd'. Run 'hws help'."
            return 1
            ;;
    esac
}

_hws_sync_commands
