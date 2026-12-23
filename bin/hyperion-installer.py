#!/usr/bin/env python3
"""Hyperion TUI Installer & Environment Provisioner (Python 3 stdlib only)."""

import argparse
import base64
import datetime
import getpass
import json
import os
import platform
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
import uuid
import zipfile
from pathlib import Path

DEFAULT_VERSION = "1.1.0"
VERSION = DEFAULT_VERSION
WT_WSL_NAMESPACE = uuid.UUID("2bde4a90-d05f-401c-9492-e40884ead1d8")
STEALTH_PROFILE_GUID = "{f7a1c0de-4859-5045-5249-4f4e53544c54}"
WSL_GENERIC_PROFILE_GUID = "{a92d8f44-4859-5045-5249-4f4e57534c01}"
PS_HOOK_START = "# >>> hyperion wsl handoff >>>"
PS_HOOK_END = "# <<< hyperion wsl handoff <<<"
NERD_FONT_URL = (
    "https://github.com/ryanoasis/nerd-fonts/releases/latest/download/JetBrainsMono.zip"
)
STARSHIP_INSTALL_URL = "https://starship.rs/install.sh"

HOOK_START = "# >>> hyperion initialize >>>"
HOOK_END = "# <<< hyperion initialize <<<"

USE_COLOR = sys.stdout.isatty() and not os.environ.get("NO_COLOR")

BDR = "\033[38;2;48;54;61m" if USE_COLOR else ""
DIM = "\033[38;2;110;118;129m" if USE_COLOR else ""
SLV = "\033[38;2;177;186;196m" if USE_COLOR else ""
WHT = "\033[1;38;2;240;246;252m" if USE_COLOR else ""
BLU = "\033[38;2;108;182;255m" if USE_COLOR else ""
GRN = "\033[38;2;86;211;100m" if USE_COLOR else ""
AMB = "\033[38;2;227;179;65m" if USE_COLOR else ""
RED = "\033[38;2;248;81;73m" if USE_COLOR else ""
RST = "\033[0m" if USE_COLOR else ""

SPINNER_FRAMES = ["⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧", "⠇", "⠏"]


class InstallError(Exception):
    pass


class StepWarning(Exception):
    pass


class StepSkipped(Exception):
    pass


def read_repo_version(repo_dir):
    vf = Path(repo_dir) / "VERSION"
    if vf.is_file():
        val = vf.read_text(encoding="utf-8", errors="ignore").strip()
        if val:
            return val
    return DEFAULT_VERSION


def term_width():
    return max(60, min(92, shutil.get_terminal_size((78, 24)).columns))


def is_wsl():
    if (
        os.environ.get("WSL_DISTRO_NAME")
        or os.environ.get("WSL_INTEROP")
        or os.path.exists("/proc/sys/fs/binfmt_misc/WSLInterop")
    ):
        return True
    try:
        return "microsoft" in platform.release().lower()
    except Exception:
        return False


def detect_wsl_info():
    """Detect WSL generation (WSL 3 primary default, WSL 2, WSL 1) and wslc support."""
    if not is_wsl():
        return {"is_wsl": False, "major": 0, "version": "", "label": "Native Linux", "has_wslc": False}

    has_wslc = bool(
        shutil.which("wslc.exe")
        or shutil.which("container.exe")
        or os.path.exists("/mnt/c/Windows/System32/wslc.exe")
    )

    # Probe `wsl.exe --version` (handles UTF-16LE and UTF-8 output cleanly)
    wsl_bin = find_win_binary("wsl.exe", "System32/wsl.exe")
    ver_str = ""
    major = 0
    if wsl_bin:
        try:
            res = subprocess.run([wsl_bin, "--version"], capture_output=True, timeout=3)
            raw = res.stdout or b""
            if raw:
                text = raw.decode("utf-16-le", errors="ignore") if b"\x00" in raw else raw.decode("utf-8", errors="ignore")
                text = text.lstrip("\ufeff")
                for line in text.splitlines():
                    m = re.search(r"\b(\d+)\.(\d+)(?:\.(\d+))?", line)
                    if m:
                        major = int(m.group(1))
                        ver_str = m.group(0)
                        break
        except Exception:
            pass

    if major == 0:
        if has_wslc:
            major = 3
        elif not os.environ.get("WSL_INTEROP") and "Microsoft" in platform.release() and "standard" not in platform.release().lower():
            major = 1
        else:
            # Default primary target for modern WSL environments
            major = 3

    label = f"WSL {major}" + (f" ({ver_str})" if ver_str else "")
    return {
        "is_wsl": True,
        "major": major,
        "version": ver_str,
        "label": label,
        "has_wslc": has_wslc,
    }


def detect_os_info():
    info = {"id": "linux", "version": "", "pretty": platform.system()}
    try:
        with open("/etc/os-release", encoding="utf-8") as f:
            for line in f:
                s = line.strip()
                if s.startswith("ID="):
                    info["id"] = s.split("=", 1)[1].strip().strip('"').lower()
                elif s.startswith("VERSION_ID="):
                    info["version"] = s.split("=", 1)[1].strip().strip('"')
                elif s.startswith("PRETTY_NAME="):
                    info["pretty"] = s.split("=", 1)[1].strip().strip('"')
    except Exception:
        pass
    return info


def detect_os_pretty():
    return detect_os_info()["pretty"]


def is_immutable_os():
    return os.path.exists("/run/ostree-booted") or os.path.exists("/etc/NIXOS")


def detect_pkg_manager():
    if is_immutable_os():
        return None
    for mgr in ("pacman", "apt-get", "dnf", "zypper", "apk", "xbps-install"):
        if shutil.which(mgr):
            return mgr
    return None


def detect_active_shell(override="auto"):
    if override in ("bash", "zsh", "fish"):
        return override
    raw = os.path.basename(os.environ.get("SHELL", "bash")).strip().lower()
    if raw in ("fish", "zsh", "bash"):
        return raw
    return "bash"


def wt_wsl_profile_guid(distro_name):
    """Deterministic Windows Terminal WSL profile GUID (Microsoft official uuid5 UTF-16LE formula)."""
    encoded = distro_name.encode("utf-16-le").decode("latin-1")
    return "{" + str(uuid.uuid5(WT_WSL_NAMESPACE, encoded)) + "}"


def _norm_distro_tokens(name):
    s = re.sub(r"\blts\b", "", str(name or "").lower())
    return [t for t in re.split(r"[^a-z0-9]+", s) if t]


def _distro_fuzzy_match(profile_name, distro_name):
    if not profile_name or not distro_name:
        return False
    pt = _norm_distro_tokens(profile_name)
    dt = _norm_distro_tokens(distro_name)
    if not pt or not dt:
        return False
    if pt == dt:
        return True
    # Match e.g. ["ubuntu", "26", "04"] vs ["ubuntu", "26", "04", "1"] or ["kali", "linux"] vs ["kali"]
    if len(dt) >= 2 and pt[: len(dt)] == dt:
        return True
    if len(pt) >= 2 and dt[: len(pt)] == pt:
        return True
    return False


def detect_terminal_name():
    if os.environ.get("WT_SESSION"):
        return "Windows Terminal"
    if os.environ.get("KITTY_WINDOW_ID"):
        return "Kitty"
    if os.environ.get("ALACRITTY_SOCKET") or os.environ.get("ALACRITTY_LOG"):
        return "Alacritty"
    if os.environ.get("WEZTERM_EXECUTABLE"):
        return "WezTerm"
    if os.environ.get("GHOSTTY_RESOURCES_DIR"):
        return "Ghostty"
    return os.environ.get("TERM_PROGRAM") or os.environ.get("TERM") or "Unknown"


def find_win_binary(name, fallback_rel):
    found = shutil.which(name)
    if found:
        return found
    candidate = Path("/mnt/c/Windows") / fallback_rel
    if candidate.exists():
        return str(candidate)
    return None


