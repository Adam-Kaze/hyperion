# Changelog

All notable changes to **Hyperion** are documented in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [1.1.0] - 2026-12-23

Universal Multi-Distro Selective Installer, Strict CLI Separation, Unified Same-Tab Session-Scoped Live Background & Multi-User/Root Support.

### Added

- **Multi-Shell Native Adapters (`config/bashrc.hyperion.sh`, `config/zshrc.hyperion.sh`, `config/hyperion.fish`):**
  - Full first-class support for **Bash**, **Zsh** (Kali/Garuda/Arch), and **Fish** (CachyOS default!) with identical 0ms prompt path cloaking (`HYPERION_DIR`), `hws` shortcuts/vaults, live identity sync, and zero-trace stealth exit.
  - Selective deployment via `--shell auto|bash|zsh|fish`: installer deploys **only** the active shell adapter and platform binaries (skips Windows `tmux-clip` on Native Linux; skips Linux desktop theme dir on WSL) for 0 KB extra RAM overhead.
- **Strict CLI Separation (`bin/hyperion`):**
  - `hyperion doctor` — pure read-only environment X-Ray diagnostics (now also flags live OS/distro/shell drift).
  - `hyperion doctor --fix` *(alias `hyperion repair [--check|--fix-deps|--full]`)* — dedicated zero-network local environment sync & self-repair engine (handles `Ubuntu 24.04 -> 26.04`, `Ubuntu -> Kali/CachyOS`, `bash -> fish/zsh`, permissions, Starship isolation, and terminal reconfig).
  - `hyperion update` — pure read-only GitHub upstream check (mirrors `sudo apt update`; never mutates local configs).
  - `hyperion upgrade [-y|--force|--full]` — installs detected upstream updates with an interactive confirmation prompt (or unattended `-y`), supporting `hyperion update && hyperion upgrade -y` while preserving `hyperion.env`, vaults, and stealth isolation.
- **Unified Same-Tab Session-Scoped Live Background (`bin/hyperion-launch.sh`, `bin/hyperion`, `bin/hyperion-installer.py`):**
  - Keeps Windows Terminal `settings.json` clean at rest (PowerShell, CMD, and decoy WSL stay 100% vanilla black with zero leaked wallpaper).
  - On Hyperion launch in **the same tab** (whether via `wsl` from PowerShell/CMD/Start Menu, `wsl -u root`, or `wsl -u <Operator>` after passphrase), activates `Hyperion-BG.jpg` (default opacity **`0.28` / `28%`**) + `Hyperion Carbon` live in `<15 ms` via cached Windows paths with multi-tab session refcounting, and restores exact pre-session defaults + wipes scrollback on `exit`.
  - Automatically cleans any legacy PowerShell/CMD/Start Menu handoff wrappers or orphaned profiles during `hyperion doctor --fix`, `hyperion stealth on`, or `uninstall`.
- **Mode Stealth OFF Multi-User & `root` Support (`bin/hyperion-installer.py`, `bin/hyperion-launch.sh`):**
  - Installs root-owned shared runtime (`/usr/local/bin/hyperion*` + `/etc/hyperion/`, `root:root`, `chmod 755`/`644`) with strictly TTY-guarded hooks in `/etc/bash.bashrc` and `/root/.bashrc` so `wsl -u root` and other WSL accounts load Hyperion cleanly without touching `/home/<operator>`.
  - Automatically removes all `/etc/hyperion` and `/root/.bashrc` hooks when Stealth Mode is enabled (zero OPSEC traces).
- **Lean Case-Sensitive Stealth Auth Gate (`bin/hyperion-gate`, `bin/hyperion`):**
  - Full case-sensitive operator verification (`Kaze` ≠ `kaze`) supporting both direct `wsl -u <Operator>` login-gate and `wsl -u <Operator> <keyword>` right inside the same tab, with automatic vault lock & clean exit.
- **Native Linux Terminal Themes & Void/Immutable OS Support (`bin/hyperion-installer.py`, `install.sh`):**
  - Added selective themes for **Konsole** (KDE/CachyOS), **WezTerm**, and **Foot** alongside Kitty, Alacritty, and Ghostty, plus live Kitty background reload in `hyperion bg`.
  - Added `xbps-install` (Void Linux) support, rolling-release-safe `pacman` handling (zero partial upgrades), and graceful user-space mode for Immutable OSes (Fedora Silverblue, Bazzite, SteamOS, NixOS).

### Fixed

- **Clean Session-Scoped Background & Backups:** Eliminated fragile static multi-distro profile matching conflicts in favor of instant session-scoped activation/restore in the same tab (works identically across `Ubuntu-24.04`, `Ubuntu-26.04`, `Kali`, `PowerShell`, `CMD`, and `wsl.exe` launchers), backing up `settings.json` (`settings.json.hyperion-orig` + capped 5 snapshots) and `Hyperion-BG.jpg` before any overwrite.
- **Starship `scan_timeout` Warning When Launching WSL from Windows System Folders:** Auto-switches cwd to `$HOME` when starting from `/mnt/<drive>/Windows/...` (e.g. Admin PowerShell `C:\Windows\System32`) or root `/mnt/<drive>/Users/<user>` (preserving deeper Windows project folders), raises `scan_timeout` to `30` ms, and exports `STARSHIP_LOG=error` across Bash/Zsh/Fish.
- **Zero-Mutation Starship Isolation:** Moved Hyperion's Starship config to `~/.config/hyperion/starship.toml` via session-scoped `STARSHIP_CONFIG` so distro-managed `~/.config/starship.toml` files (CachyOS/Garuda) are never overwritten or broken on distro upgrades.
- **Cross-Distro Runtime Probes & TrueColor:** Replaced Debian-specific `hostname -I` dependency with distro-agnostic `ip -4 addr` + stdlib UDP socket probe (works off-grid & on Arch/CachyOS/Alpine); prioritized live hostname over `install.meta`; expanded `tmux` TrueColor to `,*:Tc` / `,*:RGB` for all modern terminals; added Wayland (`WAYLAND_DISPLAY`) vs X11 (`DISPLAY`) clipboard awareness (`wl-clipboard` → `xclip` → `xsel`); added `eza` → `lsd` → GNU `ls` → POSIX/BusyBox `ls` fallback chain.
- **Multi-Profile Stealth Strip:** `strip_wt_background()` now cleans `profiles.defaults`, temporary hidden stealth profiles, and all WSL profiles across multi-distro `settings.json` setups while preserving unrelated custom non-WSL backgrounds.

