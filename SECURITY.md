# Security Policy

## Supported Versions

| Version | Supported |
| :--- | :---: |
| `1.x` | Yes |

## Security & OPSEC Design Principles

Hyperion is engineered for security research and off-grid workstation environments:

- **Zero Third-Party Python Dependencies:** All Python runtimes (`bin/hyperion`, `bin/hyperion-top.py`, `bin/hyperion-boot.py`, `bin/hyperion-installer.py`) rely exclusively on the Python 3 standard library—eliminating supply-chain exposure from external PyPI packages.
- **Air-Gapped / Off-Grid Support:** Set `HYPERION_NET_PROBE=0` in `~/.config/hyperion/hyperion.env` (or `hyperion config set HYPERION_NET_PROBE 0`) to disable periodic DNS/WAN connectivity checks and remote update checks completely.
- **Secret & Local Path Isolation:** Local configuration files (`hyperion.env`, `workspaces.conf`, `.env*`, keys, tokens) are excluded via `.gitignore` and enforced by both `.githooks/pre-commit` and CI checks. `hyperion config list` automatically redacts keys matching `TOKEN`, `SECRET`, `KEY`, or `PASS`.
- **Safe Host Mutations:** `install.sh` and `hyperion bg` create timestamped backups before modifying `~/.bashrc`, `~/.config/starship.toml`, or Windows Terminal `settings.json`, and write configuration changes atomically.
- **Encrypted Project Vaults (`gocryptfs`):** `hws add --locked` and `hws lock <name>` encrypt file contents and filenames with AES-256-GCM inside `0700` opaque directories (`~/.local/share/.sysdata/<id>`). Passphrases are entered directly on the controlling TTY (never passed via CLI flags, env vars, or logs), remain unlocked only for the active terminal session, and auto-unmount on session close.
- **Stealth Mode & Dual-User Isolation (`hyperion stealth`):** Supports both single-user decoy mode (`HYPERION_STEALTH=1`) and full OS UID separation (`hyperion stealth isolate` with `chmod 700 /home/<operator>`, encrypted core registry vault, and mandatory `bin/hyperion-gate` cryptographic login). *Note:* On POSIX systems `/etc/passwd` is world-readable and `sudo` grants root inspection of unencrypted paths—always encrypt sensitive workspaces with `gocryptfs` (unreadable even by `root` while locked) and restrict `sudo`/`wheel` membership on the decoy user after verifying operator access.
- **Archive Extraction Safety:** Standalone tarball updates via `hyperion update` validate every archive member path before extraction to prevent path-traversal (`Zip Slip`) attacks.

## Reporting a Vulnerability

If you discover a security vulnerability in Hyperion:

1. **Do not** open a public GitHub issue containing exploit details or sensitive host paths.
2. Report privately via [GitHub Security Advisories](https://github.com/Adam-Kaze/hyperion/security/advisories/new) with reproduction steps, affected version (`hyperion --version`), and platform (`hyperion doctor` output with any sensitive details redacted).
3. You will receive an acknowledgement and remediation plan as quickly as possible.
