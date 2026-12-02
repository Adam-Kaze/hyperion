# HYPERION // Workstation Terminal Environment (v2)

Environment terminal portabel lintas-distro yang menggabungkan *workspace loader* 60 FPS, *persistent diagnostic HUD* 15 baris, manajemen *project shortcut* & OPSEC *path cloaking* (**HWS**), serta konfigurasi dinamis berbasis `.env`. Dibangun murni dengan **Bash** dan **Python 3 Standard Library** agar bebas *lag* dan berjalan di mesin spek apa pun (WSL2, Arch/CachyOS, Ubuntu/Debian/Kali, Fedora, openSUSE, hingga Alpine).

---

## Core Architecture

```text
Hyperion/
├── .githooks/pre-commit                  # Guard otomatis: blokir token, API key, & local path leak
├── .gitattributes                        # Kunci line-ending LF lintas Windows/Linux
├── .gitignore                            # Blokir file state lokal (.env, workspaces.conf, key, log)
├── assets/Hyperion-BG.jpg                # Background terminal beresolusi tinggi
├── bin/
│   ├── hyperion-boot.py                  # Workspace loader ~4.8s @ 60 FPS dengan real-time probes
│   ├── hyperion-top.py                   # Persistent 15-line read-only diagnostic HUD
│   ├── hyperion-launch.sh                # Orchestrator tmux (scroll, auto-paste, Alt+Z, read-only HUD)
│   ├── hyperion-paste.sh                 # Clipboard bridge lintas-OS (WSL2, Wayland, X11)
│   └── hyperion-reload                   # Hot-reload HUD tanpa menutup sesi terminal
├── config/
│   ├── bashrc.hyperion.sh                # Modul shell, LS_COLORS NTFS fix, & prompt resolver (0ms)
│   ├── hws.sh                            # Engine Hyperion Workspaces (CRUD + Detector + Audit)
│   ├── hyperion.env.example              # Template konfigurasi dinamis per-perangkat
│   ├── starship.toml                     # Konfigurasi prompt Starship (HYPERION_DIR)
│   └── windows-terminal.template.json    # Referensi tema Hyperion Carbon untuk Windows Terminal
└── install.sh                            # Installer otomatis lintas-distro + interactive wizard
```

### Fitur Utama
* **60 FPS Workspace Loader (`hyperion-boot.py`):** Durasi ~4,8 detik dengan *atomic sync buffer*, *cubic easing*, dan deteksi perangkat keras/jaringan nyata (OS, CPU/Thread, Kernel/RAM, Storage, IP, DNS, VPN, Ollama, Runtime). Dapat dilewati kapan saja dengan `Ctrl + C`.
* **15-Line Persistent Diagnostic HUD (`hyperion-top.py`):** Panel atas *read-only* yang menampilkan IP, latensi link, trafik `DOWN`/`UP`, CPU, RAM, disk, dan status Ollama secara *real-time* tanpa menahan fokus ketikan.
* **Tactical `tmux` UX (`hyperion-launch.sh`):** Header atas terkunci (hanya mendukung *copy*, tidak bisa di-fokus/scroll/zoom), *scrollback* 50.000 baris, seleksi teks tetap tampil sampai tekan `Ctrl + C` / `Enter`, klik kanan *auto-paste*, serta toggle *fullscreen* `Alt + Z`.
* **Dynamic `.env` & Zero Hardcoded Path:** Identitas workstation, FPS, sakelar HUD/boot, dan seluruh path proyek disimpan di `~/.config/hyperion/` (tidak pernah masuk Git).

---

## Instalasi Lintas Distro

### 1. Clone & Jalankan Installer
```bash
git clone https://github.com/Adam-Kaze/hyperion.git
cd hyperion
chmod +x install.sh
./install.sh
```

Installer akan mendeteksi *package manager* secara otomatis (`pacman`, `apt-get`, `dnf`, `zypper`, `apk`), memasang dependensi (`tmux`, `starship`, `python3`, `lsd`, `bat`, `tree`), lalu menjalankan **Interactive Wizard** untuk mengatur identitas workstation dan performa sesuai spesifikasi mesin.

Gunakan mode cepat tanpa prompt interaktif (misalnya saat update konfigurasi):
```bash
./install.sh --quick
```

Setelah selesai, muat ulang shell atau buka terminal baru:
```bash
source ~/.bashrc
```

### 2. Setup Windows Terminal (Khusus WSL2)
1. Pasang font **JetBrainsMonoNL Nerd Font Mono** di Windows.
2. Salin `assets/Hyperion-BG.jpg` ke folder gambar lokal (misal `Pictures\Wallpaper\Hyperion-BG.jpg`).
3. Buka `settings.json` Windows Terminal, lalu salin blok `defaults` dan skema warna `Hyperion Carbon` dari `config/windows-terminal.template.json`. Ganti `<YOUR_WINDOWS_USER>` dengan nama folder user Windows.

---

## Kustomisasi Dinamis (`hyperion.env`)