def run_powershell(script, timeout=45):
    ps_bin = find_win_binary(
        "powershell.exe", "System32/WindowsPowerShell/v1.0/powershell.exe"
    )
    if not ps_bin:
        return None
    encoded = base64.b64encode(script.encode("utf-16le")).decode("ascii")
    res = subprocess.run(
        [ps_bin, "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded],
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    return res


def wslpath_to_unix(win_path):
    if not win_path:
        return None
    wslpath_bin = shutil.which("wslpath")
    if wslpath_bin:
        res = subprocess.run(
            [wslpath_bin, "-u", win_path], capture_output=True, text=True
        )
        if res.returncode == 0 and res.stdout.strip():
            return res.stdout.strip()
    m = re.match(r"^([A-Za-z]):[\\/](.*)$", win_path)
    if m:
        drive = m.group(1).lower()
        rest = m.group(2).replace("\\", "/")
        return f"/mnt/{drive}/{rest}"
    return None


def get_windows_paths():
    script = (
        "[Console]::OutputEncoding=[System.Text.Encoding]::UTF8;"
        "$u=[Environment]::GetFolderPath('UserProfile');"
        "$l=[Environment]::GetFolderPath('LocalApplicationData');"
        "$a=[Environment]::GetFolderPath('ApplicationData');"
        "$d=[Environment]::GetFolderPath('MyDocuments');"
        "$c=$env:COMPUTERNAME;"
        "Write-Output \"$u|$l|$c|$a|$d\""
    )
    try:
        res = run_powershell(script, timeout=15)
        if res and res.returncode == 0:
            line = res.stdout.strip().splitlines()[-1]
            parts = line.split("|")
            if len(parts) >= 2 and parts[0] and parts[1]:
                u_win = parts[0].strip()
                l_win = parts[1].strip()
                comp = parts[2].strip() if len(parts) >= 3 else ""
                a_win = parts[3].strip() if len(parts) >= 4 else ""
                d_win = parts[4].strip() if len(parts) >= 5 else ""
                return {
                    "user_win": u_win,
                    "local_win": l_win,
                    "appdata_win": a_win,
                    "docs_win": d_win,
                    "user_wsl": wslpath_to_unix(u_win),
                    "local_wsl": wslpath_to_unix(l_win),
                    "appdata_wsl": wslpath_to_unix(a_win) if a_win else None,
                    "docs_wsl": wslpath_to_unix(d_win) if d_win else None,
                    "computer_name": comp,
                }
    except Exception:
        pass
    return None


def strip_jsonc(text):
    """Strip // comments, /* */ comments, and trailing commas while preserving strings."""
    out = []
    i = 0
    n = len(text)
    in_str = False
    while i < n:
        ch = text[i]
        if in_str:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                out.append(text[i + 1])
                i += 2
                continue
            if ch == '"':
                in_str = False
            i += 1
            continue
        if ch == '"':
            in_str = True
            out.append(ch)
            i += 1
        elif ch == "/" and i + 1 < n and text[i + 1] == "/":
            i += 2
            while i < n and text[i] != "\n":
                i += 1
        elif ch == "/" and i + 1 < n and text[i + 1] == "*":
            i += 2
            while i + 1 < n and not (text[i] == "*" and text[i + 1] == "/"):
                i += 1
            i += 2
        else:
            out.append(ch)
            i += 1
    cleaned = "".join(out)
    # Remove trailing commas before } or ] outside strings
    result = []
    i = 0
    n = len(cleaned)
    in_str = False
    while i < n:
        ch = cleaned[i]
        if in_str:
            result.append(ch)
            if ch == "\\" and i + 1 < n:
                result.append(cleaned[i + 1])
                i += 2
                continue
            if ch == '"':
                in_str = False
            i += 1
            continue
        if ch == '"':
            in_str = True
            result.append(ch)
            i += 1
            continue
        if ch == ",":
            j = i + 1
            while j < n and cleaned[j] in " \t\r\n":
                j += 1
            if j < n and cleaned[j] in "}]":
                i += 1
                continue
        result.append(ch)
        i += 1
    return "".join(result)


def read_existing_env(env_path):
    data = {}
    if not env_path.exists():
        return data
    try:
        for raw in env_path.read_text(encoding="utf-8", errors="ignore").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            k = k.strip()
            v = v.strip()
            if len(v) >= 2 and v[0] == v[-1] and v[0] in ('"', "'"):
                v = v[1:-1]
            data[k] = v
    except Exception:
        pass
    return data


def format_env_value(val):
    if re.fullmatch(r"[A-Za-z0-9_./:-]+", val):
        return val
    escaped = val.replace("\\", "\\\\").replace('"', '\\"').replace("$", "\\$")
    return f'"{escaped}"'


def patch_shell_rc(rc_path, source_line, dry_run=False):
    """Safely insert/replace delimited Hyperion block without truncating trailing user config."""
    content = rc_path.read_text(encoding="utf-8", errors="ignore") if rc_path.exists() else ""
    lines = content.splitlines()
    new_lines = []
    i = 0
    while i < len(lines):
        line = lines[i]
        # Remove delimited modern block
        if line.strip() == HOOK_START:
            i += 1
            while i < len(lines) and lines[i].strip() != HOOK_END:
                i += 1
            if i < len(lines) and lines[i].strip() == HOOK_END:
                i += 1
            continue
        # Safely migrate legacy 2-line Hyperion marker WITHOUT touching lines after it
        if line.strip() in (
            "# === HYPERION WORKSTATION ===",
            "# === HYPERION PERSISTENT HUD ===",
        ):
            i += 1
            if i < len(lines) and ".config/hyperion/bashrc.sh" in lines[i]:
                i += 1
            continue
        new_lines.append(line)
        i += 1

    while new_lines and new_lines[-1].strip() == "":
        new_lines.pop()

    if new_lines:
        new_lines.append("")
    new_lines.extend([HOOK_START, source_line, HOOK_END])
    final_text = "\n".join(new_lines) + "\n"

    if not dry_run:
        rc_path.parent.mkdir(parents=True, exist_ok=True)
        with open(rc_path, "w", encoding="utf-8", newline="\n") as f:
            f.write(final_text)
    return True


class InstallerUI:
    def __init__(self, log_path, dry_run=False):
        self.log_path = Path(log_path)
        self.dry_run = dry_run
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        self._log_lock = threading.Lock()
        self.warnings = []
        with open(self.log_path, "w", encoding="utf-8", newline="\n") as f:
            f.write(f"Hyperion Installer v{VERSION} — {datetime.datetime.now().isoformat()}\n")

    def log(self, text):
        with self._log_lock:
            with open(self.log_path, "a", encoding="utf-8", newline="\n") as f:
                f.write(text.rstrip("\n") + "\n")

    def banner(self):
        sub = "Sovereign Terminal Workspace & Persistent Telemetry HUD"
        left = f" {WHT}HYPERION{RST} "
        tag = "DRY-RUN" if self.dry_run else f"INSTALLER v{VERSION}"
        right = f" {DIM}{tag}{RST} "
        raw_l = len(" HYPERION ")
        raw_r = len(f" {tag} ")
        inner = max(term_width() - 2, len(sub) + 4, raw_l + raw_r + 4)
        fill = inner - raw_l - raw_r - 2
        pad_sub = inner - 2 - len(sub)
        print()
        print(f"{BDR}┌─{RST}{left}{BDR}{'─' * fill}{RST}{right}{BDR}─┐{RST}")
        print(f"{BDR}│{RST}  {SLV}{sub}{RST}{' ' * max(0, pad_sub)}{BDR}│{RST}")
        print(f"{BDR}└{'─' * inner}┘{RST}")
        print()

    def info_grid(self, pairs):
        for k, v in pairs:
            print(f"  {DIM}{k:<16}{RST} {SLV}{v}{RST}")
        print()

    def section(self, title):
        w = term_width()
        rem = max(4, w - len(title) - 5)
        print(f"{BDR}──{RST} {WHT}{title}{RST} {BDR}{'─' * rem}{RST}")

    def prompt_text(self, label, default="", show_default=True):
        hint = f" {DIM}[{default}]{RST}" if (default and show_default) else ""
        try:
            ans = input(f"  {BLU}›{RST} {SLV}{label}{RST}{hint}: ").strip()
        except EOFError:
            ans = ""
        return ans if ans else default

    def prompt_yes_no(self, label, default=True):
        hint = "Y/n" if default else "y/N"
        try:
            ans = input(f"  {BLU}›{RST} {SLV}{label}{RST} {DIM}[{hint}]{RST}: ").strip().lower()
        except EOFError:
            return default
        if not ans:
            return default
        return ans in ("y", "yes")

    def run_step(self, label, fn):
        """Run fn(update_status) with live Braille spinner and elapsed timer."""
        state = {"detail": "", "progress": None, "done": False, "err": None, "result": ""}
        t0 = time.monotonic()

        def update(detail="", progress=None):
            if detail is not None:
                state["detail"] = detail
            state["progress"] = progress

        def worker():
            try:
                res = fn(update)
                state["result"] = res or ""
            except Exception as exc:
                state["err"] = exc
            finally:
                state["done"] = True

        th = threading.Thread(target=worker, daemon=True)
        th.start()

        idx = 0
        if USE_COLOR:
            while not state["done"]:
                spin = SPINNER_FRAMES[idx % len(SPINNER_FRAMES)]
                idx += 1
                elapsed = time.monotonic() - t0
                detail = state["detail"]
                prog = state["progress"]
                if prog is not None:
                    pct = max(0, min(100, int(prog)))
                    bar_w = 18
                    filled = int(round(bar_w * pct / 100.0))
                    bar = f"{BLU}{'━' * filled}{BDR}{'─' * (bar_w - filled)}{RST}"
                    suffix = f"{bar} {SLV}{pct:3d}%{RST} {DIM}{detail}{RST}"
                else:
                    suffix = f"{DIM}{detail}{RST}" if detail else ""
                sys.stdout.write(
                    f"\r\033[2K  {BLU}{spin}{RST} {WHT}{label:<24}{RST} {suffix} {DIM}({elapsed:.1f}s){RST}"
                )
                sys.stdout.flush()
                time.sleep(0.08)
            sys.stdout.write("\r\033[2K")
        else:
            th.join()

        th.join()
        elapsed = time.monotonic() - t0
        err = state["err"]

        if err is None:
            msg = state["result"] or state["detail"] or "done"
            print(f"  {GRN}✓{RST} {SLV}{label:<24}{RST} {DIM}{msg} ({elapsed:.1f}s){RST}")
            return True
        if isinstance(err, StepSkipped):
            print(f"  {BLU}●{RST} {SLV}{label:<24}{RST} {DIM}{err}{RST}")
            return True
        if isinstance(err, StepWarning):
            self.warnings.append(f"{label}: {err}")
            print(f"  {AMB}!{RST} {SLV}{label:<24}{RST} {AMB}{err}{RST}")
            return True

        print(f"  {RED}✗{RST} {WHT}{label:<24}{RST} {RED}{err}{RST}")
        self._print_log_tail()
        return False

    def _print_log_tail(self, lines=12):
        print(f"\n  {DIM}Recent log ({self.log_path}):{RST}")
        try:
            tail = self.log_path.read_text(encoding="utf-8", errors="ignore").splitlines()[-lines:]
            for ln in tail:
                print(f"    {DIM}{ln}{RST}")
        except Exception:
            pass
        print()

    def run_cmd(self, cmd, check=True, env=None):
        self.log(f"$ {' '.join(cmd)}")
        if self.dry_run:
            self.log("[dry-run] skipped command")
            return 0
        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            env=env,
        )
        if proc.stdout:
            for line in proc.stdout:
                self.log(line)
        rc = proc.wait()
        if check and rc != 0:
            raise InstallError(f"Command failed (exit {rc}): {cmd[0]}")
        return rc

    def download_file(self, url, dest, update_cb, label_prefix=""):
        self.log(f"GET {url} -> {dest}")
        if self.dry_run:
            update_cb(f"{label_prefix}dry-run", 100)
            return
        req = urllib.request.Request(url, headers={"User-Agent": f"Hyperion-Installer/{VERSION}"})
        with urllib.request.urlopen(req, timeout=45) as resp:
            total = int(resp.headers.get("Content-Length") or 0)
            done = 0
            with open(dest, "wb") as out:
                while True:
                    chunk = resp.read(65536)
                    if not chunk:
                        break
                    out.write(chunk)
                    done += len(chunk)
                    if total > 0:
                        pct = (done * 100.0) / total
                        mb_d = done / 1048576.0
                        mb_t = total / 1048576.0
                        update_cb(f"{label_prefix}{mb_d:.1f}/{mb_t:.1f} MB", pct)
                    else:
                        update_cb(f"{label_prefix}{done / 1048576.0:.1f} MB", None)


def ensure_sudo_cached(pkg_mgr, needed_pkgs, quick, dry_run):
    if dry_run or not pkg_mgr or not needed_pkgs:
        return
    if getattr(os, "geteuid", lambda: 1000)() == 0:
        return
    if not shutil.which("sudo"):
        return
    # Check if sudo timestamp is already valid
    probe = subprocess.run(["sudo", "-n", "true"], capture_output=True)
    if probe.returncode == 0:
        return
    print(
        f"  {AMB}▸{RST} {SLV}System packages needed ({', '.join(needed_pkgs)}). Requesting sudo authentication...{RST}"
    )
    subprocess.run(["sudo", "-v"], check=False)
    print()


def collect_missing_packages(pkg_mgr, wsl_env):
    required = []
    optional = []
    if not shutil.which("tmux"):
        required.append("tmux")
    if not shutil.which("curl"):
        required.append("curl")
    if not (shutil.which("eza") or shutil.which("lsd")):
        optional.append("lsd")
    if not (shutil.which("bat") or shutil.which("batcat")):
        optional.append("bat")
    if not shutil.which("tree"):
        optional.append("tree")
    if not shutil.which("gocryptfs"):
        optional.append("gocryptfs")
        if pkg_mgr == "apk":
            optional.append("fuse3")
    if not wsl_env:
        is_wayland = bool(os.environ.get("WAYLAND_DISPLAY")) or os.environ.get("XDG_SESSION_TYPE", "").lower() == "wayland"
        is_x11 = bool(os.environ.get("DISPLAY")) and not is_wayland
        if is_wayland:
            if not shutil.which("wl-copy"):
                optional.append("wl-clipboard")
        elif is_x11:
            if not (shutil.which("xclip") or shutil.which("xsel")):
                optional.append("xclip")
        elif not (shutil.which("wl-copy") or shutil.which("xclip") or shutil.which("xsel")):
            optional.extend(["wl-clipboard", "xclip"])
    if pkg_mgr in ("pacman", "apk") and not shutil.which("starship"):
        required.append("starship")
    return required, optional


def install_os_packages(ui, pkg_mgr, required, optional, update_cb):
    if not pkg_mgr:
        if is_immutable_os():
            if required:
                raise StepWarning(f"immutable OS detected; install via host tool: {', '.join(required)}")
            raise StepSkipped("immutable/user-space OS (core tools present)")
        if required:
            raise StepWarning(f"Unknown package manager; install manually: {', '.join(required)}")
        raise StepSkipped("core tools already present")

    if not required and not optional:
        raise StepSkipped("all packages already installed")

    is_root = getattr(os, "geteuid", lambda: 1000)() == 0
    if not is_root and not shutil.which("sudo"):
        if required:
            raise StepWarning(f"no sudo available; install manually: {', '.join(required)}")
        raise StepSkipped("user-space mode (no sudo)")

    sudo = [] if is_root else ["sudo"]
    env = dict(os.environ, DEBIAN_FRONTEND="noninteractive")

    def run_pkg_install(pkgs, fatal=True):
        if not pkgs:
            return True
        if pkg_mgr == "apt-get":
            cmd = sudo + ["apt-get", "install", "-y", "-qq"] + pkgs
        elif pkg_mgr == "pacman":
            # Rolling-release safe (Arch/CachyOS): NEVER use pacman -Sy <pkg> partial upgrades
            cmd = sudo + ["pacman", "-S", "--needed", "--noconfirm"] + pkgs
        elif pkg_mgr == "dnf":
            cmd = sudo + ["dnf", "install", "-y", "-q"] + pkgs
        elif pkg_mgr == "zypper":
            cmd = sudo + ["zypper", "--non-interactive", "install", "-y"] + pkgs
        elif pkg_mgr == "apk":
            cmd = sudo + ["apk", "add", "--no-cache"] + pkgs
        elif pkg_mgr == "xbps-install":
            cmd = sudo + ["xbps-install", "-y"] + pkgs
        else:
            return False
        rc = ui.run_cmd(cmd, check=fatal, env=env)
        return rc == 0

    if pkg_mgr == "apt-get":
        update_cb("updating apt index...")
        ui.run_cmd(sudo + ["apt-get", "update", "-qq"], check=False, env=env)

    if required:
        update_cb(f"installing {', '.join(required)}...")
        run_pkg_install(required, fatal=True)

    missing_opt = []
    if optional:
        update_cb(f"installing optional ({', '.join(optional)})...")
        if not run_pkg_install(optional, fatal=False):
            # Try individually so one unavailable package doesn't block the rest
            for p in optional:
                update_cb(f"installing {p}...")
                if not run_pkg_install([p], fatal=False):
                    missing_opt.append(p)

    installed = required + [p for p in optional if p not in missing_opt]
    if missing_opt:
        raise StepWarning(f"installed {', '.join(installed) or 'core'}; skipped optional: {', '.join(missing_opt)}")
    return ", ".join(installed)


def install_starship(ui, local_bin, update_cb):
    existing = shutil.which("starship") or (
        str(local_bin / "starship") if (local_bin / "starship").exists() else None
    )
    if existing:
        try:
            ver = subprocess.check_output([existing, "--version"], text=True).strip().splitlines()[0]
        except Exception:
            ver = "installed"
        raise StepSkipped(ver)

    if ui.dry_run:
        return "would install starship into ~/.local/bin"

    local_bin.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        installer_sh = Path(td) / "starship-install.sh"
        update_cb("downloading installer...")
        try:
            ui.download_file(STARSHIP_INSTALL_URL, installer_sh, update_cb, "starship ")
        except Exception as exc:
            raise StepWarning(f"download failed ({exc}); install starship manually")
        update_cb("installing into ~/.local/bin...", None)
        ui.run_cmd(["sh", str(installer_sh), "-y", "-b", str(local_bin)], check=True)
    return "installed to ~/.local/bin/starship"


def linux_font_installed():
    font_dir = Path.home() / ".local/share/fonts"
    if font_dir.exists():
        for p in font_dir.rglob("*.ttf"):
            if "jetbrainsmononl" in p.name.lower() or "jetbrainsmono" in p.name.lower():
                return True
    fc_list = shutil.which("fc-list")
    if fc_list:
        try:
            out = subprocess.check_output([fc_list, ":family"], text=True, stderr=subprocess.DEVNULL)
            if "JetBrainsMonoNL Nerd Font" in out:
                return True
        except Exception:
            pass
    return False


def windows_font_installed(win_paths):
    if not win_paths or not win_paths.get("local_wsl"):
        return False
    win_fonts = Path(win_paths["local_wsl"]) / "Microsoft/Windows/Fonts"
    if win_fonts.exists():
        for p in win_fonts.glob("*.ttf"):
            if "jetbrainsmononl" in p.name.lower() and "mono" in p.name.lower():
                return True
    sys_fonts = Path("/mnt/c/Windows/Fonts")
    if sys_fonts.exists():
        for p in sys_fonts.glob("*.ttf"):
            if "jetbrainsmononl" in p.name.lower() and "mono" in p.name.lower():
                return True
    return False


def install_nerd_font(ui, wsl_env, win_paths, update_cb):
    need_linux = not wsl_env and not linux_font_installed()
    need_win = wsl_env and win_paths and not windows_font_installed(win_paths)
    if not need_linux and not need_win:
        raise StepSkipped("JetBrainsMonoNL Nerd Font already installed")

    if ui.dry_run:
        target = "Windows user fonts" if wsl_env else "~/.local/share/fonts"
        return f"would download & install to {target}"

    with tempfile.TemporaryDirectory() as td:
        zip_path = Path(td) / "JetBrainsMono.zip"
        try:
            ui.download_file(NERD_FONT_URL, zip_path, update_cb, "JetBrainsMono ")
        except Exception as exc:
            raise StepWarning(f"font download skipped ({exc})")

        update_cb("extracting Mono NL faces...", None)
        extracted = []
        with zipfile.ZipFile(zip_path, "r") as zf:
            members = [m for m in zf.namelist() if m.lower().endswith(".ttf") and "/" not in m]
            # Prefer NL Mono faces (matches JetBrainsMonoNL Nerd Font Mono)
            selected = [
                m for m in members
                if "jetbrainsmononl" in m.lower() and "mono" in m.lower()
                and any(w in m.lower() for w in ("regular", "bold", "italic", "medium"))
            ]
            if not selected:
                selected = [m for m in members if "mono" in m.lower()][:6]
            for m in selected:
                out_file = Path(td) / Path(m).name
                with zf.open(m) as src, open(out_file, "wb") as dst:
                    shutil.copyfileobj(src, dst)
                extracted.append(out_file)

        if not extracted:
            raise StepWarning("no matching .ttf faces found in archive")

        if need_linux:
            dest_dir = Path.home() / ".local/share/fonts/Hyperion-JetBrainsMono"
            dest_dir.mkdir(parents=True, exist_ok=True)
            for f in extracted:
                shutil.copy2(f, dest_dir / f.name)
            if shutil.which("fc-cache"):
                update_cb("refreshing fontconfig cache...", None)
                ui.run_cmd(["fc-cache", "-f", str(dest_dir)], check=False)
            return f"{len(extracted)} faces installed (~/.local/share/fonts)"

        if need_win:
            win_font_dir = Path(win_paths["local_wsl"]) / "Microsoft/Windows/Fonts"
            win_font_dir.mkdir(parents=True, exist_ok=True)
            reg_entries = []
            for f in extracted:
                shutil.copy2(f, win_font_dir / f.name)
                reg_entries.append(f.name)
            update_cb("registering Windows user fonts...", None)
            files_ps = ",".join(f"'{n}'" for n in reg_entries)
            ps_script = f"""
$ErrorActionPreference = 'SilentlyContinue'
$fontDir = Join-Path $env:LOCALAPPDATA 'Microsoft\\Windows\\Fonts'
$regPath = 'HKCU:\\Software\\Microsoft\\Windows NT\\CurrentVersion\\Fonts'
if (-not (Test-Path $regPath)) {{ New-Item -Path $regPath -Force | Out-Null }}
Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public class FontHelper {{
    [DllImport("gdi32.dll", CharSet=CharSet.Unicode)]
    public static extern int AddFontResourceW(string lpszFilename);
}}
"@
foreach ($fn in @({files_ps})) {{
    $full = Join-Path $fontDir $fn
    $label = [System.IO.Path]::GetFileNameWithoutExtension($fn) + ' (TrueType)'
    Set-ItemProperty -Path $regPath -Name $label -Value $full -Type String
    [FontHelper]::AddFontResourceW($full) | Out-Null
}}
"""
            res = run_powershell(ps_script, timeout=30)
            if not res or res.returncode != 0:
                raise StepWarning("copied .ttf files, but registry registration needs manual install")
            return f"{len(extracted)} faces installed to Windows user fonts"

    return "font ready"


def find_windows_terminal_settings(win_paths):
    if not win_paths or not win_paths.get("local_wsl"):
        return None
    local = Path(win_paths["local_wsl"])
    candidates = [
        local / "Packages/Microsoft.WindowsTerminal_8wekyb3d8bbwe/LocalState/settings.json",
        local / "Packages/Microsoft.WindowsTerminalPreview_8wekyb3d8bbwe/LocalState/settings.json",
        local / "Microsoft/Windows Terminal/settings.json",
    ]
    for c in candidates:
        if c.exists():
            return c
    return None


NON_WSL_PROFILE_KEYWORDS = (
    "powershell", "pwsh", "command prompt", "cmd", "azure", "cloud shell",
    "developer command", "developer powershell", "git bash", "mingw", "msys", "cygwin", "anaconda",
)


def _is_non_wsl_profile(prof):
    if not isinstance(prof, dict):
        return True
    pname = str(prof.get("name", "")).strip().lower()
    src = str(prof.get("source", "")).strip().lower()
    if "azure" in src or "powershell" in src or "visual studio" in src:
        return True
    return any(kw in pname for kw in NON_WSL_PROFILE_KEYWORDS)


def _is_wsl_wt_profile(prof):
    if not isinstance(prof, dict) or _is_non_wsl_profile(prof):
        return False
    src = str(prof.get("source", "")).strip().lower()
    pname = str(prof.get("name", "")).strip().lower()
    cmd = str(prof.get("commandline", "")).strip().lower()
    if "wsl" in src or "canonical" in src:
        return True
    if pname == "wsl" or "wsl" in pname or any(d in pname for d in ("ubuntu", "debian", "kali", "arch", "cachyos", "fedora", "opensuse", "alpine")):
        return True
    if re.search(r"(?:^|[\\/\"'\s])wsl(?:\.exe)?(?:\s|$|\"|')", cmd):
        return True
    return False


def configure_windows_terminal(ui, repo_dir, win_paths, backup_dir, update_cb, set_default_wsl=None):
    if not win_paths or not win_paths.get("user_wsl"):
        raise StepWarning("Windows user profile unreachable via WSL interop")

    wall_wsl = Path(win_paths["user_wsl"]) / "Pictures/Wallpaper/Hyperion-BG.jpg"
    wall_win = win_paths["user_win"].rstrip("\\") + "\\Pictures\\Wallpaper\\Hyperion-BG.jpg"
    src_wall = repo_dir / "assets/Hyperion-BG.jpg"

    update_cb("backing up & installing wallpaper...")
    if not ui.dry_run and src_wall.exists():
        wall_wsl.parent.mkdir(parents=True, exist_ok=True)
        if wall_wsl.is_file():
            backup_dir.mkdir(parents=True, exist_ok=True)
            shutil.copy2(wall_wsl, backup_dir / "Hyperion-BG.jpg")
        shutil.copy2(src_wall, wall_wsl)

    wt_settings = find_windows_terminal_settings(win_paths)
    if not wt_settings:
        prefix = "dry-run: would copy wallpaper; " if ui.dry_run else "wallpaper copied; "
        raise StepWarning(f"{prefix}Windows Terminal settings.json not found")

    tpl_path = repo_dir / "config/windows-terminal.template.json"
    tpl = json.loads(tpl_path.read_text(encoding="utf-8"))

    update_cb("backing up & merging settings.json...")
    raw_text = wt_settings.read_text(encoding="utf-8-sig")
    try:
        current = json.loads(strip_jsonc(raw_text))
    except Exception as exc:
        raise StepWarning(f"could not parse settings.json ({exc}); wallpaper copied")

    # Always back up original settings.json (preserve first original + capped recent snapshots)
    ts = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    if not ui.dry_run:
        backup_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(wt_settings, backup_dir / "windows-terminal.settings.json")
        orig_bak = wt_settings.with_name("settings.json.hyperion-orig")
        if not orig_bak.exists():
            shutil.copy2(wt_settings, orig_bak)
        shutil.copy2(wt_settings, wt_settings.with_name(f"settings.json.hyperion-bak-{ts}"))
        old_baks = sorted(wt_settings.parent.glob("settings.json.hyperion-bak-*"))
        for stale in old_baks[:-5]:
            stale.unlink(missing_ok=True)

    # Upsert Hyperion Carbon scheme
    schemes = current.setdefault("schemes", [])
    tpl_scheme = tpl["schemes"][0]
    schemes[:] = [s for s in schemes if s.get("name") != tpl_scheme["name"]]
    schemes.append(tpl_scheme)

    # Merge top-level copy preferences gently
    for key in ("copyFormatting", "copyOnSelect"):
        if key in tpl and key not in current:
            current[key] = tpl[key]

    # Clean any previously leaked Hyperion background from global defaults so PowerShell/CMD/Git Bash stay spotless
    profiles = current.setdefault("profiles", {})
    defaults = profiles.setdefault("defaults", {})
    if isinstance(defaults, dict) and "hyperion" in str(defaults.get("backgroundImage", "")).lower():
        defaults.pop("backgroundImage", None)
        defaults.pop("backgroundImageOpacity", None)
        defaults.pop("backgroundImageAlignment", None)
        defaults.pop("backgroundImageStretchMode", None)
    if isinstance(defaults, dict) and defaults.get("colorScheme") == "Hyperion Carbon":
        defaults.pop("colorScheme", None)

    plist = profiles.setdefault("list", [])
    distro_raw = os.environ.get("WSL_DISTRO_NAME", "").strip()
    distro_low = distro_raw.lower()
    target_guid = wt_wsl_profile_guid(distro_raw).lower() if distro_raw else ""
    active_profile = None

    # Pass 1: Deterministic Windows Terminal WSL GUID match (immune to Store display-name changes)
    if target_guid:
        for prof in plist:
            if isinstance(prof, dict) and str(prof.get("guid", "")).strip().lower() == target_guid:
                active_profile = prof
                break

    # Pass 2: Exact distro name or explicit `-d <distro>` commandline match
    if active_profile is None and distro_low:
        for prof in plist:
            if not isinstance(prof, dict) or _is_non_wsl_profile(prof):
                continue
            pname = str(prof.get("name", "")).strip().lower()
            cmdline = str(prof.get("commandline", "")).lower()
            if pname == distro_low or re.search(rf"(?:^|\s)(?:-d|--distribution)\s+[\"']?{re.escape(distro_low)}[\"']?(?:\s|$)", cmdline):
                active_profile = prof
                break

    # Pass 3: Normalized fuzzy match (e.g. 'Ubuntu-26.04' <-> 'Ubuntu 26.04.1 LTS', 'kali-linux' <-> 'Kali Linux')
    if active_profile is None and distro_raw:
        for prof in plist:
            if isinstance(prof, dict) and not _is_non_wsl_profile(prof) and _distro_fuzzy_match(str(prof.get("name", "")).strip(), distro_raw):
                active_profile = prof
                break

    # Pass 4: Auto-upsert active WSL distro profile (NEVER hijack an older distro like Ubuntu-24.04!)
    if active_profile is None and distro_raw:
        active_profile = {
            "guid": wt_wsl_profile_guid(distro_raw),
            "hidden": False,
            "name": distro_raw,
            "source": "Windows.Terminal.Wsl",
        }
        plist.append(active_profile)

    # Clean any orphaned temporary hidden stealth profile from a previous crashed stealth session
    plist[:] = [
        p for p in plist
        if not (isinstance(p, dict) and str(p.get("guid", "")).strip().lower() == STEALTH_PROFILE_GUID.lower())
    ]

    # Ensure a static generic 'WSL' profile (commandline: wsl.exe) exists so raw wsl.exe launches inherit Hyperion visuals
    has_generic_wsl = any(
        isinstance(p, dict) and not _is_non_wsl_profile(p) and (
            str(p.get("name", "")).strip().lower() == "wsl"
            or str(p.get("commandline", "")).strip().lower() in ("wsl.exe", "wsl")
            or str(p.get("guid", "")).strip().lower() == WSL_GENERIC_PROFILE_GUID.lower()
        )
        for p in plist
    )
    if not has_generic_wsl:
        plist.append({
            "guid": WSL_GENERIC_PROFILE_GUID,
            "hidden": False,
            "name": "WSL",
            "commandline": "wsl.exe",
        })

    # Mode Stealth OFF: apply Hyperion Carbon + wallpaper to ALL WSL profiles (generic WSL + active distro + other distros)
    # while keeping PowerShell, CMD, Azure Cloud Shell, Developer Prompt, and Git Bash 100% untouched!
    wsl_targets = [p for p in plist if _is_wsl_wt_profile(p)]
    if active_profile is not None and active_profile not in wsl_targets:
        wsl_targets.append(active_profile)

    tpl_visual = dict(tpl["profiles"]["defaults"])
    tpl_visual["backgroundImage"] = wall_win
    for prof in wsl_targets:
        for k, v in tpl_visual.items():
            if k == "font" and isinstance(v, dict):
                font_cfg = prof.setdefault("font", {})
                if isinstance(font_cfg, dict):
                    font_cfg.update(v)
                else:
                    prof["font"] = dict(v)
            else:
                prof[k] = v

    # Smart defaultProfile update:
    # - Always update if user opted in (set_default_wsl=True)
    # - Automatically update if existing defaultProfile points to an older/stale WSL profile (e.g. Ubuntu-24.04 -> Ubuntu-26.04)
    default_updated_note = ""
    if active_profile is not None and active_profile.get("guid"):
        active_guid = active_profile["guid"]
        cur_def = str(current.get("defaultProfile", "")).strip().lower()
        cur_def_is_wsl = any(
            isinstance(p, dict) and str(p.get("guid", "")).strip().lower() == cur_def and _is_wsl_wt_profile(p)
            for p in plist
        )
        if set_default_wsl is True or (set_default_wsl is None and cur_def_is_wsl and cur_def != active_guid.lower()):
            current["defaultProfile"] = active_guid
            default_updated_note = f"; defaultProfile -> {active_profile.get('name', distro_raw)}"

    if wsl_targets:
        names = ", ".join(str(p.get("name", "WSL")) for p in wsl_targets[:3])
        extra = f" +{len(wsl_targets) - 3} more" if len(wsl_targets) > 3 else ""
        wt_target_note = f"{len(wsl_targets)} WSL profile(s) [{names}{extra}] (non-WSL untouched{default_updated_note})"
    else:
        wt_target_note = "scheme registered (no WSL profile matched; non-WSL untouched)"

    # Merge keybindings without duplicating existing keys/ids
    kb_key = "keybindings" if "keybindings" in current else ("actions" if "actions" in current else "keybindings")
    existing_kb = current.setdefault(kb_key, [])
    existing_keys = set()
    for item in existing_kb:
        if not isinstance(item, dict):
            continue
        k_raw = item.get("keys", "")
        if isinstance(k_raw, list):
            for k_elem in k_raw:
                existing_keys.add(str(k_elem).lower())
        elif k_raw:
            existing_keys.add(str(k_raw).lower())
    for item in tpl.get("keybindings", []):
        k_val = str(item.get("keys", "")).lower()
        if k_val and k_val not in existing_keys:
            existing_kb.append(item)
            existing_keys.add(k_val)

    if not ui.dry_run:
        tmp_path = wt_settings.with_name("settings.json.hyperion.tmp")
        with open(tmp_path, "w", encoding="utf-8", newline="\n") as f:
            json.dump(current, f, indent=4)
            f.write("\n")
        os.replace(tmp_path, wt_settings)

    return f"Hyperion Carbon + wallpaper -> {wt_target_note}"


def _render_ps_wsl_handoff_block(active_profile):
    safe_prof = str(active_profile or "WSL").replace("'", "''")
    return (
        f"{PS_HOOK_START}\n"
        "function global:wsl {\n"
        "    $wslExe = Join-Path $env:SystemRoot 'System32\\wsl.exe'\n"
        "    $wtExe  = Join-Path $env:LOCALAPPDATA 'Microsoft\\WindowsApps\\wt.exe'\n"
        "    $isInteractive = $true\n"
        "    try {\n"
        "        if ([Console]::IsInputRedirected -or [Console]::IsOutputRedirected -or $MyInvocation.ExpectingInput) {\n"
        "            $isInteractive = $false\n"
        "        }\n"
        "    } catch { $isInteractive = $false }\n"
        "    if (-not $isInteractive -or -not (Test-Path $wtExe)) {\n"
        "        & $wslExe @args\n"
        "        return\n"
        "    }\n"
        f"    $targetProfile = '{safe_prof}'\n"
        "    $handoff = $false\n"
        "    if ($args.Count -eq 0) {\n"
        "        $handoff = $true\n"
        "    } elseif ($args.Count -eq 2 -and ($args[0] -eq '-d' -or $args[0] -eq '--distribution')) {\n"
        "        $targetProfile = [string]$args[1]\n"
        "        $handoff = $true\n"
        "    }\n"
        "    if ($handoff) {\n"
        "        if ($env:WT_SESSION) {\n"
        "            & $wtExe -w 0 new-tab --profile $targetProfile\n"
        "        } else {\n"
        "            & $wtExe new-tab --profile $targetProfile\n"
        "        }\n"
        "        return\n"
        "    }\n"
        "    & $wslExe @args\n"
        "}\n"
        f"{PS_HOOK_END}\n"
    )


def _patch_ps_profile_file(profile_path, block_text, backup_dir=None):
    p = Path(profile_path)
    orig = p.read_text(encoding="utf-8-sig", errors="ignore") if p.is_file() else ""
    if p.is_file() and backup_dir is not None:
        backup_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(p, backup_dir / f"{p.parent.name}-{p.name}")
        orig_bak = p.with_name(f"{p.name}.hyperion-bak")
        if not orig_bak.exists():
            shutil.copy2(p, orig_bak)

    lines = orig.splitlines()
    out = []
    i = 0
    while i < len(lines):
        if lines[i].strip() == PS_HOOK_START:
            i += 1
            while i < len(lines) and lines[i].strip() != PS_HOOK_END:
                i += 1
            if i < len(lines) and lines[i].strip() == PS_HOOK_END:
                i += 1
            continue
        out.append(lines[i])
        i += 1
    while out and out[-1].strip() == "":
        out.pop()
    if out:
        out.append("")
    out.extend(block_text.rstrip("\n").splitlines())
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(out) + "\n")


