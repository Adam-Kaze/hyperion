# === HYPERION WORKSPACES (hws) ENGINE ===
HWS_CONF_DIR="$HOME/.config/hyperion"
HWS_ENV_FILE="$HWS_CONF_DIR/hyperion.env"
HWS_REG_FILE="$HWS_CONF_DIR/workspaces.conf"

_HWS_C_RST=$'\033[0m'
_HWS_C_DIM=$'\033[38;2;110;118;129m'
_HWS_C_WHT=$'\033[1;38;2;240;246;252m'
_HWS_C_BLU=$'\033[38;2;108;182;255m'
_HWS_C_GRN=$'\033[38;2;86;211;100m'
_HWS_C_AMB=$'\033[38;2;227;179;65m'
_HWS_C_RED=$'\033[38;2;248;81;73m'

_hws_ensure_files() {
    mkdir -p "$HWS_CONF_DIR"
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
        hws|cd|ls|ll|la|rm|mv|cp|cat|git|sudo|exit|clear|tmux|ssh|python|python3|bash|sh)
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

# Sinkronkan shortcut command langsung di shell aktif (0ms overhead)
_hws_sync_commands() {
    _hws_ensure_files
    local old_cmd
    for old_cmd in ${_HWS_REGISTERED_CMDS:-}; do
        unset -f "$old_cmd" 2>/dev/null || true
    done
    _HWS_REGISTERED_CMDS=""

    local w_name w_mask w_path w_en
    while IFS='|' read -r w_name w_mask w_path w_en; do
        [[ -z "$w_name" || "$w_name" == \#* ]] && continue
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

# Deteksi apakah suatu path terikat oleh workspace di registry
_hws_detect_path() {
    local target="$1"
    local best_name="" best_mask="" best_path="" best_en="" best_len=0
    local w_name w_mask w_path w_en
    while IFS='|' read -r w_name w_mask w_path w_en; do
        [[ -z "$w_name" || "$w_name" == \#* ]] && continue
        if [ "$target" = "$w_path" ] || [[ "$target" == "$w_path/"* ]]; then
            if [ "${#w_path}" -gt "$best_len" ]; then
                best_name="$w_name"
                best_mask="$w_mask"
                best_path="$w_path"
                best_en="$w_en"
                best_len="${#w_path}"
            fi
        fi
    done < "$HWS_REG_FILE"

    if [ -n "$best_name" ]; then
        printf '%s|%s|%s|%s\n' "$best_name" "$best_mask" "$best_path" "$best_en"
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
                IFS='|' read -r cn cm cp ce <<< "$cur_hit"
                if [ "$ce" = "1" ]; then
                    printf '%sCurrent Dir:%s Terikat ke workspace aktif %s%s%s (%s%s%s)\n' \
                        "$_HWS_C_DIM" "$_HWS_C_RST" "$_HWS_C_WHT" "$cn" "$_HWS_C_RST" "$_HWS_C_BLU" "$cm" "$_HWS_C_RST"
                else
                    printf '%sCurrent Dir:%s Terdaftar di %s%s%s (status: OFF)\n' \
                        "$_HWS_C_DIM" "$_HWS_C_RST" "$_HWS_C_WHT" "$cn" "$_HWS_C_RST"
                fi
            else
                printf '%sCurrent Dir:%s Tidak terikat workspace HWS mana pun.\n' "$_HWS_C_DIM" "$_HWS_C_RST"
            fi

            printf '\n%s%-16s %-18s %-14s %s%s\n' "$_HWS_C_DIM" "COMMAND" "MASK" "STATUS" "DIRECTORY" "$_HWS_C_RST"
            printf '%s------------------------------------------------------------------------------%s\n' "$_HWS_C_DIM" "$_HWS_C_RST"

            local count=0 stale=0 w_name w_mask w_path w_en st_txt
            while IFS='|' read -r w_name w_mask w_path w_en; do
                [[ -z "$w_name" || "$w_name" == \#* ]] && continue
                count=$((count + 1))
                if [ ! -d "$w_path" ]; then
                    st_txt="${_HWS_C_RED}STALE/MISSING${_HWS_C_RST}"
                    stale=$((stale + 1))
                elif [ "${HYPERION_WS_ENABLED:-1}" != "1" ] || [ "$w_en" != "1" ]; then
                    st_txt="${_HWS_C_DIM}DISABLED     ${_HWS_C_RST}"
                elif [ "${HWS_ACTIVE_NAME:-}" = "$w_name" ]; then
                    st_txt="${_HWS_C_GRN}ACTIVE       ${_HWS_C_RST}"
                else
                    st_txt="${_HWS_C_BLU}ENABLED      ${_HWS_C_RST}"
                fi
                printf '%-16s %-18s %s  %s\n' "$w_name" "$w_mask" "$st_txt" "$w_path"
            done < "$HWS_REG_FILE"

            if [ "$count" -eq 0 ]; then
                printf '%s(Belum ada workspace. Tambah dengan: hws add <nama> <path> [mask])%s\n' "$_HWS_C_DIM" "$_HWS_C_RST"
            fi
            if [ "$stale" -gt 0 ]; then
                printf '\n%s[!] Ditemukan %d direktori hilang (STALE). Jalankan "hws prune" untuk membersihkan.%s\n' \
                    "$_HWS_C_AMB" "$stale" "$_HWS_C_RST"
            fi
            printf '\n'
            ;;

        check)
            local target
            target=$(_hws_norm_path "${1:-$PWD}")
            local hit
            if hit=$(_hws_detect_path "$target"); then
                IFS='|' read -r wn wm wp we <<< "$hit"
                if [ "$we" = "1" ]; then
                    printf '%s[DETECTED - ACTIVE]%s %s\n  Workspace : %s%s%s\n  Mask      : %s%s%s\n  Root Path : %s\n  Tip       : Ketik %shws disable %s%s atau %shws rm %s%s jika tidak diperlukan lagi.\n' \
                        "$_HWS_C_AMB" "$_HWS_C_RST" "$target" \
                        "$_HWS_C_WHT" "$wn" "$_HWS_C_RST" \
                        "$_HWS_C_BLU" "$wm" "$_HWS_C_RST" \
                        "$wp" \
                        "$_HWS_C_WHT" "$wn" "$_HWS_C_RST" \
                        "$_HWS_C_WHT" "$wn" "$_HWS_C_RST"
                else
                    printf '%s[DETECTED - DISABLED]%s %s terdaftar di "%s" namun sedang nonaktif (OFF).\n' \
                        "$_HWS_C_DIM" "$_HWS_C_RST" "$target" "$wn"
                fi
            else
                printf '%s[CLEAN]%s %s tidak terikat workspace HWS mana pun.\n' "$_HWS_C_GRN" "$_HWS_C_RST" "$target"
            fi
            ;;

        add)
            local name="$1" raw_path="$2" raw_mask="${3:-/$1}"
            if [ -z "$name" ] || [ -z "$raw_path" ]; then
                echo "Usage: hws add <nama_command> <path_direktori> [mask_prompt]"
                return 1
            fi
            if ! _hws_valid_name "$name"; then
                echo "[ERROR] Nama '$name' tidak valid atau bentrok dengan command sistem."
                return 1
            fi
            local norm_p norm_m
            norm_p=$(_hws_norm_path "$raw_path")
            if [ ! -d "$norm_p" ]; then
                echo "[ERROR] Direktori tidak ditemukan: $norm_p"
                return 1
            fi
            norm_m=$(_hws_norm_mask "$raw_mask")

            if grep -q "^${name}|" "$HWS_REG_FILE" 2>/dev/null; then
                echo "[ERROR] Workspace '$name' sudah ada. Gunakan 'hws set-path' atau 'hws rename'."
                return 1
            fi

            printf '%s|%s|%s|1\n' "$name" "$norm_m" "$norm_p" >> "$HWS_REG_FILE"
            _hws_sync_commands
            printf '%s[OK]%s Workspace %s%s%s ditambahkan (%s -> %s%s%s).\n' \
                "$_HWS_C_GRN" "$_HWS_C_RST" "$_HWS_C_WHT" "$name" "$_HWS_C_RST" "$norm_p" "$_HWS_C_BLU" "$norm_m" "$_HWS_C_RST"
            ;;

        use)
            local target_name="$1"
            if [ -z "$target_name" ]; then
                echo "Usage: hws use <nama_workspace>"
                return 1
            fi
            if [ "${HYPERION_WS_ENABLED:-1}" != "1" ]; then
                echo "[HWS] Fitur sedang OFF secara global. Aktifkan dengan: hws on"
                return 1
            fi
            local line
            line=$(grep "^${target_name}|" "$HWS_REG_FILE" | head -n1)
            if [ -z "$line" ]; then
                echo "[ERROR] Workspace '$target_name' tidak ditemukan."
                return 1
            fi
            IFS='|' read -r wn wm wp we <<< "$line"
            if [ "$we" != "1" ]; then
                echo "[HWS] Workspace '$wn' sedang DISABLED. Aktifkan dengan: hws enable $wn"
                return 1
            fi
            if [ ! -d "$wp" ]; then
                echo "[ERROR] Direktori '$wp' sudah tidak ada! Update dengan 'hws set-path $wn <path>' atau 'hws rm $wn'."
                return 1
            fi
            export HWS_ACTIVE_NAME="$wn"
            export HWS_ACTIVE_MASK="$wm"
            export HWS_ACTIVE_ROOT="$wp"
            _HWS_LAST_WARN_DIR="$wp"
            cd "$wp" || return 1
            ;;

        leave|exit)
            unset HWS_ACTIVE_NAME HWS_ACTIVE_MASK HWS_ACTIVE_ROOT
            _HWS_LAST_WARN_DIR=""
            if [ "${1:-}" = "--home" ]; then
                cd "$HOME" || true
            fi
            printf '%s[HWS]%s Mode cloaking dinonaktifkan untuk sesi ini (kembali ke PS1 normal).\n' "$_HWS_C_DIM" "$_HWS_C_RST"
            ;;

        enable|disable)
            local target_name="$1"
            local new_state=1
            [ "$cmd" = "disable" ] && new_state=0
            if [ -z "$target_name" ]; then
                echo "Usage: hws $cmd <nama_workspace>"
                return 1
            fi
            local tmp found=0 w_name w_mask w_path w_en
            tmp=$(mktemp)
            while IFS='|' read -r w_name w_mask w_path w_en; do
                if [ "$w_name" = "$target_name" ]; then
                    printf '%s|%s|%s|%s\n' "$w_name" "$w_mask" "$w_path" "$new_state" >> "$tmp"
                    found=1
                else
                    printf '%s|%s|%s|%s\n' "$w_name" "$w_mask" "$w_path" "$w_en" >> "$tmp"
                fi
            done < "$HWS_REG_FILE"
            if [ "$found" -eq 0 ]; then
                rm -f "$tmp"
                echo "[ERROR] Workspace '$target_name' tidak ditemukan."
                return 1
            fi
            mv "$tmp" "$HWS_REG_FILE"
            if [ "$new_state" -eq 0 ] && [ "${HWS_ACTIVE_NAME:-}" = "$target_name" ]; then
                unset HWS_ACTIVE_NAME HWS_ACTIVE_MASK HWS_ACTIVE_ROOT
            fi
            _hws_sync_commands
            printf '%s[OK]%s Workspace %s%s%s sekarang %s.\n' \
                "$_HWS_C_GRN" "$_HWS_C_RST" "$_HWS_C_WHT" "$target_name" "$_HWS_C_RST" "$([ "$new_state" -eq 1 ] && echo ENABLED || echo DISABLED)"
            ;;

        rename)
            local old_n="$1" new_n="$2" new_m="$3"
            if [ -z "$old_n" ] || [ -z "$new_n" ]; then
                echo "Usage: hws rename <nama_lama> <nama_baru> [mask_baru]"
                return 1
            fi
            if ! _hws_valid_name "$new_n"; then
                echo "[ERROR] Nama baru '$new_n' tidak valid atau bentrok dengan command sistem."
                return 1
            fi
            if grep -q "^${new_n}|" "$HWS_REG_FILE" 2>/dev/null; then
                echo "[ERROR] Nama '$new_n' sudah dipakai workspace lain."
                return 1
            fi
            local tmp found=0 w_name w_mask w_path w_en final_m
            tmp=$(mktemp)
            while IFS='|' read -r w_name w_mask w_path w_en; do
                if [ "$w_name" = "$old_n" ]; then
                    final_m="$w_mask"
                    [ -n "$new_m" ] && final_m=$(_hws_norm_mask "$new_m")
                    printf '%s|%s|%s|%s\n' "$new_n" "$final_m" "$w_path" "$w_en" >> "$tmp"
                    found=1
                    if [ "${HWS_ACTIVE_NAME:-}" = "$old_n" ]; then
                        export HWS_ACTIVE_NAME="$new_n"
                        export HWS_ACTIVE_MASK="$final_m"
                    fi
                else
                    printf '%s|%s|%s|%s\n' "$w_name" "$w_mask" "$w_path" "$w_en" >> "$tmp"
                fi
            done < "$HWS_REG_FILE"
            if [ "$found" -eq 0 ]; then
                rm -f "$tmp"
                echo "[ERROR] Workspace '$old_n' tidak ditemukan."
                return 1
            fi
            mv "$tmp" "$HWS_REG_FILE"
            unset -f "$old_n" 2>/dev/null || true
            _hws_sync_commands
            printf '%s[OK]%s Workspace %s -> %s%s%s berhasil diubah.\n' "$_HWS_C_GRN" "$_HWS_C_RST" "$old_n" "$_HWS_C_WHT" "$new_n" "$_HWS_C_RST"
            ;;

        set-path)
            local target_name="$1" raw_p="$2"
            if [ -z "$target_name" ] || [ -z "$raw_p" ]; then
                echo "Usage: hws set-path <nama_workspace> <path_baru>"
                return 1
            fi
            local norm_p
            norm_p=$(_hws_norm_path "$raw_p")
            if [ ! -d "$norm_p" ]; then
                echo "[ERROR] Direktori tidak ditemukan: $norm_p"
                return 1
            fi
            local tmp found=0 w_name w_mask w_path w_en
            tmp=$(mktemp)
            while IFS='|' read -r w_name w_mask w_path w_en; do
                if [ "$w_name" = "$target_name" ]; then
                    printf '%s|%s|%s|%s\n' "$w_name" "$w_mask" "$norm_p" "$w_en" >> "$tmp"
                    found=1
                    [ "${HWS_ACTIVE_NAME:-}" = "$target_name" ] && export HWS_ACTIVE_ROOT="$norm_p"
                else
                    printf '%s|%s|%s|%s\n' "$w_name" "$w_mask" "$w_path" "$w_en" >> "$tmp"
                fi
            done < "$HWS_REG_FILE"
            if [ "$found" -eq 0 ]; then
                rm -f "$tmp"
                echo "[ERROR] Workspace '$target_name' tidak ditemukan."
                return 1
            fi
            mv "$tmp" "$HWS_REG_FILE"
            printf '%s[OK]%s Path %s%s%s diperbarui ke %s.\n' "$_HWS_C_GRN" "$_HWS_C_RST" "$_HWS_C_WHT" "$target_name" "$_HWS_C_RST" "$norm_p"
            ;;

        set-mask)
            local target_name="$1" raw_m="$2"
            if [ -z "$target_name" ] || [ -z "$raw_m" ]; then
                echo "Usage: hws set-mask <nama_workspace> <mask_baru>"
                return 1
            fi
            local norm_m
            norm_m=$(_hws_norm_mask "$raw_m")
            local tmp found=0 w_name w_mask w_path w_en
            tmp=$(mktemp)
            while IFS='|' read -r w_name w_mask w_path w_en; do
                if [ "$w_name" = "$target_name" ]; then
                    printf '%s|%s|%s|%s\n' "$w_name" "$norm_m" "$w_path" "$w_en" >> "$tmp"
                    found=1
                    [ "${HWS_ACTIVE_NAME:-}" = "$target_name" ] && export HWS_ACTIVE_MASK="$norm_m"
                else
                    printf '%s|%s|%s|%s\n' "$w_name" "$w_mask" "$w_path" "$w_en" >> "$tmp"
                fi
            done < "$HWS_REG_FILE"
            if [ "$found" -eq 0 ]; then
                rm -f "$tmp"
                echo "[ERROR] Workspace '$target_name' tidak ditemukan."
                return 1
            fi
            mv "$tmp" "$HWS_REG_FILE"
            printf '%s[OK]%s Mask %s%s%s diperbarui ke %s%s%s.\n' "$_HWS_C_GRN" "$_HWS_C_RST" "$_HWS_C_WHT" "$target_name" "$_HWS_C_RST" "$_HWS_C_BLU" "$norm_m" "$_HWS_C_RST"
            ;;

        rm|remove|del)
            local target_name="$1"
            if [ -z "$target_name" ]; then
                echo "Usage: hws rm <nama_workspace>"
                return 1
            fi
            local tmp found=0 w_name w_mask w_path w_en
            tmp=$(mktemp)
            while IFS='|' read -r w_name w_mask w_path w_en; do
                if [ "$w_name" = "$target_name" ]; then
                    found=1
                else
                    printf '%s|%s|%s|%s\n' "$w_name" "$w_mask" "$w_path" "$w_en" >> "$tmp"
                fi
            done < "$HWS_REG_FILE"
            if [ "$found" -eq 0 ]; then
                rm -f "$tmp"
                echo "[ERROR] Workspace '$target_name' tidak ditemukan."
                return 1
            fi
            mv "$tmp" "$HWS_REG_FILE"
            unset -f "$target_name" 2>/dev/null || true
            [ "${HWS_ACTIVE_NAME:-}" = "$target_name" ] && unset HWS_ACTIVE_NAME HWS_ACTIVE_MASK HWS_ACTIVE_ROOT
            _hws_sync_commands
            printf '%s[OK]%s Workspace %s%s%s dihapus dari registry.\n' "$_HWS_C_GRN" "$_HWS_C_RST" "$_HWS_C_WHT" "$target_name" "$_HWS_C_RST"
            ;;

        prune)
            local tmp removed=0 w_name w_mask w_path w_en
            tmp=$(mktemp)
            while IFS='|' read -r w_name w_mask w_path w_en; do
                [[ -z "$w_name" || "$w_name" == \#* ]] && continue
                if [ -d "$w_path" ]; then
                    printf '%s|%s|%s|%s\n' "$w_name" "$w_mask" "$w_path" "$w_en" >> "$tmp"
                else
                    printf '%s[PRUNED]%s %s (%s)\n' "$_HWS_C_AMB" "$_HWS_C_RST" "$w_name" "$w_path"
                    unset -f "$w_name" 2>/dev/null || true
                    removed=$((removed + 1))
                fi
            done < "$HWS_REG_FILE"
            mv "$tmp" "$HWS_REG_FILE"
            _hws_sync_commands
            [ "$removed" -eq 0 ] && echo "[HWS] Semua direktori workspace valid, tidak ada yang perlu dibersihkan."
            ;;

        on|off)
            local v=1
            [ "$cmd" = "off" ] && v=0
            _hws_set_env "HYPERION_WS_ENABLED" "$v"
            [ "$v" -eq 0 ] && unset HWS_ACTIVE_NAME HWS_ACTIVE_MASK HWS_ACTIVE_ROOT
            _hws_sync_commands
            printf '%s[OK]%s Fitur HWS sekarang %s secara global.\n' "$_HWS_C_GRN" "$_HWS_C_RST" "$([ "$v" -eq 1 ] && echo ON || echo OFF)"
            ;;

        help|-h|--help)
            cat << 'EOF_HELP'
