# Contributing to Hyperion

Thank you for contributing to **Hyperion**. To preserve cross-platform reliability and OPSEC hygiene across WSL 3, WSL 2, WSL 1, and native Linux, please follow these engineering standards.

## Development Setup

```bash
git clone https://github.com/Adam-Kaze/hyperion.git
cd hyperion
git config core.hooksPath .githooks
git config core.autocrlf false
```

## Engineering Standards

1. **Zero Third-Party Python Dependencies:** Keep all Python code strictly within the Python 3 standard library (compatible with Python 3.10–3.12+).
2. **Strict Unix `LF` Line Endings:** Never commit `CRLF` in shell scripts, Python files, TOML, JSON, or YAML.
3. **Executable Permissions:** Ensure scripts under `bin/`, `install.sh`, and `uninstall.sh` carry executable bits (`100755`) in Git.
4. **Zero Hardcoded Paths or Secrets:** Never commit personal home paths, Windows user profile paths, or API tokens. Always use `$HOME` and dynamic OS detection.
5. **Non-Destructive Defaults:** Any operation touching user dotfiles or Windows Terminal `settings.json` must back up the original file first and write atomically.

## Local Verification Checklist

Before opening a pull request, verify:

```bash
# 1. Bash syntax on all shell scripts
for f in install.sh uninstall.sh bin/hyperion-launch.sh bin/hyperion-paste.sh bin/hyperion-reload bin/tmux-clip config/bashrc.hyperion.sh config/hws.sh; do
    bash -n "$f"
done

# 2. Python syntax across all entrypoints
python3 -m py_compile bin/hyperion bin/hyperion-installer.py bin/hyperion-top.py bin/hyperion-boot.py

# 3. Safe installer dry-run preview
./install.sh --dry-run --quick
```

## Release & Versioning Workflow

Hyperion follows [Semantic Versioning](https://semver.org/):

1. Update `VERSION` (single source of truth, e.g. `1.1.0`).
2. Move entries from `## [Unreleased]` to `## [1.1.0] - YYYY-MM-DD` in `CHANGELOG.md`.
3. Commit and tag the release:
   ```bash
   git commit -m "release: v1.1.0"
   git tag -a v1.1.0 -m "Hyperion v1.1.0"
   git push origin main --tags
   ```
4. GitHub Actions automatically verifies the tag matches `VERSION`, packages the release archive with SHA256 checksums, and publishes the GitHub Release—making it immediately available to all users via `hyperion update`.