def configure_windows_wsl_handoff(
    ui, win_paths, backup_dir, update_cb,
    active_profile="", rewrite_existing_shortcuts=False, enable_cmd_shim=True,
):
    """Wire Start Menu 'Hyperion WSL' launcher, PowerShell $PROFILE wsl handoff & safe interactive CMD doskey shim (Stealth OFF)."""
    if not win_paths or not win_paths.get("user_wsl"):
        raise StepWarning("Windows profile unreachable via WSL interop")

    distro = active_profile or os.environ.get("WSL_DISTRO_NAME", "").strip() or "WSL"
    wt_settings = find_windows_terminal_settings(win_paths)
    # Resolve the exact WT display name of the active WSL profile (e.g. 'Ubuntu 26.04.1 LTS' vs 'Ubuntu-26.04')
    if wt_settings and wt_settings.is_file():
        try:
            cur_wt = json.loads(strip_jsonc(wt_settings.read_text(encoding="utf-8-sig")))
            plist = cur_wt.get("profiles", {}).get("list", [])
            t_guid = wt_wsl_profile_guid(distro).lower()
            for prof in plist:
                if not isinstance(prof, dict) or _is_non_wsl_profile(prof):
                    continue
                if str(prof.get("guid", "")).strip().lower() == t_guid or _distro_fuzzy_match(str(prof.get("name", "")), distro):
                    if prof.get("name"):
                        distro = str(prof["name"]).strip()
                    break
        except Exception:
            pass

    if ui.dry_run:
        return f"would wire Start Menu 'Hyperion WSL.lnk', PowerShell $PROFILE & CMD shim -> '{distro}'"

    parts_done = []

    # 1. PowerShell $PROFILE handoff (Windows PowerShell 5.1 + PowerShell 7 if present, OneDrive MyDocuments aware)
    docs_wsl = Path(win_paths["docs_wsl"]) if win_paths.get("docs_wsl") else (Path(win_paths["user_wsl"]) / "Documents")
    block = _render_ps_wsl_handoff_block(distro)
    ps_targets = [docs_wsl / "WindowsPowerShell/Microsoft.PowerShell_profile.ps1"]
    ps7_dir = docs_wsl / "PowerShell"
    if ps7_dir.is_dir() or shutil.which("pwsh.exe"):
        ps_targets.append(ps7_dir / "Microsoft.PowerShell_profile.ps1")

    update_cb("wiring PowerShell $PROFILE wsl handoff...")
    ps_ok = 0
    for prof_path in ps_targets:
        try:
            _patch_ps_profile_file(prof_path, block, backup_dir=backup_dir)
            ps_ok += 1
        except Exception:
            pass
    if ps_ok:
        # Ensure CurrentUser ExecutionPolicy allows local profile script without red startup error
        ep_ps = (
            "$eff = Get-ExecutionPolicy; "
            "$cur = Get-ExecutionPolicy -Scope CurrentUser; "
            "if ($eff -eq 'Restricted' -and ($cur -eq 'Undefined' -or $cur -eq 'Restricted')) { "
            "  try { Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned -Force } catch {} "
            "}"
        )
        try:
            run_powershell(ep_ps, timeout=15)
        except Exception:
            pass
        parts_done.append("PowerShell $PROFILE")

    # 2. Start Menu shortcut 'Hyperion WSL.lnk' (+ optional existing user Start Menu distro shortcut update with backup)
    update_cb("creating Start Menu 'Hyperion WSL' launcher...")
    safe_distro_ps = distro.replace("'", "''")
    rewrite_flag = "$true" if rewrite_existing_shortcuts else "$false"
    manifest_wsl = Path.home() / ".config/hyperion/backups/shortcuts/manifest.json"
    shortcut_ps = f"""
$ErrorActionPreference = 'SilentlyContinue'
$wt = Join-Path $env:LOCALAPPDATA 'Microsoft\\WindowsApps\\wt.exe'
$wslIcon = Join-Path $env:SystemRoot 'System32\\wsl.exe,0'
$programs = Join-Path ([Environment]::GetFolderPath('ApplicationData')) 'Microsoft\\Windows\\Start Menu\\Programs'
if ((Test-Path $wt) -and (Test-Path $programs)) {{
    $ws = New-Object -ComObject WScript.Shell
    $lnkPath = Join-Path $programs 'Hyperion WSL.lnk'
    $sc = $ws.CreateShortcut($lnkPath)
    $sc.TargetPath = $wt
    $sc.Arguments = '-p "{safe_distro_ps}"'
    $sc.WorkingDirectory = $env:USERPROFILE
    $sc.IconLocation = $wslIcon
    $sc.Description = 'Hyperion Sovereign Terminal Workspace'
    $sc.Save()

    if ({rewrite_flag}) {{
        $updated = @()
        Get-ChildItem -Path $programs -Filter '*.lnk' -File | Where-Object {{ $_.Name -ne 'Hyperion WSL.lnk' }} | ForEach-Object {{
            $c = $ws.CreateShortcut($_.FullName)
            $tp = [string]$c.TargetPath
            if ($tp -match 'wsl\\.exe$' -or ($_.BaseName -match '^(WSL|Ubuntu|Kali|Debian|Arch|CachyOS|Fedora)' -and $tp -match 'wsl')) {{
                $updated += [PSCustomObject]@{{
                    Path = $_.FullName
                    TargetPath = $c.TargetPath
                    Arguments = $c.Arguments
                    WorkingDirectory = $c.WorkingDirectory
                    IconLocation = $c.IconLocation
                }}
                $c.TargetPath = $wt
                $c.Arguments = '-p "{safe_distro_ps}"'
                $c.Save()
            }}
        }}
        if ($updated.Count -gt 0) {{
            [Console]::OutputEncoding = [System.Text.Encoding]::UTF8
            $updated | ConvertTo-Json -Compress
        }}
    }}
}}
"""
    try:
        res_sc = run_powershell(shortcut_ps, timeout=20)
        if res_sc and res_sc.returncode == 0:
            parts_done.append("Start Menu 'Hyperion WSL'")
            if rewrite_existing_shortcuts and res_sc.stdout.strip():
                try:
                    raw_j = json.loads(res_sc.stdout.strip().splitlines()[-1])
                    entries = raw_j if isinstance(raw_j, list) else [raw_j]
                    manifest_wsl.parent.mkdir(parents=True, exist_ok=True)
                    existing_m = json.loads(manifest_wsl.read_text(encoding="utf-8")) if manifest_wsl.is_file() else []
                    known_paths = {e.get("Path") for e in existing_m if isinstance(e, dict)}
                    for ent in entries:
                        if isinstance(ent, dict) and ent.get("Path") not in known_paths:
                            existing_m.append(ent)
                    with open(manifest_wsl, "w", encoding="utf-8", newline="\n") as f:
                        json.dump(existing_m, f, indent=2)
                        f.write("\n")
                except Exception:
                    pass
    except Exception:
        pass

    # 3. Optional safe interactive CMD doskey shim (guarded so cmd /c & .bat scripts are NEVER affected)
    if enable_cmd_shim:
        update_cb("installing interactive CMD wsl shim...")
        user_wsl = Path(win_paths["user_wsl"])
        shim_path = user_wsl / ".hyperion-wsl-shim.cmd"
        init_path = user_wsl / ".hyperion-cmd-init.cmd"
        safe_distro_cmd = distro.replace('"', "")
        shim_body = (
            "@echo off\r\n"
            "setlocal\r\n"
            'if "%~1"=="" goto :handoff_default\r\n'
            'if /I "%~1"=="-d" if not "%~2"=="" if "%~3"=="" goto :handoff_distro\r\n'
            'if /I "%~1"=="--distribution" if not "%~2"=="" if "%~3"=="" goto :handoff_distro\r\n'
            '"%SystemRoot%\\System32\\wsl.exe" %*\r\n'
            "exit /b %ERRORLEVEL%\r\n"
            "\r\n"
            ":handoff_default\r\n"
            'if not exist "%LOCALAPPDATA%\\Microsoft\\WindowsApps\\wt.exe" (\r\n'
            '    "%SystemRoot%\\System32\\wsl.exe"\r\n'
            "    exit /b %ERRORLEVEL%\r\n"
            ")\r\n"
            "if defined WT_SESSION (\r\n"
            f'    start "" "%LOCALAPPDATA%\\Microsoft\\WindowsApps\\wt.exe" -w 0 new-tab --profile "{safe_distro_cmd}"\r\n'
            ") else (\r\n"
            f'    start "" "%LOCALAPPDATA%\\Microsoft\\WindowsApps\\wt.exe" new-tab --profile "{safe_distro_cmd}"\r\n'
            ")\r\n"
            "exit /b 0\r\n"
            "\r\n"
            ":handoff_distro\r\n"
            'if not exist "%LOCALAPPDATA%\\Microsoft\\WindowsApps\\wt.exe" (\r\n'
            '    "%SystemRoot%\\System32\\wsl.exe" %*\r\n'
            "    exit /b %ERRORLEVEL%\r\n"
            ")\r\n"
            "if defined WT_SESSION (\r\n"
            '    start "" "%LOCALAPPDATA%\\Microsoft\\WindowsApps\\wt.exe" -w 0 new-tab --profile "%~2"\r\n'
            ") else (\r\n"
            '    start "" "%LOCALAPPDATA%\\Microsoft\\WindowsApps\\wt.exe" new-tab --profile "%~2"\r\n'
            ")\r\n"
            "exit /b 0\r\n"
        )
        init_body = (
            "@echo off\r\n"
            "setlocal EnableExtensions\r\n"
            'set "_hcl=%CMDCMDLINE:"=%"\r\n'
            'if /I not "%_hcl: /c =%"=="%_hcl%" exit /b 0\r\n'
            'if /I not "%_hcl: /k =%"=="%_hcl%" exit /b 0\r\n'
            "endlocal\r\n"
            'if exist "%USERPROFILE%\\.hyperion-wsl-shim.cmd" (\r\n'
            '    "%SystemRoot%\\System32\\doskey.exe" wsl="%USERPROFILE%\\.hyperion-wsl-shim.cmd" $*\r\n'
            ")\r\n"
        )
        try:
            shim_path.write_bytes(shim_body.encode("utf-8"))
            init_path.write_bytes(init_body.encode("utf-8"))
            autorun_ps = r"""
$ErrorActionPreference = 'SilentlyContinue'
$reg = 'HKCU:\Software\Microsoft\Command Processor'
if (-not (Test-Path $reg)) { New-Item -Path $reg -Force | Out-Null }
$cur = [string](Get-ItemProperty -Path $reg -Name 'AutoRun' -ErrorAction SilentlyContinue).AutoRun
$clause = 'if exist "%USERPROFILE%\.hyperion-cmd-init.cmd" call "%USERPROFILE%\.hyperion-cmd-init.cmd"'
$cleaned = ($cur -split '\s*&\s*' | Where-Object { $_ -and $_ -notmatch '\.hyperion-cmd-init\.cmd' }) -join ' & '
$next = if ($cleaned) { "$cleaned & $clause" } else { $clause }
Set-ItemProperty -Path $reg -Name 'AutoRun' -Value $next -Type ExpandString
"""
            res_cmd = run_powershell(autorun_ps, timeout=15)
            if res_cmd and res_cmd.returncode == 0:
                parts_done.append("CMD doskey shim")
        except Exception:
            pass

    if not parts_done:
        raise StepWarning("Windows launcher handoff skipped (PowerShell interop unavailable)")
    return f"{', '.join(parts_done)} -> '{distro}'"