Hyperion Workspaces (hws) - Dynamic Project Shortcut, Cloaking & Detector

  hws status | ls | audit               Lihat semua workspace, status aktif & folder hilang (STALE)
  hws check [path]                      Cek apakah direktori sekarang / path tertentu masih terikat hws
  hws add <nama> <path> [mask]          Tambah workspace baru (contoh: hws add apni ~/proj/apni /apni)
  hws use <nama>  (atau ketik <nama>)   Masuk ke direktori workspace & aktifkan cloaking prompt
  hws leave [--home]                    Keluar dari mode cloaking kembali ke PS1 normal
  hws rename <lama> <baru> [mask_baru]  Ganti nama command & opsional ganti mask prompt
  hws set-path <nama> <path_baru>       Pindahkan target direktori workspace
  hws set-mask <nama> <mask_baru>       Ganti prefix samaran di prompt
  hws enable|disable <nama>             Aktifkan / nonaktifkan workspace tertentu
  hws rm <nama>                         Hapus workspace dari registry
  hws prune                             Hapus otomatis semua workspace yang direktorinya sudah hilang
  hws on | off                          Aktifkan / matikan seluruh fitur HWS secara global
EOF_HELP
            ;;

        *)
            echo "[HWS] Subcommand tidak dikenal: '$cmd'. Jalankan 'hws help'."
            return 1
            ;;
    esac
}

exit-c() { hws leave --home; }

_hws_sync_commands
