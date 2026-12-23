<div align="center">

# HYPERION

**Sovereign Off-Grid Mainframe · K'ZE SECURITY LAB**

*Enterprise-grade terminal workspace featuring a persistent 15-line TrueColor telemetry HUD, isolated `tmux` session architecture, live identity/background controls, zero-lag project path cloaking (`hws`), and one-command GitHub self-updates.*

[![Version](https://img.shields.io/badge/version-v1.1.0-6CB6FF?style=flat-square)](CHANGELOG.md)
[![CI](https://img.shields.io/github/actions/workflow/status/Adam-Kaze/hyperion/ci.yml?branch=main&label=CI&style=flat-square)](https://github.com/Adam-Kaze/hyperion/actions/workflows/ci.yml)
[![Platform](https://img.shields.io/badge/platform-WSL%203%20%7C%20WSL%202%20%7C%20Linux-56D364?style=flat-square)](#install)
[![Runtime](https://img.shields.io/badge/runtime-Bash%20%2B%20Python%203%20Stdlib-E3B341?style=flat-square)](#architecture)
[![License](https://img.shields.io/badge/license-MIT-8B949E?style=flat-square)](LICENSE)

</div>

---

![Hyperion Terminal Workspace](assets/preview.png)

## Why Hyperion

| Pillar | Capability |
| :--- | :--- |
| **Zero External Python Deps** | Built strictly on Bash + Python 3 standard library (`3.10–3.12+`) — zero PyPI supply-chain surface, instant startup. |
| **WSL 3 First, Universal Everywhere** | Native **WSL 3** (`wslc` + deterministic Windows Terminal WSL GUID matching + UTF-16 clipboard) plus zero-bloat selective installs across **WSL 2/1** and **any Linux distro** (CachyOS, Arch, Ubuntu, Debian, Kali, Fedora, openSUSE, Void, Alpine, Immutable OS) with **Bash, Zsh & Fish** adapters. |
| **Isolated `tmux` Architecture** | Runs on a dedicated `tmux -L hyperion` socket with wildcard 24-bit TrueColor (`*:RGB`) and isolated `STARSHIP_CONFIG` (`~/.config/hyperion/starship.toml`) so distro updates never break your setup. |
| **Live Zero-Friction Customization** | Change operator name (`hyperion user`), host/server (`hyperion host`), or terminal wallpaper & opacity (`hyperion bg pick`) live—no manual file editing, no `sudo`, no restarts. |
| **Self-Repairing `doctor --fix` & `apt`-Style `update`/`upgrade`** | `hyperion doctor --fix` (`hyperion repair`) re-scans distro/shell/dependencies and self-repairs config drift (e.g. Ubuntu 24.04 → 26.04 or Ubuntu → Kali/CachyOS); `hyperion update && hyperion upgrade -y` checks and installs GitHub updates cleanly with live HUD hot-reload. |
| **Encrypted Project Vaults & Stealth Mode** | Lock any `hws` project with `gocryptfs` (AES-256-GCM; unlock once per terminal session, auto-lock on exit) and hide Hyperion behind a vanilla decoy user + cryptographic auth gate (`hyperion stealth isolate`). |
| **OPSEC & Air-Gapped Ready** | Local `.env` / workspace registries never enter Git; set `HYPERION_NET_PROBE=0` for strict off-grid sessions with zero outbound probes. |

---

## Architecture

```mermaid
flowchart LR
    Shell["~/.bashrc hook"] --> Mod["~/.config/hyperion/bashrc.sh"]
    Mod --> HWS["hws.sh (Zero-Lag Path Cloaking)"]
    Mod --> Launch["hyperion-launch.sh (tmux -L hyperion)"]
    Launch --> Boot["hyperion-boot.py (60 FPS Probe)"]
    Launch --> HUD["hyperion-top.py (15-Line Telemetry HUD)"]
    Launch --> Clip["tmux-clip / hyperion-paste.sh (UTF-16 WSL & Linux)"]
    HUD --> HostMon["Windows CIM / Linux /proc + OLLAMA_HOST"]
    CLI["hyperion CLI"] --> Custom["user · host · bg · config"]
    CLI --> Ops["doctor · reload · update · uninstall"]
    Ops --> GH["GitHub Releases / main"]
```

---

## System Requirements

> Resource figures below reflect **Hyperion itself** (zero external Python dependencies). Local AI models (Ollama), Docker containers, and encrypted user vaults require additional host RAM/storage depending on your workload.

| Component | Minimum | Recommended |
| :--- | :--- | :--- |
| **OS / Platform** | Linux (Ubuntu 20.04+, Debian 11+, Arch, Fedora, openSUSE, Alpine) or Windows 10/11 with **WSL 1 / WSL 2** | **Windows 11 + WSL 3 (Ubuntu 24.04 LTS)** or modern native Linux (kernel 6.x) |
| **Shell** | `bash` 4.0+, `zsh` 5.8+, or `fish` 3.4+ | `bash` 5.2+, `zsh` 5.9+, or `fish` 3.7+ *(CachyOS default supported natively)* |
| **Python** | `python3` 3.8+ *(stdlib only)* | `python3` 3.12 *(CI-tested on 3.10–3.12)* |
| **Multiplexer** | `tmux` 3.2+ | `tmux` 3.4+ |
| **Prompt** | Optional *(falls back cleanly)* | `starship` *(auto-installed by `install.sh`)* |
| **Terminal** | 256-color terminal, `80 × 24` chars *(4-column HUD activates at `≥ 74` cols)* | 24-bit TrueColor (**Windows Terminal**, Kitty, Alacritty, WezTerm, or Ghostty), `120 × 35`+ chars |
| **Font** | Any monospace font | **JetBrainsMonoNL Nerd Font Mono** *(auto-installed by `install.sh`)* |
| **CPU** | 1 vCPU *(set `HYPERION_BOOT_ENABLED=0` on ultra-low-spec hosts)* | 2+ vCPUs *(smooth 60 FPS boot sequence)* |
| **RAM** | 128 MB free | 512 MB+ free |
| **Storage** | ~50 MB | ~200 MB *(includes Nerd Font, Starship, wallpaper & config backups)* |
| **Encrypted Vaults** | Not required for plain workspaces | `gocryptfs` + `fuse3` (`/dev/fuse` on WSL 3/2 or native Linux; containers need `--device /dev/fuse`) |
| **Clipboard & Utilities** | `curl`, `iconv` *(for UTF-16 WSL clipboard)* | `clip.exe` / `win32yank.exe` (WSL) or `wl-clipboard` / `xclip` (Linux), `lsd`, `bat`, `tree`, `git` |
| **Network** | Optional *(works fully offline with `HYPERION_NET_PROBE=0`)* | Internet access during initial install (fonts/Starship) & `hyperion update` |

*Optional third-party integrations detected automatically by Hyperion (not installed automatically): **Ollama** (local or remote via `OLLAMA_HOST`), **Docker Engine**, or **WSL 3 native containers** (`wslc.exe` / `container.exe`).*

---

## Install

```bash
git clone https://github.com/Adam-Kaze/hyperion.git
cd hyperion
chmod +x install.sh && ./install.sh
```

The interactive TrueColor TUI installer provisions everything in a single pass:

- Detects **WSL 3** (primary default, including `wslc`), **WSL 2**, **WSL 1**, or **native Linux** and installs required packages (`tmux`, `starship`, `python3`, `curl`) plus optional CLI tools (`lsd`, `bat`, `tree`, clipboard utilities) with live Braille spinners and silent logs.
- Downloads and installs **JetBrainsMonoNL Nerd Font Mono** with live progress (Windows user fonts on WSL, or `~/.local/share/fonts` on native Linux).
- On **WSL 3 / 2 / 1 (Stealth OFF)**, backs up and safely merges the **Hyperion Carbon** color scheme, font, and wallpaper (`assets/Hyperion-BG.jpg`) across all WSL profiles (including a static `"WSL"` profile for raw `wsl.exe` launches, keeping PowerShell/CMD/Git Bash spotless), creates a Start Menu **`Hyperion WSL`** shortcut (`wt.exe -p "<active_distro>"`), and optionally wires an interactive `wsl` tab-handoff wrapper in PowerShell `$PROFILE` and CMD `doskey` *(non-interactive `-u`/`-e`/`--exec`/`-l`/`--shutdown` and piped calls pass directly through to `System32\wsl.exe`; automatically removed on `hyperion stealth on` or `uninstall`)*. On **native Linux**, exports selective themes for Kitty, Alacritty, Ghostty, Konsole, WezTerm, and Foot under `~/.config/hyperion/themes/`.
  > *Note on Windows Terminal delegated tabs:* Windows Terminal cannot dynamically swap `backgroundImage` inside an already-open PowerShell or CMD tab without spawning a new `wt.exe` tab — the PowerShell/CMD handoff wrapper solves this transparently for interactive `wsl` / `wsl -d <distro>`, while raw `wsl.exe` launches fall back to the styled static `"WSL"` profile.
- Backs up existing `~/.bashrc` and `~/.config/starship.toml` under `~/.config/hyperion/backups/` and installs a delimited hook block.

### Installer Flags

```bash
./install.sh --dry-run            # Preview all steps without changing your system
./install.sh --quick              # Unattended install/update with defaults
./install.sh --user Kyle          # Pre-set operator name
./install.sh --target wsl3        # Override platform detection (auto|wsl3|wsl2|wsl1|linux)
./install.sh --shell fish         # Override active shell adapter (auto|bash|zsh|fish)
./install.sh --no-handoff         # Skip Windows Start Menu & PowerShell/CMD wsl tab handoff
./install.sh --uninstall          # Cleanly remove Hyperion and restore shell backups
```

---

## Updating, Upgrading & Self-Repairing

Hyperion cleanly separates **local diagnostics/self-repair** (`doctor` / `repair`) from **upstream repository updates** (`update` / `upgrade`), mirroring `brew doctor` + `sudo apt update && sudo apt upgrade -y`:

```bash
# Local diagnostics & self-repair (zero network)
hyperion doctor                   # Read-only health check (OS, shell, font, clipboard, Ollama, vaults)
hyperion doctor --fix             # Re-scan distro/shell/WT & auto-repair local drift (alias: hyperion repair)
hyperion repair --fix-deps        # Also install missing OS dependencies via your distro package manager

# Upstream GitHub updates (apt-style)
hyperion update                   # Fetch & check GitHub for newer releases/commits (read-only)
hyperion upgrade                  # Review & confirm installing detected updates from GitHub
hyperion upgrade -y               # Unattended upgrade (or chain: hyperion update && hyperion upgrade -y)
hyperion upgrade --force -y       # Force reinstall even if already on the latest version
```

*Safe across OS upgrades (`Ubuntu 24.04 → 26.04`), distro switches (`Ubuntu → Kali / CachyOS`), and shell switches (`bash → fish / zsh`). Works from both Git clones and standalone installs.*

---

## CLI Reference (`hyperion`)

| Command | Action |
| :--- | :--- |
| `hyperion user [<name>\|--reset]` | Change operator name live across HUD, boot splash, and Starship prompt |
| `hyperion host [<name>\|--device <n>\|--reset]` | Change `@HOST` server name or top-left `<DEVICE> · WORKSTATION` label live |
| `hyperion bg [pick\|<image>\|opacity <v>\|off\|reset]` | Pick or apply terminal wallpaper & opacity live (auto-backs up Windows Terminal `settings.json`) |
| `hyperion stealth [status\|on\|off\|encrypt\|isolate]` | Hide Hyperion behind a vanilla decoy shell & encrypted `gocryptfs` auth gate (single-user or dual-user OS isolation) |
| `hyperion login` / `hyperion lock` | Authenticate into a stealth Hyperion session, or immediately lock all vaults & engage stealth |
| `hyperion doctor [--fix\|--check]` | Read-only environment X-Ray; pass `--fix` (or `hyperion repair`) to self-repair distro/shell/terminal drift |
| `hyperion update` | Check GitHub for newer releases/commits (read-only, like `apt update`) |
| `hyperion upgrade [-y\|--force\|--full]` | Install detected updates from GitHub (`-y` skips confirmation prompt) |
| `hyperion reload` | Re-read `~/.config/hyperion/hyperion.env` and hot-restart the top HUD pane |
| `hyperion config [list\|get\|set\|edit]` | Inspect or update `~/.config/hyperion/hyperion.env` (auto-reloads HUD on `set`) |
| `hyperion hud [toggle\|on\|off]` | Toggle fullscreen workspace zoom or default HUD auto-launch |
| `hyperion uninstall [--purge]` | Cleanly remove binaries, shell hooks, and restore backups |
| `hyperion version` | Print installed SemVer release (`Hyperion v1.1.0`) |

---

## Workspaces (`hws`)

`hws` manages instant project shortcuts and masks deep filesystem paths into clean virtual prefixes (e.g., `/app/core`) with zero prompt lag. State lives locally in `~/.config/hyperion/workspaces.conf` (excluded from Git).

```bash
# Register workspaces
hws add corax ~/projects/corax /corax
hws add apni  ~/projects/apni  /apni

# Jump into a workspace and activate prompt cloaking
corax

# Audit, relocate, or clean up bindings
hws check
hws set-path corax ~/workspace/corax
hws disable apni
hws prune

# Exit cloak mode
hws leave

# Create a brand-new encrypted project vault, or encrypt an existing workspace
hws add --locked vault01 /vault01
hws lock corax                    # Encrypt existing workspace (AES-256-GCM via gocryptfs)
corax                             # Prompts passphrase ONCE per terminal session; free entry/exit after
hws lock corax                    # Manually re-lock immediately (also auto-locks when terminal closes)
hws lock --all                    # Lock every active vault immediately
hws passwd corax                  # Rotate vault passphrase
```

Run `hws help` for the complete subcommand list (`status`, `rename`, `set-mask`, `rm`, `on`, `off`, `unlock`, `passwd`).

---

## Security & Stealth Isolation

Hyperion provides two layers of cryptographic protection that work identically across **WSL 3 / 2 / 1** and **any Linux distro** (Ubuntu, Debian, Arch, Fedora, openSUSE, Alpine) with **0ms normal prompt lag**:

1. **Per-Project `gocryptfs` Vaults (`hws lock`):**
   - Encrypts both file contents and filenames (AES-256-GCM) inside an opaque `0700` directory (`~/.local/share/.sysdata/<id>`).
   - Unlock once per session when entering the project; move freely in and out during that session; automatically unmounts and removes the temporary mountpoint when the terminal closes.
2. **Hidden Operator & Decoy Shell (`hyperion stealth`):**
   - **Single-User Stealth (`hyperion stealth on` / `hyperion stealth encrypt`):** New terminals open as a 100% vanilla Linux shell with zero Hyperion TUI or trace; run `hyperion login` to authenticate via passphrase into your encrypted session.
   - **Enterprise Dual-User OS Isolation (`hyperion stealth isolate`):** Provisions a dedicated `chmod 700` hidden operator Linux account (case-sensitive, e.g. `Kaze`) with an encrypted core vault, removes all global `/etc/hyperion` & `/root/.bashrc` hooks (so `root` and decoy users stay 100% vanilla with zero traces), configures `/etc/wsl.conf` (`[user] default=<decoy>`), cleans Hyperion wallpaper/theme out of Windows Terminal defaults and all WSL profiles, and enables cryptographic login-gate + optional private `chmod 700` trigger keyword (`/usr/local/bin/<keyword>`):
     - **WSL (PowerShell):** Plain `wsl` opens the vanilla decoy user (e.g. `student`) and `wsl -u root` opens vanilla `root`; enter Hyperion via `wsl -u <Operator>` or `wsl -u <Operator> <keyword>` (e.g. `wsl -u Kaze` / `wsl -u Kaze corax`) → prompts 1x passphrase → opens a dedicated hidden-profile Windows Terminal tab with full wallpaper (0% leak to open PowerShell/CMD tabs) → exits & re-locks everything cleanly.
     - **Any Linux Distro:** Standard login opens the decoy user; enter Hyperion via `su - <Operator>` or `su - <Operator> -c <keyword>` (1x passphrase, auto-locks on exit).

---

## Keybindings

| Shortcut | Action |
| :--- | :--- |
| `Alt + Z` | Toggle fullscreen workspace (hide/show top HUD) |
| `Ctrl + C` *(during boot)* | Skip the 60 FPS boot sequence |
| Drag + `Ctrl + C` / `Enter` | Drag to highlight (stays selected on release); press `Ctrl + C` or `Enter` to copy UTF-8 safely, or `Esc` / `q` to cancel |
| Double-click / drag on HUD | Copy live metrics (such as IP address) without stealing shell focus |
| Right-click *(terminal pane)* | Auto-paste from system clipboard |
| `hyperion reload` | Hot-reload the top HUD with updated `hyperion.env` |

---

## Configuration

<details>
<summary><strong>Runtime Settings (<code>~/.config/hyperion/hyperion.env</code>)</strong></summary>

Manage via `hyperion user`, `hyperion host`, `hyperion bg`, `hyperion config set KEY VALUE`, or edit directly and run `hyperion reload`:

```env
HYPERION_USER=""
HYPERION_HOST=""
HYPERION_DEVICE=""
HYPERION_TITLE=""                   # Auto-displays "<DEVICE> · WORKSTATION" when empty
HYPERION_SUBTITLE="SOVEREIGN OFF-GRID MAINFRAME · K'ZE SECURITY LAB"

HYPERION_BOOT_ENABLED=1
HYPERION_BOOT_FPS=60
HYPERION_HUD_ENABLED=1
HYPERION_NET_PROBE=1                # Set 0 for strict air-gapped / off-grid mode

# OLLAMA_HOST="http://127.0.0.1:11434"

HYPERION_WS_ENABLED=1
HYPERION_HWS_NOTIFY=1
```

</details>

<details>
<summary><strong>Manual Windows Terminal Setup (Optional Fallback)</strong></summary>

If you ran `./install.sh --no-terminal` or prefer manual configuration:

1. Install **JetBrainsMonoNL Nerd Font Mono** on Windows.
2. Copy `assets/Hyperion-BG.jpg` to `%USERPROFILE%\Pictures\Wallpaper\Hyperion-BG.jpg`.
3. Merge `defaults` and the `Hyperion Carbon` scheme from `config/windows-terminal.template.json` into your Windows Terminal `settings.json`, replacing `<YOUR_WINDOWS_USER>` with your Windows username.

</details>

---

## Governance & Contributing

- **Changelog & Releases:** See [CHANGELOG.md](CHANGELOG.md) — versioned with SemVer starting at `v1.0.0` (source of truth: [VERSION](VERSION)).
- **Security & OPSEC Policy:** See [SECURITY.md](SECURITY.md).
- **Contributing & Release Workflow:** See [CONTRIBUTING.md](CONTRIBUTING.md).
- **License:** Released under the [MIT License](LICENSE) — © 2026 **K'ZE SECURITY LAB**.