def export_linux_terminal_themes(ui, conf_dir, repo_dir, update_cb):
    themes_dir = conf_dir / "themes"
    wall_dst = conf_dir / "Hyperion-BG.jpg"
    src_wall = repo_dir / "assets/Hyperion-BG.jpg"

    kitty_theme = """# Hyperion Carbon — include in ~/.config/kitty/kitty.conf:
#   include ~/.config/hyperion/themes/kitty-hyperion-carbon.conf
font_family      JetBrainsMonoNL Nerd Font Mono
font_size        10.5
foreground       #C9D1D9
background       #0B0D11
cursor           #E6EDF3
selection_background #21262D
color0  #161B22
color1  #F85149
color2  #3FB950
color3  #D29922
color4  #6CB6FF
color5  #B392F0
color6  #39C5CF
color7  #B1BAC4
color8  #484F58
color9  #FF7B72
color10 #56D364
color11 #E3B341
color12 #96D0FF
color13 #D2A8FF
color14 #76E3EA
color15 #F0F6FC
"""
    alacritty_theme = """# Hyperion Carbon — import in ~/.config/alacritty/alacritty.toml:
#   general.import = ["~/.config/hyperion/themes/alacritty-hyperion-carbon.toml"]
[font]
size = 10.5
[font.normal]
family = "JetBrainsMonoNL Nerd Font Mono"
[colors.primary]
background = "#0B0D11"
foreground = "#C9D1D9"
[colors.normal]
black = "#161B22"
red = "#F85149"
green = "#3FB950"
yellow = "#D29922"
blue = "#6CB6FF"
magenta = "#B392F0"
cyan = "#39C5CF"
white = "#B1BAC4"
[colors.bright]
black = "#484F58"
red = "#FF7B72"
green = "#56D364"
yellow = "#E3B341"
blue = "#96D0FF"
magenta = "#D2A8FF"
cyan = "#76E3EA"
white = "#F0F6FC"
"""
    ghostty_theme = """# Hyperion Carbon — reference in ~/.config/ghostty/config:
#   config-file = ~/.config/hyperion/themes/ghostty-hyperion-carbon.conf
font-family = JetBrainsMonoNL Nerd Font Mono
font-size = 10.5
background = 0B0D11
foreground = C9D1D9
cursor-color = E6EDF3
selection-background = 21262D
palette = 0=#161B22
palette = 1=#F85149
palette = 2=#3FB950
palette = 3=#D29922
palette = 4=#6CB6FF
palette = 5=#B392F0
palette = 6=#39C5CF
palette = 7=#B1BAC4
palette = 8=#484F58
palette = 9=#FF7B72
palette = 10=#56D364
palette = 11=#E3B341
palette = 12=#96D0FF
palette = 13=#D2A8FF
palette = 14=#76E3EA
palette = 15=#F0F6FC
"""
    konsole_theme = """[Background]
Color=11,13,17
[BackgroundIntense]
Color=22,27,34
[Color0]
Color=22,27,34
[Color0Intense]
Color=72,79,88
[Color1]
Color=248,81,73
[Color1Intense]
Color=255,123,114
[Color2]
Color=63,185,80
[Color2Intense]
Color=86,211,100
[Color3]
Color=210,153,34
[Color3Intense]
Color=227,179,65
[Color4]
Color=108,182,255
[Color4Intense]
Color=150,208,255
[Color5]
Color=179,146,240
[Color5Intense]
Color=210,168,255
[Color6]
Color=57,197,207
[Color6Intense]
Color=118,227,234
[Color7]
Color=177,186,196
[Color7Intense]
Color=240,246,252
[Foreground]
Color=201,209,217
[ForegroundIntense]
Color=240,246,252
[General]
Description=Hyperion Carbon
Opacity=1
Wallpaper=
WallpaperOpacity=0.28
"""
    wezterm_theme = """-- Hyperion Carbon — require in ~/.config/wezterm/wezterm.lua
return {
  foreground = '#C9D1D9',
  background = '#0B0D11',
  cursor_bg = '#E6EDF3',
  cursor_border = '#E6EDF3',
  selection_bg = '#21262D',
  ansi = { '#161B22', '#F85149', '#3FB950', '#D29922', '#6CB6FF', '#B392F0', '#39C5CF', '#B1BAC4' },
  brights = { '#484F58', '#FF7B72', '#56D364', '#E3B341', '#96D0FF', '#D2A8FF', '#76E3EA', '#F0F6FC' },
}
"""
    foot_theme = """# Hyperion Carbon — include in ~/.config/foot/foot.ini:
#   include=~/.config/hyperion/themes/foot-hyperion-carbon.ini
[main]
font=JetBrainsMonoNL Nerd Font Mono:size=10.5
[colors]
background=0b0d11
foreground=c9d1d9
regular0=161b22
regular1=f85149
regular2=3fb950
regular3=d29922
regular4=6cb6ff
regular5=b392f0
regular6=39c5cf
regular7=b1bac4
bright0=484f58
bright1=ff7b72
bright2=56d364
bright3=e3b341
bright4=96d0ff
bright5=d2a8ff
bright6=76e3ea
bright7=f0f6fc
"""
    catalog = {
        "kitty": ("kitty-hyperion-carbon.conf", kitty_theme),
        "alacritty": ("alacritty-hyperion-carbon.toml", alacritty_theme),
        "ghostty": ("ghostty-hyperion-carbon.conf", ghostty_theme),
        "konsole": ("HyperionCarbon.colorscheme", konsole_theme),
        "wezterm": ("wezterm-hyperion-carbon.lua", wezterm_theme),
        "foot": ("foot-hyperion-carbon.ini", foot_theme),
    }
    detected = [t for t in catalog if shutil.which(t)]
    selected = detected if detected else ["kitty", "alacritty", "ghostty", "konsole"]

    update_cb("writing selective Linux terminal themes...")
    if not ui.dry_run:
        themes_dir.mkdir(parents=True, exist_ok=True)
        for term_key in selected:
            fname, body = catalog[term_key]
            with open(themes_dir / fname, "w", encoding="utf-8", newline="\n") as f:
                f.write(body)
        # Also drop Konsole colorscheme into Konsole's native user dir if Konsole is installed
        if "konsole" in detected:
            konsole_dir = Path.home() / ".local/share/konsole"
            konsole_dir.mkdir(parents=True, exist_ok=True)
            with open(konsole_dir / "HyperionCarbon.colorscheme", "w", encoding="utf-8", newline="\n") as f:
                f.write(konsole_theme)
        if src_wall.exists():
            shutil.copy2(src_wall, wall_dst)

    hint = f" ({', '.join(selected)})"
    return f"exported selective themes{hint}"


