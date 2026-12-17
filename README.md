# Hyperion

Portable terminal workspace built primarily for **WSL 3** (with full compatibility across **WSL 2**, **WSL 1**, and **native Linux**), featuring a persistent 15-line telemetry HUD, isolated `tmux` session layer, and zero-lag project path cloaking (`hws`), written strictly with Bash and the Python 3 standard library.

![Hyperion Terminal](assets/preview.png)

## Install

```bash
git clone https://github.com/Adam-Kaze/hyperion.git
cd hyperion
chmod +x install.sh && ./install.sh
```

The interactive TUI installer automatically handles everything in one pass:

- Automatically detects **WSL 3** (primary default, including native `wslc` container awareness), **WSL 2**, **WSL 1**, or **native Linux** (`pacman`, `apt-get`, `dnf`, `zypper`, or `apk`) and installs required core packages (`tmux`, `starship`, `python3`, `curl`) plus optional tools (`lsd`, `bat`, `tree`, clipboard utilities) with clean spinners and silent logs.
- Downloads and installs **JetBrainsMonoNL Nerd Font Mono** with live progress (to Windows user fonts on WSL 3/2/1, or `~/.local/share/fonts` on native Linux).
- On **WSL 3 / 2 / 1**, safely backs up and merges the **Hyperion Carbon** color scheme, font, and wallpaper (`assets/Hyperion-BG.jpg`) into Windows Terminal `settings.json`. On **native Linux**, exports ready-to-include theme files for Kitty, Alacritty, and Ghostty under `~/.config/hyperion/themes/`.
- Backs up your existing `~/.bashrc` and `~/.config/starship.toml` under `~/.config/hyperion/backups/` and wires a cleanly delimited hook block.

Useful installer flags:

```bash
./install.sh --dry-run            # Preview all steps without changing your system
./install.sh --quick              # Non-interactive install/update using defaults
./install.sh --user Kyle          # Pre-set operator name for the HUD header
./install.sh --target wsl3        # Override detected platform (auto|wsl3|wsl2|wsl1|linux)
./install.sh --uninstall          # Cleanly remove Hyperion and restore shell configs
```

## Usage

### Hyperion CLI (`hyperion`)

| Command | Action |
| :--- | :--- |
| `hyperion doctor` | Check Python, `tmux`, Starship, Nerd Font, clipboard, TrueColor, Ollama, and `hws` health |
| `hyperion reload` | Re-read `~/.config/hyperion/hyperion.env` and hot-restart the top HUD pane |
| `hyperion config [list\|get\|set\|edit]` | View or update runtime settings (auto-reloads HUD on `set`) |
| `hyperion hud [toggle\|on\|off]` | Toggle fullscreen workspace zoom or default HUD auto-launch |
| `hyperion update` | Pull latest changes from your cloned repo and run `./install.sh --quick` |
| `hyperion uninstall [--purge]` | Remove Hyperion binaries and shell hooks cleanly |

### Workspaces (`hws`)

`hws` manages project shortcuts and masks deep filesystem paths into a clean virtual prefix (e.g., `/app/core`) with zero prompt overhead. State is stored locally in `~/.config/hyperion/workspaces.conf` and excluded from Git.

```bash
# Register workspaces
hws add corax ~/projects/corax /corax
hws add apni  ~/projects/apni  /apni

# Jump into a workspace and activate prompt cloaking
corax

# Audit, relocate, or disable unused bindings
hws check
hws set-path corax ~/workspace/corax
hws disable apni
hws prune

# Exit cloaking mode
hws leave
```

When entering a directory manually via `cd` that is still bound to an active workspace, Hyperion prints a single non-intrusive notice. Run `hws help` for the full subcommand list (`rename`, `set-mask`, `rm`, `on`, `off`).

### Keybindings

| Shortcut | Action |
| :--- | :--- |
| `Alt + Z` | Toggle fullscreen workspace (hide/show top HUD) |
| `Ctrl + C` *(during boot)* | Skip the 60 FPS boot sequence |
| Drag + `Ctrl + C` / `Enter` | Drag to highlight (stays selected on release); press `Ctrl + C` / `Enter` to copy UTF-8 safely, or `Esc` / `q` to cancel |
| Double-click / drag on HUD | Copy live metrics (such as IP address) without moving shell focus |
| Right-click *(terminal pane)* | Auto-paste from system clipboard |
| `hyperion reload` | Hot-reload the top HUD with updated `hyperion.env` |

## Configuration

<details>
<summary><strong>Runtime Settings (<code>~/.config/hyperion/hyperion.env</code>)</strong></summary>

Edit `hyperion.env` (or use `hyperion config set KEY VALUE`) and apply changes live with `hyperion reload`:

```env
HYPERION_USER=""
HYPERION_TITLE="HYPERION"
HYPERION_SUBTITLE="SOVEREIGN OFF-GRID MAINFRAME"

HYPERION_BOOT_ENABLED=1
HYPERION_BOOT_FPS=60
HYPERION_HUD_ENABLED=1
HYPERION_NET_PROBE=1

# OLLAMA_HOST="http://127.0.0.1:11434"

HYPERION_WS_ENABLED=1
HYPERION_HWS_NOTIFY=1
```

- Set `HYPERION_NET_PROBE=0` for strict air-gapped/off-grid sessions (disables periodic `1.1.1.1` / `cloudflare.com` checks).
- Set `OLLAMA_HOST` to probe local or Windows-host Ollama endpoints on custom hosts/ports.
- Hyperion runs on a dedicated `tmux -L hyperion` server socket so it never conflicts with your personal `tmux` sessions, and automatically skips the 60 FPS boot animation on headless SSH sessions.

</details>

<details>
<summary><strong>Manual Windows Terminal Setup (Optional Fallback)</strong></summary>

If you ran `./install.sh --no-terminal` or prefer manual configuration:

1. Install **JetBrainsMonoNL Nerd Font Mono** on Windows.
2. Copy `assets/Hyperion-BG.jpg` to `%USERPROFILE%\Pictures\Wallpaper\Hyperion-BG.jpg`.
3. Merge `defaults` and the `Hyperion Carbon` scheme from `config/windows-terminal.template.json` into your Windows Terminal `settings.json`, replacing `<YOUR_WINDOWS_USER>` with your Windows username.

</details>

## Development

Enable the bundled pre-commit hook and LF enforcement before committing changes so secret patterns and local paths are blocked automatically:

```bash
git config core.hooksPath .githooks
git config core.autocrlf false
```
