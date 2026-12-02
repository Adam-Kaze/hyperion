# Hyperion

Portable Linux terminal workspace featuring a persistent 15-line telemetry HUD and zero-lag project path cloaking (`hws`), built strictly with Bash and the Python 3 standard library.

![Hyperion Terminal](assets/preview.png)

## Install

```bash
git clone https://github.com/Adam-Kaze/hyperion.git
cd hyperion
chmod +x install.sh && ./install.sh
source ~/.bashrc
```

`install.sh` detects your package manager (`pacman`, `apt-get`, `dnf`, `zypper`, or `apk`), installs core dependencies (`tmux`, `starship`, `python3`, `lsd`, `bat`, `tree`), and runs a short setup wizard. Pass `--quick` for unattended updates on configured machines.

## Usage

### Workspaces (`hws`)

`hws` manages project shortcuts and masks deep filesystem paths into a clean virtual prefix (e.g., `/corax/app/core`) with zero prompt overhead. State is stored locally in `~/.config/hyperion/workspaces.conf` and excluded from Git.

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

When entering a directory manually via `cd` that is still bound to an active workspace, Hyperion prints a single non-intrusive reminder. Run `hws help` for the full subcommand list (`rename`, `set-mask`, `rm`, `on`, `off`).

### Keybindings

| Shortcut | Action |
| :--- | :--- |
| `Alt + Z` | Toggle fullscreen workspace (hide/show top HUD) |
| `Ctrl + C` *(during boot)* | Skip the 60 FPS workspace loader |
| Drag + `Ctrl + C` / `Enter` | Select terminal text (selection persists) and copy to clipboard |
| Double-click / drag on HUD | Copy live metrics (such as IP address) without moving shell focus |
| Right-click *(terminal pane)* | Auto-paste from system clipboard |
| `hyperion-reload` | Hot-reload the top HUD without restarting the session |

## Configuration

<details>
<summary><strong>Runtime Settings (<code>~/.config/hyperion/hyperion.env</code>)</strong></summary>

Edit `hyperion.env` to customize workstation labels or disable the loader/HUD on low-spec hosts and headless SSH sessions, then apply changes with `hyperion-reload`:

```env
HYPERION_TITLE="HYPERION // WORKSTATION"
HYPERION_SUBTITLE="SOVEREIGN OFF-GRID MAINFRAME · K'ZE SECURITY LAB"
HYPERION_LAB_NAME="K'ZE SECURITY LAB"

HYPERION_BOOT_ENABLED=1
HYPERION_BOOT_FPS=60
HYPERION_HUD_ENABLED=1

HYPERION_WS_ENABLED=1
HYPERION_HWS_NOTIFY=1
```

</details>

<details>
<summary><strong>Windows Terminal Setup (WSL2)</strong></summary>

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
