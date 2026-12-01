#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
QUICK_MODE=0
[[ "${1:-}" == "--quick" ]] && QUICK_MODE=1

echo "[HYPERION] Memulai instalasi..."

# Auto-detect distro package manager (skip jika --quick dan dependensi inti sudah ada)
if [ "$QUICK_MODE" -eq 0 ] || ! command -v tmux >/dev/null 2>&1 || ! command -v starship >/dev/null 2>&1; then
    if command -v pacman >/dev/null 2>&1; then
        echo "[HYPERION] Arch / CachyOS terdeteksi."
        sudo pacman -S --needed --noconfirm tmux starship lsd bat python tree wl-clipboard xclip
    elif command -v apt-get >/dev/null 2>&1; then
        echo "[HYPERION] Debian / Ubuntu / Kali terdeteksi."
        sudo apt-get update -qq
        sudo apt-get install -y tmux python3 lsd bat tree curl
        command -v starship >/dev/null 2>&1 || curl -sS https://starship.rs/install.sh | sh -s -- -y
    elif command -v dnf >/dev/null 2>&1; then
        echo "[HYPERION] Fedora / RHEL terdeteksi."
        sudo dnf install -y tmux python3 lsd bat tree curl wl-clipboard xclip
        command -v starship >/dev/null 2>&1 || curl -sS https://starship.rs/install.sh | sh -s -- -y
    elif command -v zypper >/dev/null 2>&1; then
        echo "[HYPERION] openSUSE terdeteksi."
        sudo zypper install -y tmux python3 lsd bat tree curl
        command -v starship >/dev/null 2>&1 || curl -sS https://starship.rs/install.sh | sh -s -- -y
    elif command -v apk >/dev/null 2>&1; then
        echo "[HYPERION] Alpine Linux terdeteksi."
        sudo apk add --no-cache bash tmux python3 lsd bat tree curl starship
    else
        echo "[WARN] Package manager tidak dikenali. Pastikan bash, tmux, python3, dan starship terpasang."
    fi
fi

mkdir -p "$HOME/.local/bin" "$HOME/.config/hyperion"
cp "$SCRIPT_DIR/bin/"* "$HOME/.local/bin/"
chmod +x "$HOME/.local/bin"/hyperion-*

cp "$SCRIPT_DIR/config/starship.toml" "$HOME/.config/starship.toml"
cp "$SCRIPT_DIR/config/hws.sh" "$HOME/.config/hyperion/hws.sh"
cp "$SCRIPT_DIR/config/bashrc.hyperion.sh" "$HOME/.config/hyperion/bashrc.sh"

# Buat hyperion.env jika belum ada (dengan wizard kustomisasi jika non-quick)
if [ ! -f "$HOME/.config/hyperion/hyperion.env" ]; then
    cp "$SCRIPT_DIR/config/hyperion.env.example" "$HOME/.config/hyperion/hyperion.env"
    if [ "$QUICK_MODE" -eq 0 ] && [ -t 0 ]; then
        echo ""
        read -rp "Judul Workstation [HYPERION // WORKSTATION]: " in_title
        read -rp "Nama Lab / Pemilik [K'ZE SECURITY LAB]: " in_lab
        read -rp "Aktifkan animasi boot 60 FPS? (1=Ya, 0=Tidak) [1]: " in_boot
        read -rp "Aktifkan Persistent 15-Line HUD? (1=Ya, 0=Tidak) [1]: " in_hud
        [ -n "$in_title" ] && sed -i "s|^HYPERION_TITLE=.*|HYPERION_TITLE=\"$in_title\"|" "$HOME/.config/hyperion/hyperion.env"
        [ -n "$in_lab" ] && sed -i "s|^HYPERION_LAB_NAME=.*|HYPERION_LAB_NAME=\"$in_lab\"|" "$HOME/.config/hyperion/hyperion.env"
        [ -n "$in_lab" ] && sed -i "s|K'ZE SECURITY LAB|$in_lab|g" "$HOME/.config/hyperion/hyperion.env"
        [[ "$in_boot" =~ ^[01]$ ]] && sed -i "s|^HYPERION_BOOT_ENABLED=.*|HYPERION_BOOT_ENABLED=$in_boot|" "$HOME/.config/hyperion/hyperion.env"
        [[ "$in_hud" =~ ^[01]$ ]] && sed -i "s|^HYPERION_HUD_ENABLED=.*|HYPERION_HUD_ENABLED=$in_hud|" "$HOME/.config/hyperion/hyperion.env"
    fi
fi

touch "$HOME/.config/hyperion/workspaces.conf"

# Bersihkan blok Hyperion lama dari ~/.bashrc lalu pasang 1 hook modular
sed -i '/# === HYPERION PERSISTENT HUD ===/,$d' "$HOME/.bashrc"
sed -i '/# === HYPERION WORKSTATION ===/,$d' "$HOME/.bashrc"
cat << 'EOF_HOOK' >> "$HOME/.bashrc"

# === HYPERION WORKSTATION ===
[ -f "$HOME/.config/hyperion/bashrc.sh" ] && source "$HOME/.config/hyperion/bashrc.sh"
EOF_HOOK

echo "[HYPERION] Instalasi selesai! Jalankan 'source ~/.bashrc' atau buka terminal baru."