def install_core_files(
    ui, repo_dir, operator_name, device_name, platform_id, wsl_label,
    wsl_env, active_shell, os_info, pkg_mgr, backup_dir, update_cb,
):
    home = Path.home()
    local_bin = home / ".local/bin"
    conf_dir = home / ".config/hyperion"
    starship_dst = conf_dir / "starship.toml"
    env_dst = conf_dir / "hyperion.env"
    ws_dst = conf_dir / "workspaces.conf"
    meta_dst = conf_dir / "install.meta"

    shell_rc_map = {
        "bash": home / ".bashrc",
        "zsh": home / ".zshrc",
        "fish": home / ".config/fish/conf.d/hyperion.fish",
    }
    shell_rc = shell_rc_map.get(active_shell, home / ".bashrc")

    update_cb("backing up existing shell configs...")
    backed_up = []
    if not ui.dry_run:
        backup_dir.mkdir(parents=True, exist_ok=True)
        if shell_rc.exists():
            shutil.copy2(shell_rc, backup_dir / shell_rc.name)
            backed_up.append(shell_rc.name)

    update_cb(f"installing selective runtime ({'WSL' if wsl_env else 'Linux'} · {active_shell})...")
    # Selective binary deployment: skip Windows clip.exe wrapper on Native Linux
    skip_bins = {"hyperion-installer.py"}
    if not wsl_env:
        skip_bins.add("tmux-clip")
    bin_files = [
        p for p in sorted((repo_dir / "bin").iterdir())
        if p.is_file() and p.name not in skip_bins
    ]
    if not ui.dry_run:
        local_bin.mkdir(parents=True, exist_ok=True)
        conf_dir.mkdir(parents=True, exist_ok=True)
        for f in bin_files:
            dst = local_bin / f.name
            shutil.copy2(f, dst)
            os.chmod(dst, 0o755)
        if not wsl_env and (local_bin / "tmux-clip").exists():
            (local_bin / "tmux-clip").unlink(missing_ok=True)

        uninst = repo_dir / "uninstall.sh"
        if uninst.exists():
            dst_u = conf_dir / "uninstall.sh"
            shutil.copy2(uninst, dst_u)
            os.chmod(dst_u, 0o755)

        # Zero-mutation Starship isolation: live inside ~/.config/hyperion/starship.toml (never overwrite distro config)
        shutil.copy2(repo_dir / "config/starship.toml", starship_dst)
        shutil.copy2(repo_dir / "config/hws.sh", conf_dir / "hws.sh")

        # Selective shell adapter deployment (install ONLY the active shell's module)
        if active_shell == "fish":
            shutil.copy2(repo_dir / "config/hyperion.fish", conf_dir / "hyperion.fish")
        elif active_shell == "zsh":
            shutil.copy2(repo_dir / "config/zshrc.hyperion.sh", conf_dir / "zshrc.sh")
        else:
            shutil.copy2(repo_dir / "config/bashrc.hyperion.sh", conf_dir / "bashrc.sh")

        ver_file = repo_dir / "VERSION"
        if ver_file.is_file():
            shutil.copy2(ver_file, conf_dir / "VERSION")
        else:
            with open(conf_dir / "VERSION", "w", encoding="utf-8", newline="\n") as f:
                f.write(VERSION + "\n")
        default_bg = repo_dir / "assets/Hyperion-BG.jpg"
        if default_bg.is_file():
            shutil.copy2(default_bg, conf_dir / "Hyperion-BG.jpg")

        # Create or safely update hyperion.env while preserving existing user settings
        if not env_dst.exists():
            raw_tpl = (repo_dir / "config/hyperion.env.example").read_text(encoding="utf-8")
            lines = []
            for ln in raw_tpl.splitlines():
                if ln.startswith("HYPERION_USER="):
                    lines.append(f"HYPERION_USER={format_env_value(operator_name)}")
                else:
                    lines.append(ln)
            with open(env_dst, "w", encoding="utf-8", newline="\n") as f:
                f.write("\n".join(lines) + "\n")
        else:
            existing = read_existing_env(env_dst)
            raw_lines = env_dst.read_text(encoding="utf-8", errors="ignore").splitlines()
            if operator_name and existing.get("HYPERION_USER") != operator_name:
                replaced = False
                for idx, ln in enumerate(raw_lines):
                    if ln.startswith("HYPERION_USER="):
                        raw_lines[idx] = f"HYPERION_USER={format_env_value(operator_name)}"
                        replaced = True
                        break
                if not replaced:
                    raw_lines.insert(0, f"HYPERION_USER={format_env_value(operator_name)}")
            defaults = {
                "HYPERION_NET_PROBE": "1",
            }
            for dk, dv in defaults.items():
                if dk not in existing:
                    raw_lines.append(f"{dk}={dv}")
            with open(env_dst, "w", encoding="utf-8", newline="\n") as f:
                f.write("\n".join(raw_lines) + "\n")

        if not ws_dst.exists():
            ws_dst.touch()

        meta = {
            "version": VERSION,
            "repo_dir": str(repo_dir),
            "platform": platform_id,
            "wsl_label": wsl_label,
            "wsl_distro": os.environ.get("WSL_DISTRO_NAME", "").strip(),
            "distro_id": os_info.get("id", "linux"),
            "distro_name": os_info.get("pretty", "Linux"),
            "shell": active_shell,
            "pkg_manager": pkg_mgr or "",
            "device_name": device_name,
            "installed_at": datetime.datetime.now().isoformat(),
            "backup_dir": str(backup_dir),
        }
        with open(meta_dst, "w", encoding="utf-8", newline="\n") as f:
            json.dump(meta, f, indent=2)
            f.write("\n")

    update_cb(f"wiring {active_shell} hook ({shell_rc.name})...")
    if active_shell == "fish":
        fish_loader = (
            f"{HOOK_START}\n"
            'if test -f "$HOME/.config/hyperion/hyperion.fish"\n'
            '    source "$HOME/.config/hyperion/hyperion.fish"\n'
            "end\n"
            f"{HOOK_END}\n"
        )
        if not ui.dry_run:
            shell_rc.parent.mkdir(parents=True, exist_ok=True)
            with open(shell_rc, "w", encoding="utf-8", newline="\n") as f:
                f.write(fish_loader)
    elif active_shell == "zsh":
        patch_shell_rc(
            shell_rc,
            '[ -f "$HOME/.config/hyperion/zshrc.sh" ] && source "$HOME/.config/hyperion/zshrc.sh"',
            dry_run=ui.dry_run,
        )
    else:
        patch_shell_rc(
            shell_rc,
            '[ -f "$HOME/.config/hyperion/bashrc.sh" ] && source "$HOME/.config/hyperion/bashrc.sh"',
            dry_run=ui.dry_run,
        )

    detail = f"{len(bin_files)} binaries + {active_shell} module"
    if backed_up:
        detail += f" (backed up {', '.join(backed_up)})"
    return detail


