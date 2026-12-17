# Changelog

All notable changes to **Hyperion** are documented in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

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

[Unreleased]: https://github.com/Adam-Kaze/hyperion/compare/v1.0.0...HEAD
[1.0.0]: https://github.com/Adam-Kaze/hyperion/releases/tag/v1.0.0