Edit `~/.config/hyperion/hyperion.env` kapan saja tanpa perlu menyentuh *source code* repo:

```env
HYPERION_TITLE="HYPERION // WORKSTATION"
HYPERION_SUBTITLE="SOVEREIGN OFF-GRID MAINFRAME · K'ZE SECURITY LAB"
HYPERION_LAB_NAME="K'ZE SECURITY LAB"

# Atur ke 0 pada mesin spek rendah atau sesi SSH
HYPERION_BOOT_ENABLED=1
HYPERION_BOOT_FPS=60
HYPERION_HUD_ENABLED=1

# Kontrol Hyperion Workspaces (HWS)
HYPERION_WS_ENABLED=1
HYPERION_HWS_NOTIFY=1
```

Terapkan perubahan HUD seketika tanpa restart terminal:
```bash
hyperion-reload
```

---

## Panduan Hyperion Workspaces (`hws`)

**`hws`** adalah manajer *project shortcut* dan *OPSEC prompt path cloaking* berbasis Pure Bash (0ms *prompt lag*). Saat aktif, struktur direktori panjang di layar disamarkan menjadi prefix virtual (contoh: `/corax/app/core`), dan saat berpindah direktori secara manual (`cd`), detektor pasif akan mengingatkan jika direktori tersebut masih terikat workspace aktif.

### Daftar Perintah `hws`

| Perintah | Fungsi |
| :--- | :--- |
| `hws status` / `hws ls` / `hws audit` | Tampilkan semua workspace beserta status (`ACTIVE`, `ENABLED`, `DISABLED`, `STALE/MISSING`) dan status direktori saat ini |
| `hws check [path]` | Periksa apakah direktori sekarang (atau path tertentu) masih terikat workspace HWS aktif |
| `hws add <nama> <path> [mask]` | Daftarkan workspace baru sekaligus membuat shortcut command `<nama>` |
| `<nama>` atau `hws use <nama>` | Lompat ke direktori workspace dan aktifkan mode *path cloaking* |
| `hws leave [--home]` | Keluar dari mode *cloaking* kembali ke PS1 standar (`--home` opsional untuk kembali ke `~`) |
| `hws rename <lama> <baru> [mask]` | Ubah nama command workspace (opsional sekaligus ubah mask prompt) |
| `hws set-path <nama> <path_baru>` | Perbarui target direktori jika folder proyek dipindahkan |
| `hws set-mask <nama> <mask_baru>` | Ganti prefix samaran yang tampil di prompt |
| `hws enable <nama>` / `hws disable <nama>` | Aktifkan atau nonaktifkan satu workspace spesifik |
| `hws rm <nama>` | Hapus workspace dari registry |
| `hws prune` | Bersihkan otomatis semua workspace yang direktorinya sudah dihapus/hilang (`STALE`) |
| `hws on` / `hws off` | Sakelar global untuk menyalakan atau mematikan seluruh fitur HWS |

### Contoh Alur Kerja Harian
```bash
# 1. Tambah beberapa proyek tanpa edit kode
hws add corax ~/projects/research/corax /corax
hws add apni ~/projects/apni /apni
hws add nox ~/projects/nox /nox

# 2. Masuk ke proyek dengan shortcut langsung (prompt berubah jadi /corax)
corax

# 3. Ganti nama command atau pindahkan lokasi folder
hws rename project-c corax /corax
hws set-path corax ~/workspace/corax

# 4. Audit folder yang mungkin lupa dimatikan / sudah tidak terpakai
hws check
hws disable apni
hws prune

# 5. Keluar dari mode cloaking kembali ke prompt normal
hws leave
```

---

## Shortcuts & Navigasi Terminal

| Shortcut / Aksi | Fungsi |
| :--- | :--- |
| `Alt + Z` | Toggle 100% *fullscreen* (sembunyikan / tampilkan HUD atas) |
| `Ctrl + C` *(saat loading)* | Lewati animasi *boot loader* |
| *Drag* mouse + `Ctrl + C` / `Enter` | Seleksi teks di terminal (highlight bertahan) lalu salin ke clipboard |
| `Esc` | Batalkan blok seleksi teks |
| *Double-click* / *Drag* di HUD atas | Langsung salin metrik (misal IP) ke clipboard tanpa memindahkan fokus |
| Klik kanan di terminal | *Auto-paste* langsung dari clipboard |
| `Shift` + *Drag* mouse | Seleksi teks native Windows Terminal (bypass `tmux`) |
| `hyperion-reload` | Muat ulang panel HUD atas secara *real-time* |

---

## Keamanan & OpSec Repositori

Setiap kontributor yang men-clone repo ini wajib mengaktifkan *git hook* bawaan sebelum melakukan commit:

```bash
git config core.hooksPath .githooks
git config core.autocrlf false
```

`.githooks/pre-commit` otomatis membatalkan commit apabila mendeteksi pola token/API key (`ghp_`, `github_pat_`, `sk-`, `AIza`, `AKIA`, `hf_`, `PRIVATE KEY`) atau *hardcoded local user path* pada perubahan yang di-*stage*.