def install_global_system_hooks(ui, repo_dir, wsl_env, existing_env, update_cb):
    """Install root-owned /usr/local/bin + /etc/hyperion hooks for `wsl -u root` & multi-user (Stealth OFF only)."""
    if existing_env.get("HYPERION_STEALTH") == "1":
        raise StepSkipped("skipped in stealth mode (zero global /etc traces)")
    if is_immutable_os():
        raise StepSkipped("immutable OS (user-space only)")
    is_root = getattr(os, "geteuid", lambda: 1000)() == 0
    has_sudo = is_root or (bool(shutil.which("sudo")) and subprocess.run(["sudo", "-n", "true"], capture_output=True).returncode == 0)
    if not has_sudo:
        raise StepSkipped("user-only install (re-run with sudo for root/multi-user hooks)")
    if ui.dry_run:
        return "would sync root-owned /usr/local/bin + /etc/hyperion & /root/.bashrc"

    sudo = [] if is_root else ["sudo"]
    update_cb("installing root-owned shared runtime (/usr/local/bin + /etc/hyperion)...")
    skip_bins = {"hyperion-installer.py"}
    if not wsl_env:
        skip_bins.add("tmux-clip")

    subprocess.run(sudo + ["mkdir", "-p", "/usr/local/bin", "/etc/hyperion"], check=False)
    for f in sorted((repo_dir / "bin").iterdir()):
        if f.is_file() and f.name not in skip_bins:
            dst = f"/usr/local/bin/{f.name}"
            subprocess.run(sudo + ["install", "-m", "755", "-o", "root", "-g", "root", str(f), dst], check=False)

    for src_rel, dst_name in (
        ("config/bashrc.hyperion.sh", "bashrc.sh"),
        ("config/zshrc.hyperion.sh", "zshrc.sh"),
        ("config/hws.sh", "hws.sh"),
        ("config/starship.toml", "starship.toml"),
        ("VERSION", "VERSION"),
        ("assets/Hyperion-BG.jpg", "Hyperion-BG.jpg"),
    ):
        sp = repo_dir / src_rel
        if sp.is_file():
            subprocess.run(sudo + ["install", "-m", "644", "-o", "root", "-g", "root", str(sp), f"/etc/hyperion/{dst_name}"], check=False)

    # Clean non-secret shared hyperion.env (no personal HYPERION_USER or /home paths -> root sees ROOT@HOST)
    shared_env = (
        "# Hyperion system-wide defaults (root-owned, Stealth OFF)\n"
        "HYPERION_HUD_ENABLED=1\n"
        "HYPERION_BOOT_ENABLED=1\n"
        "HYPERION_WS_ENABLED=1\n"
        "HYPERION_NET_PROBE=1\n"
    )
    subprocess.run(sudo + ["tee", "/etc/hyperion/hyperion.env"], input=shared_env, text=True, stdout=subprocess.DEVNULL, check=False)
    subprocess.run(sudo + ["chmod", "644", "/etc/hyperion/hyperion.env"], check=False)

    global_hook_py = r"""
import sys
from pathlib import Path
S, E = "# >>> hyperion global >>>", "# <<< hyperion global <<<"
block = [
    S,
    'if [[ $- == *i* ]] && [ -t 0 ] && [ -t 1 ] && [ ! -f "$HOME/.config/hyperion/bashrc.sh" ] && [ -f "/etc/hyperion/bashrc.sh" ]; then',
    '    source "/etc/hyperion/bashrc.sh"',
    'fi',
    E,
]
for raw_p in sys.argv[1:]:
    p = Path(raw_p)
    if not p.parent.exists():
        continue
    lines = p.read_text(encoding="utf-8", errors="ignore").splitlines() if p.exists() else []
    out, i = [], 0
    while i < len(lines):
        if lines[i].strip() == S:
            i += 1
            while i < len(lines) and lines[i].strip() != E:
                i += 1
            i += 1
            continue
        out.append(lines[i])
        i += 1
    while out and out[-1].strip() == "":
        out.pop()
    if out:
        out.append("")
    out.extend(block)
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(out) + "\n")
"""
    subprocess.run(sudo + ["python3", "-c", global_hook_py, "/etc/bash.bashrc", "/root/.bashrc"], check=False)
    return "root-owned /etc/hyperion + /etc/bash.bashrc & /root/.bashrc"