## [1.0.0] - 2026-12-18

Initial enterprise release of **Hyperion — Sovereign Off-Grid Mainframe** by **K'ZE SECURITY LAB**.

### Added

- **Persistent 15-Line Telemetry HUD (`bin/hyperion-top.py`):**
  - 4-column live diagnostic grid (`NETWORK`, `TRAFFIC`, `COMPUTE`, `STORAGE & AI`) with responsive narrow-terminal layouts.
  - Dynamic host device header (`<DEVICE> · WORKSTATION`) eliminating title duplication with the metallic `HYPERION` wordmark.
  - Real-time Windows host CPU/RAM/NIC telemetry on WSL with auto-restart supervision and `Hyper-V|WSL` virtual switch filtering.
  - Native `OLLAMA_HOST` endpoint detection and strict off-grid mode (`HYPERION_NET_PROBE=0`).
- **60 FPS Boot Sequence (`bin/hyperion-boot.py`):**
  - Synchronized TrueColor 5-phase boot animation with hardware/runtime verification (`WSL 3` / `WSL 2` / `WSL 1` / native Linux, Docker + `wslc` container runtime) and seamless collapse into the 15-line HUD.
- **Unified `hyperion` CLI (`bin/hyperion`):**
  - `hyperion user` — live operator display name switching across HUD, boot splash, and Starship prompt.
  - `hyperion host` — live host/server (`@HOST`) and top-left workstation device renaming without mutating `/etc/hostname`.
  - `hyperion bg` — live background image picker (`pick` via Windows Explorer / Linux GUI), direct path support, opacity tuning, `off`, and `reset` with automatic `settings.json` backups.
  - `hyperion update` / `upgrade` — GitHub self-updater (`--check`, `--full`, `--force`) supporting both Git clones and standalone release tarball downloads with path-traversal protection.
  - `hyperion doctor`, `hyperion reload`, `hyperion config`, `hyperion hud`, `hyperion uninstall`, and `hyperion version`.
- **WSL 3 Primary & Cross-Platform Provisioner (`install.sh`, `bin/hyperion-installer.py`, `uninstall.sh`):**
  - TrueColor TUI installer with Braille spinners, real download progress bars, silent install logs, `--dry-run`, `--quick`, and `--target auto|wsl3|wsl2|wsl1|linux`.
  - Automated installation of `JetBrainsMonoNL Nerd Font Mono`, wallpaper `Hyperion-BG.jpg`, and JSONC-safe Windows Terminal `Hyperion Carbon` theme merging (plus exported themes for Kitty, Alacritty, and Ghostty on native Linux).
  - Delimited `~/.bashrc` hook patching with automatic timestamped backups and clean reversible uninstallation.
- **Isolated `tmux` Session & Portable UTF-8 Clipboard (`bin/hyperion-launch.sh`, `bin/tmux-clip`, `bin/hyperion-paste.sh`):**
  - Dedicated `tmux -L hyperion` server socket preventing keybinding collisions with personal `tmux` sessions.
  - Portable UTF-16 clipboard wrapper (`tmux-clip`) eliminating Windows CP437 mojibake on box-drawing/Unicode text.
  - Persistent drag-selection in the main shell pane (copies only on explicit `Ctrl+C`/`Enter`, cancels on `Esc`/`q`).
- **Hyperion Workspaces (`hws`) & Encrypted Vaults (`config/hws.sh`, `bin/hyperion-vault`):**
  - Zero-lag project shortcuts, prompt path cloaking (`HYPERION_DIR`), passive bound-directory notices, and comment-safe registry management.
  - Per-project AES-256-GCM encryption via `gocryptfs` (`hws add --locked`, `hws lock`, `hws unlock`, `hws lock --all`, `hws passwd`) with 1x-per-session unlock and automatic unmount on session exit.
- **Stealth Mode & Dual-User OS Isolation (`bin/hyperion-gate`, `hyperion stealth` / `lock` / `login`):**
  - Single-user vanilla decoy shell (`HYPERION_STEALTH=1`) and guided dual-user `chmod 700` isolation (`hyperion stealth isolate`) across WSL 3/2/1 and all Linux distros, backed by an encrypted `gocryptfs` core vault and cryptographic auth gate.
- **Enterprise CI/CD & Repository Governance:**
  - GitHub Actions CI pipeline (Bash syntax, Python 3.10–3.12 matrix, TOML/JSON validation, LF audit, installer dry-run, secret/path leak checks) and automated SemVer Release workflow (`v*.*.*`).

[Unreleased]: https://github.com/Adam-Kaze/hyperion/compare/v1.1.0...HEAD
[1.1.0]: https://github.com/Adam-Kaze/hyperion/compare/v1.0.0...v1.1.0
[1.0.0]: https://github.com/Adam-Kaze/hyperion/releases/tag/v1.0.0