def run_smoke_test(ui, repo_dir, wsl_env, update_cb):
    update_cb("verifying Python modules & binaries...")
    if ui.dry_run:
        return "dry-run checks passed"
    local_bin = Path.home() / ".local/bin"
    for script in ("hyperion-top.py", "hyperion-boot.py", "hyperion", "hyperion-vault", "hyperion-gate"):
        target = local_bin / script
        res = subprocess.run([sys.executable, "-m", "py_compile", str(target)], capture_output=True, text=True)
        if res.returncode != 0:
            raise InstallError(f"Syntax error in {script}: {res.stderr.strip()}")
    if wsl_env and not os.access(local_bin / "tmux-clip", os.X_OK):
        raise InstallError("tmux-clip was not installed as executable in ~/.local/bin/tmux-clip")
    if not shutil.which("tmux"):
        raise StepWarning("tmux not found on PATH; HUD will fall back to boot-only mode")
    return "all entrypoints verified"


def parse_args():
    p = argparse.ArgumentParser(description="Hyperion TUI Installer")
    p.add_argument("--repo-dir", required=True, help="Path to Hyperion repository root")
    p.add_argument("--quick", "-y", "--yes", dest="quick", action="store_true", help="Non-interactive install with defaults")
    p.add_argument("--dry-run", action="store_true", help="Preview installation steps without modifying files")
    p.add_argument("--user", dest="operator", default="", help="Operator display name for HUD header")
    p.add_argument(
        "--target",
        choices=("auto", "wsl3", "wsl2", "wsl1", "linux"),
        default="auto",
        help="Target environment profile (default: auto; WSL 3 is the primary WSL profile)",
    )
    p.add_argument(
        "--shell",
        choices=("auto", "bash", "zsh", "fish"),
        default="auto",
        help="Target login shell adapter to install (default: auto-detect from $SHELL)",
    )
    p.add_argument("--no-font", action="store_true", help="Skip Nerd Font installation")
    p.add_argument("--no-terminal", action="store_true", help="Skip terminal theme & wallpaper setup")
    p.add_argument("--no-handoff", action="store_true", help="Skip Windows Start Menu & PowerShell/CMD wsl handoff setup")
    p.add_argument("--no-launch", action="store_true", help="Do not prompt to launch Hyperion after install")
    return p.parse_args()


def main():
    global VERSION
    args = parse_args()
    repo_dir = Path(args.repo_dir).resolve()
    VERSION = read_repo_version(repo_dir)
    home = Path.home()
    conf_dir = home / ".config/hyperion"
    local_bin = home / ".local/bin"
    ts = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    backup_dir = conf_dir / "backups" / ts
    log_path = (
        Path(tempfile.gettempdir()) / f"hyperion-install-{ts}.log"
        if args.dry_run
        else conf_dir / "logs" / f"install-{ts}.log"
    )

    ui = InstallerUI(log_path, dry_run=args.dry_run)
    ui.banner()

    wsl_info = detect_wsl_info()
    if args.target == "auto":
        wsl_env = wsl_info["is_wsl"]
        platform_id = f"wsl{wsl_info['major']}" if wsl_env else "linux"
        wsl_label = f"WSL {wsl_info['major']}" if wsl_env else "Native Linux"
        env_badge = wsl_info["label"] if wsl_env else "Native Linux"
    elif args.target == "linux":
        wsl_env = False
        platform_id = "linux"
        wsl_label = "Native Linux"
        env_badge = "Native Linux"
    else:
        wsl_env = True
        platform_id = args.target
        major_num = args.target[-1]
        wsl_label = f"WSL {major_num}"
        env_badge = f"WSL {major_num}" + (f" ({wsl_info['version']})" if wsl_info["version"] else "")

    os_info = detect_os_info()
    os_name = os_info["pretty"]
    pkg_mgr = detect_pkg_manager()
    term_name = detect_terminal_name()
    py_ver = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
    raw_shell = os.path.basename(os.environ.get("SHELL", "bash"))
    active_shell = detect_active_shell(args.shell)
    win_paths = get_windows_paths() if wsl_env else None
    device_name = (
        (win_paths or {}).get("computer_name")
        or socket.gethostname()
        or "WORKSTATION"
    ).strip().upper()

    env_display = f"{os_name} · {env_badge}"
    if wsl_env and wsl_info["has_wslc"]:
        env_display += " · wslc"

    ui.info_grid([
        ("Environment", env_display),
        ("Runtime", f"Python {py_ver} · {active_shell} · {pkg_mgr or ('immutable' if is_immutable_os() else 'manual pkg')}"),
        ("Terminal", term_name),
    ])

    if raw_shell not in ("bash", "zsh", "fish"):
        print(
            f"  {AMB}!{RST} {DIM}Detected login shell '{raw_shell}'. Installing {active_shell} hook adapter.{RST}\n"
        )

    # Minimalist, professional prompts
    existing_env = read_existing_env(conf_dir / "hyperion.env")
    default_user = args.operator or existing_env.get("HYPERION_USER") or os.environ.get("USER") or getpass.getuser() or "USER"

    configure_visual = not args.no_terminal
    install_font = not args.no_font
    configure_handoff = (not args.no_terminal) and (not args.no_handoff)
    set_default_wsl = None
    rewrite_existing_shortcuts = False

    interactive = (not args.quick) and sys.stdin.isatty()
    if interactive:
        ui.section("Setup")
        operator_name = ui.prompt_text(f"Operator name (e.g. {default_user})", default=default_user, show_default=False)
        if wsl_env and configure_visual:
            configure_visual = ui.prompt_yes_no(
                f"Configure Windows Terminal for {wsl_label} (Hyperion Carbon theme, wallpaper & Nerd Font)?",
                default=True,
            )
            install_font = configure_visual and (not args.no_font)
            distro_now = os.environ.get("WSL_DISTRO_NAME", "").strip()
            if configure_visual and distro_now:
                set_default_wsl = ui.prompt_yes_no(
                    f"Set '{distro_now}' as Windows Terminal default profile?",
                    default=False,
                )
            if configure_visual and configure_handoff:
                configure_handoff = ui.prompt_yes_no(
                    "Enable PowerShell/CMD 'wsl' tab handoff & Start Menu 'Hyperion WSL' shortcut?",
                    default=True,
                )
                if configure_handoff:
                    rewrite_existing_shortcuts = ui.prompt_yes_no(
                        "Also redirect existing user Start Menu WSL shortcuts to Windows Terminal (backed up)?",
                        default=False,
                    )
        elif (not wsl_env) and install_font:
            install_font = ui.prompt_yes_no(
                "Install JetBrainsMonoNL Nerd Font (~/.local/share/fonts)?",
                default=True,
            )
        print()
    else:
        operator_name = default_user

    required_pkgs, optional_pkgs = collect_missing_packages(pkg_mgr, wsl_env)
    ensure_sudo_cached(pkg_mgr, required_pkgs + optional_pkgs, args.quick, args.dry_run)

    ui.section("Installing")
    ok = True
    ok = ok and ui.run_step(
        "Core packages",
        lambda cb: install_os_packages(ui, pkg_mgr, required_pkgs, optional_pkgs, cb),
    )
    ok = ok and ui.run_step(
        "Starship prompt",
        lambda cb: install_starship(ui, local_bin, cb),
    )
    if install_font:
        ui.run_step(
            "JetBrainsMono Nerd Font",
            lambda cb: install_nerd_font(ui, wsl_env, win_paths, cb),
        )
    if configure_visual:
        if wsl_env:
            ui.run_step(
                "Windows Terminal",
                lambda cb: configure_windows_terminal(ui, repo_dir, win_paths, backup_dir, cb, set_default_wsl=set_default_wsl),
            )
            if configure_handoff and existing_env.get("HYPERION_STEALTH") != "1":
                ui.run_step(
                    "Windows WSL handoff",
                    lambda cb: configure_windows_wsl_handoff(
                        ui, win_paths, backup_dir, cb,
                        rewrite_existing_shortcuts=rewrite_existing_shortcuts,
                    ),
                )
        else:
            ui.run_step(
                "Terminal themes",
                lambda cb: export_linux_terminal_themes(ui, conf_dir, repo_dir, cb),
            )

    ok = ok and ui.run_step(
        "Hyperion runtime & HWS",
        lambda cb: install_core_files(
            ui, repo_dir, operator_name, device_name, platform_id, wsl_label,
            wsl_env, active_shell, os_info, pkg_mgr, backup_dir, cb,
        ),
    )
    if wsl_env and existing_env.get("HYPERION_STEALTH") != "1":
        ui.run_step(
            "Multi-user & root hooks",
            lambda cb: install_global_system_hooks(ui, repo_dir, wsl_env, existing_env, cb),
        )
    ok = ok and ui.run_step(
        "Verification",
        lambda cb: run_smoke_test(ui, repo_dir, wsl_env, cb),
    )

    print()
    if not ok:
        print(f"  {RED}✗ Installation finished with errors.{RST} See log: {DIM}{log_path}{RST}\n")
        return 1

    # Summary Card (auto-sized so every border row aligns identically)
    status_hdr = "DRY-RUN COMPLETE" if args.dry_run else "HYPERION READY"
    summary_rows = [
        f"Operator     {WHT}{operator_name}{RST} {DIM}· {device_name} · WORKSTATION{RST}",
        f"Customize    {BLU}hyperion user{RST}  ·  {BLU}hyperion host{RST}  ·  {BLU}hyperion bg pick{RST}",
        f"Commands     {BLU}hyperion doctor{RST}  ·  {BLU}hyperion reload{RST}  ·  {BLU}hws help{RST}",
        f"Shortcut     {WHT}Alt + Z{RST} {DIM}toggle fullscreen workspace (hide/show HUD){RST}",
        f"Uninstall    {DIM}hyperion uninstall{RST}",
    ]
    if not args.dry_run:
        summary_rows.append(f"Backups      {DIM}{backup_dir}{RST}")
    if wsl_env and configure_visual:
        summary_rows.append(f"Note         {AMB}Restart Windows Terminal once so font & theme apply.{RST}")
    max_row = max(len(re.sub(r"\x1b\[[0-9;]*m", "", r)) for r in summary_rows)
    inner = max(term_width() - 2, len(status_hdr) + 5, max_row + 4)
    pad = inner - len(status_hdr) - 3
    print(f"{BDR}┌─{RST} {GRN}{status_hdr}{RST} {BDR}{'─' * pad}┐{RST}")
    for row in summary_rows:
        plain_len = len(re.sub(r"\x1b\[[0-9;]*m", "", row))
        sp = inner - 2 - plain_len
        print(f"{BDR}│{RST}  {row}{' ' * max(0, sp)}{BDR}│{RST}")
    print(f"{BDR}└{'─' * inner}┘{RST}\n")

    if interactive and not args.dry_run and not args.no_launch and not os.environ.get("TMUX"):
        if ui.prompt_yes_no("Launch Hyperion now?", default=True):
            return 42  # Signal wrapper install.sh to exec hyperion-launch.sh

    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print(f"\n  {AMB}!{RST} {DIM}Installation cancelled by user.{RST}\n")
        sys.exit(130)
