#!/usr/bin/env python3
import getpass
import json
import math
import os
import platform
import random
import re
import shutil
import socket
import struct
import subprocess
import sys
import time
import urllib.parse

ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")
SYNC_START = "\033[?2026h"
SYNC_END = "\033[?2026l"

BDR = "\033[38;2;48;54;61m"
TRK = "\033[38;2;33;38;45m"
DIM = "\033[38;2;110;118;129m"
SLV = "\033[38;2;177;186;196m"
WHT = "\033[38;2;240;246;252m"
PURE = "\033[1;38;2;255;255;255m"
GLNT = "\033[38;2;226;238;255m"
BLU = "\033[38;2;108;182;255m"
GRN = "\033[38;2;86;211;100m"
AMB = "\033[38;2;227;179;65m"
RST = "\033[0m"

GRAD = [
    "\033[38;2;248;250;252m",
    "\033[38;2;226;232;240m",
    "\033[38;2;203;213;225m",
    "\033[38;2;148;163;184m",
    "\033[38;2;100;116;139m",
    "\033[38;2;71;85;105m",
]

LOGO_LINES = [
    "██╗  ██╗██╗   ██╗██████╗ ███████╗██████╗ ██╗ ██████╗ ███╗   ██╗",
    "██║  ██║╚██╗ ██╔╝██╔══██╗██╔════╝██╔══██╗██║██╔═══██╗████╗  ██║",
    "███████║ ╚████╔╝ ██████╔╝█████╗  ██████╔╝██║██║   ██║██╔██╗ ██║",
    "██╔══██║  ╚██╔╝  ██╔═══╝ ██╔══╝  ██╔══██╗██║██║   ██║██║╚██╗██║",
    "██║  ██║   ██║   ██║     ███████╗██║  ██║██║╚██████╔╝██║ ╚████║",
    "╚═╝  ╚═╝   ╚═╝   ╚═╝     ╚══════╝╚═╝  ╚═╝╚═╝ ╚═════╝ ╚═╝  ╚═══╝",
]

SCRAMBLE = "░▒▓0123456789ABCDEF"
L_BITS = [0x40, 0x04, 0x02, 0x01]
R_BITS = [0x80, 0x20, 0x10, 0x08]

IS_WSL = (
    bool(os.environ.get("WSL_DISTRO_NAME") or os.environ.get("WSL_INTEROP"))
    or os.path.exists("/proc/sys/fs/binfmt_misc/WSLInterop")
    or "microsoft" in platform.release().lower()
)
STDOUT = sys.stdout.buffer


def get_wsl_label():
    """Fast 0ms WSL generation label (prefers recorded install.meta, defaults to WSL 3)."""
    meta_path = os.path.expanduser("~/.config/hyperion/install.meta")
    if os.path.exists(meta_path):
        try:
            with open(meta_path, encoding="utf-8") as f:
                lbl = json.load(f).get("wsl_label", "")
            if lbl.startswith("WSL"):
                return lbl.split("(")[0].strip()
        except Exception:
            pass
    if shutil.which("wslc.exe") or shutil.which("container.exe") or os.path.exists("/mnt/c/Windows/System32/wslc.exe"):
        return "WSL 3"
    rel = platform.release()
    if not os.environ.get("WSL_INTEROP") and "Microsoft" in rel and "standard" not in rel.lower():
        return "WSL 1"
    return "WSL 3"


def get_version_tag():
    for path in (
        os.path.expanduser("~/.config/hyperion/VERSION"),
        os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "VERSION"),
    ):
        if os.path.exists(path):
            try:
                with open(path, encoding="utf-8") as f:
                    v = f.read().strip()
                if v:
                    return f"v{v.lstrip('v')}"
            except Exception:
                pass
    return "v1.0.0"


def get_host_name():
    env_host = os.environ.get("HYPERION_HOST", "").strip()
    if env_host:
        return env_host.upper()
    return socket.gethostname().upper()


def get_device_name():
    env_dev = os.environ.get("HYPERION_DEVICE", "").strip()
    if env_dev:
        return env_dev.upper()
    live_host = socket.gethostname().strip()
    if live_host and live_host.lower() not in ("localhost", "localhost.localdomain"):
        return live_host.upper()
    meta_path = os.path.expanduser("~/.config/hyperion/install.meta")
    if os.path.exists(meta_path):
        try:
            with open(meta_path, encoding="utf-8") as f:
                dev = json.load(f).get("device_name", "").strip()
            if dev:
                return dev.upper()
        except Exception:
            pass
    return (live_host or "WORKSTATION").upper()


def get_operator_name():
    for candidate in (
        os.environ.get("HYPERION_USER", "").strip(),
        os.environ.get("USER", "").strip(),
    ):
        if candidate:
            return candidate.upper()
    try:
        return getpass.getuser().upper()
    except Exception:
        return "USER"


def parse_ollama_endpoint():
    raw = os.environ.get("OLLAMA_HOST", "").strip()
    if not raw:
        return "127.0.0.1", 11434
    if "://" not in raw:
        raw = "http://" + raw
    try:
        parsed = urllib.parse.urlparse(raw)
        host = parsed.hostname or "127.0.0.1"
        if host in ("0.0.0.0", "::", "*"):
            host = "127.0.0.1"
        port = parsed.port or (443 if parsed.scheme == "https" else 11434)
        return host, port
    except Exception:
        return "127.0.0.1", 11434


def ease_out_cubic(t):
    t = max(0.0, min(1.0, t))
    return 1.0 - (1.0 - t) ** 3


def ease_in_out_cubic(t):
    t = max(0.0, min(1.0, t))
    return 4.0 * t * t * t if t < 0.5 else 1.0 - ((-2.0 * t + 2.0) ** 3) / 2.0


class FrameClock:
    def __init__(self, fps=60):
        self.interval = 1.0 / fps
        self.next_t = time.monotonic()

    def tick(self):
        self.next_t += self.interval
        now = time.monotonic()
        rem = self.next_t - now
        if rem > 0:
            time.sleep(rem)
        else:
            self.next_t = now


def write_frame(text):
    STDOUT.write((SYNC_START + "\033[H" + text + SYNC_END).encode("utf-8"))
    STDOUT.flush()


def vlen(s):
    return len(ANSI_RE.sub("", s))


def clip_vis(s, max_w):
    if vlen(s) <= max_w:
        return s
    return f"{SLV}{ANSI_RE.sub('', s)[:max_w]}{RST}"


def center_vis(s, width):
    s = clip_vis(s, width)
    vl = vlen(s)
    pl = (width - vl) // 2
    pr = width - vl - pl
    return (" " * pl) + s + (" " * pr)


def pad_vis(s, width):
    s = clip_vis(s, width)
    return s + (" " * max(0, width - vlen(s)))


def get_os_info():
    name = "Linux"
    try:
        with open("/etc/os-release", encoding="utf-8") as f:
            for line in f:
                if line.startswith("PRETTY_NAME="):
                    name = line.split("=", 1)[1].strip().strip('"')
                    break
    except Exception:
        pass
    short = f"{name} ({get_wsl_label()})" if (IS_WSL and "wsl" not in name.lower()) else name
    return short[:30]


def get_cpu_info():
    model = "x86_64 Processor"
    try:
        with open("/proc/cpuinfo", encoding="utf-8") as f:
            for line in f:
                if line.startswith("model name"):
                    raw = line.split(":", 1)[1]
                    raw = re.sub(r"\(R\)|\(TM\)|AMD |Intel | with .*| CPU.*", "", raw).strip()
                    model = raw
                    break
    except Exception:
        pass
    threads = os.cpu_count() or 1
    return f"{model[:22]} ({threads}T)"


def get_mem_gb():
    try:
        with open("/proc/meminfo", encoding="utf-8") as f:
            for line in f:
                if line.startswith("MemTotal:"):
                    return f"{int(line.split()[1]) / 1048576:.1f} GB"
    except Exception:
        pass
    return "N/A"


def get_disk_info():
    target = "/mnt/c" if (IS_WSL and os.path.exists("/mnt/c")) else "/"
    lbl = "C:" if target == "/mnt/c" else "/"
    try:
        st = os.statvfs(target)
        tot = (st.f_blocks * st.f_frsize) / (1024**3)
        used = max(0, (st.f_blocks - st.f_bfree) * st.f_frsize) / (1024**3)
        pct = (used * 100.0 / tot) if tot else 0.0
        return f"{lbl} {used:.0f}/{tot:.0f} GB ({pct:.0f}%)"
    except Exception:
        return "Mounted"


def get_shell_stack():
    parts = [os.path.basename(os.environ.get("SHELL", "bash"))]
    for tool in ("tmux", "starship"):
        if shutil.which(tool):
            parts.append(tool)
    return " · ".join(parts)


def get_ip():
    try:
        out = subprocess.check_output(
            ["ip", "-4", "-o", "addr", "show", "scope", "global", "up"],
            stderr=subprocess.DEVNULL,
            text=True,
        )
        for line in out.splitlines():
            m = re.search(r"\binet\s+(\d+\.\d+\.\d+\.\d+)/", line)
            if m and not m.group(1).startswith("127."):
                return m.group(1)
    except Exception:
        pass
    try:
        out = subprocess.check_output(
            ["ip", "-4", "route", "get", "1.1.1.1"], stderr=subprocess.DEVNULL, text=True
        )
        m = re.search(r"\bsrc\s+(\d+\.\d+\.\d+\.\d+)", out)
        if m:
            return m.group(1)
    except Exception:
        pass
    for probe_ip in ("10.255.255.255", "1.1.1.1"):
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
                s.connect((probe_ip, 1))
                ip = s.getsockname()[0]
                if ip and not ip.startswith("127."):
                    return ip
        except Exception:
            pass
    try:
        out = subprocess.check_output(
            ["hostname", "-I"], stderr=subprocess.DEVNULL, text=True
        ).strip()
        if out:
            return out.split()[0]
    except Exception:
        pass
    return "127.0.0.1"


def get_dns():
    try:
        with open("/etc/resolv.conf", encoding="utf-8") as f:
            for line in f:
                s = line.strip()
                if s.startswith("nameserver"):
                    p = s.split()
                    if len(p) >= 2:
                        return p[1]
    except Exception:
        pass
    return "None"


def get_vpn_status():
    try:
        for iface in sorted(os.listdir("/sys/class/net")):
            if re.match(r"^(tun|tap|wg|tailscale|ppp)", iface):
                out = subprocess.check_output(
                    ["ip", "-4", "addr", "show", iface],
                    stderr=subprocess.DEVNULL,
                    text=True,
                )
                m = re.search(r"inet (\d+\.\d+\.\d+\.\d+)", out)
                if m:
                    return True, f"{iface} ({m.group(1)})"
    except Exception:
        pass
    return False, "Standby"


def get_ollama_status():
    o_host, o_port = parse_ollama_endpoint()
    is_local = o_host in ("127.0.0.1", "localhost", "::1")
    tag = f":{o_port}" if is_local else f"{o_host}:{o_port}"

    if is_local:
        for path in ("/proc/net/tcp", "/proc/net/tcp6"):
            if not os.path.exists(path):
                continue
            try:
                with open(path, encoding="utf-8", errors="ignore") as f:
                    next(f, None)
                    for line in f:
                        parts = line.split()
                        if len(parts) >= 4 and parts[3] == "0A":
                            if int(parts[1].split(":")[1], 16) == o_port:
                                return True, f"Ollama Ready ({tag})"
            except Exception:
                continue

    if IS_WSL or not is_local:
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.settimeout(0.12)
                s.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii", 1, 0))
                s.connect((o_host, o_port))
                return True, f"Ollama Ready ({tag})"
        except Exception:
            pass
    return False, "Ollama Standby"


def get_runtime_info():
    py_ver = f"Python {sys.version_info.major}.{sys.version_info.minor}"
    has_docker = False
    if os.path.exists("/var/run/docker.sock"):
        try:
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as us:
                us.settimeout(0.08)
                us.connect("/var/run/docker.sock")
                has_docker = True
        except Exception:
            pass
    has_wslc = IS_WSL and bool(
        shutil.which("wslc.exe")
        or shutil.which("container.exe")
        or os.path.exists("/mnt/c/Windows/System32/wslc.exe")
    )
    if has_docker and has_wslc:
        return f"{py_ver} · Docker + wslc"
    if has_wslc:
        return f"{py_ver} · WSL 3 Containers"
    if has_docker:
        return f"{py_ver} · Docker Active"
    return f"{py_ver} · Local Env"


def fmt_check(ok, label, val_str):
    badge = f"{BDR}[{GRN}OK{BDR}]{RST}" if ok else f"{BDR}[{DIM}--{BDR}]{RST}"
    return f"  {badge} {DIM}{label:<8}{RST} {val_str}"


def build_resonance_wave(width, phase, energy=1.0):
    if width < 16:
        return ["", ""]
    rows = 2
    max_lvl = rows * 4
    pts = width * 2
    vals = []
    for i in range(pts):
        pos = i / max(1, pts - 1)
        env = math.sin(math.pi * pos) ** 1.35
        t = phase + i * 0.14
        raw = 0.5 + 0.34 * math.sin(t) + 0.16 * math.sin(t * 2.2 + 0.7)
        lvl = int(round(raw * env * energy * max_lvl))
        vals.append(max(0, min(max_lvl, lvl)))

    out = []
    colors = [SLV, BDR]
    for r in range(rows - 1, -1, -1):
        base = r * 4
        col = colors[rows - 1 - r]
        chars = []
        for x in range(width):
            lv, rv = vals[x * 2], vals[x * 2 + 1]
            code = 0
            for b in range(4):
                if lv > base + b:
                    code |= L_BITS[b]
                if rv > base + b:
                    code |= R_BITS[b]
            chars.append(chr(0x2800 + code))
        out.append(col + "".join(chars) + RST)
    return out


def render_viewport(content_lines, top_l, top_r, bot_l, bot_r, target_h=None, align="center"):
    cols, rows = shutil.get_terminal_size((150, 40))
    fw = max(44, cols - 2)
    iw = fw - 2
    max_h = max(15, rows - 1)
    fh = max_h if target_h is None else max(4, min(max_h, target_h))
    ih = fh - 2

    tl = f" {top_l} "
    tr = f" {top_r} "
    mid_t = iw - vlen(tl) - vlen(tr) - 2
    if mid_t >= 0:
        top_border = f" {BDR}┌─{RST}{tl}{BDR}{'─' * mid_t}{RST}{tr}{BDR}─┐{RST}"
    else:
        top_border = f" {BDR}┌{'─' * iw}┐{RST}"

    bl = f" {bot_l} "
    br = f" {bot_r} "
    mid_b = iw - vlen(bl) - vlen(br) - 2
    if mid_b >= 0:
        bot_border = f" {BDR}└─{RST}{bl}{BDR}{'─' * mid_b}{RST}{br}{BDR}─┘{RST}"
    else:
        bot_border = f" {BDR}└{'─' * iw}┘{RST}"

    vis_content = content_lines[:ih]
    vpad_top = max(0, (ih - len(vis_content)) // 2)
    vpad_bot = max(0, ih - len(vis_content) - vpad_top)

    outer_top = max(0, (max_h - fh) // 2) if (align == "center" and fh < max_h) else 0

    screen = []
    for _ in range(outer_top):
        screen.append("\033[2K")

    screen.append(f"{top_border}\033[K")
    blank_row = f" {BDR}│{RST}{' ' * iw}{BDR}│{RST}\033[K"
    for _ in range(vpad_top):
        screen.append(blank_row)
    for line in vis_content:
        screen.append(f" {BDR}│{RST}{center_vis(line, iw)}{BDR}│{RST}\033[K")
    for _ in range(vpad_bot):
        screen.append(blank_row)
    screen.append(f"{bot_border}\033[K")

    while len(screen) < rows:
        screen.append("\033[2K")

    write_frame("\n".join(screen[:rows]))


def build_dual_col(left_items, right_items, revealed, panel_w):
    col_w = max(24, (panel_w - 5) // 2)
    rows_out = [
        f"{pad_vis(f'{DIM}▸{RST} {SLV}SYSTEM & HARDWARE{RST}', col_w)}  {BDR}│{RST}  {pad_vis(f'{DIM}▸{RST} {SLV}NETWORK & RUNTIME{RST}', col_w)}",
        f"{BDR}{'─' * col_w}──┼──{'─' * col_w}{RST}",
    ]
    for i in range(len(left_items)):
        l_txt = left_items[i] if revealed > (i * 2) else f"  {TRK}· checking hardware...{RST}"
        r_txt = right_items[i] if revealed > (i * 2 + 1) else f"  {TRK}· probing services...{RST}"
        rows_out.append(f"{pad_vis(l_txt, col_w)}  {BDR}│{RST}  {pad_vis(r_txt, col_w)}")
    return rows_out


def parse_boot_fps():
    try:
        return max(15, min(60, int(os.environ.get("HYPERION_BOOT_FPS", "60"))))
    except Exception:
        return 60


def main():
    use_alt = bool(os.environ.get("TMUX"))
    if use_alt:
        STDOUT.write(b"\033[?1049h")
    STDOUT.write(b"\033[?25l\033[2J\033[H")
    STDOUT.flush()
    time.sleep(0.15)

    os_name = get_os_info()
    cpu_name = get_cpu_info()
    ram_gb = get_mem_gb()
    kernel = platform.release().split("-")[0]
    disk_str = get_disk_info()
    shell_str = get_shell_stack()
    ip_addr = get_ip()
    dns_addr = get_dns()
    vpn_up, vpn_txt = get_vpn_status()
    oll_up, oll_txt = get_ollama_status()
    rt_txt = get_runtime_info()

    user = get_operator_name()
    host = get_host_name()
    device_name = get_device_name()

    custom_title = os.environ.get("HYPERION_TITLE", "").strip()
    title_txt = custom_title if custom_title else f"{device_name} · WORKSTATION"
    sub_raw = os.environ.get("HYPERION_SUBTITLE", "SOVEREIGN OFF-GRID MAINFRAME · K'ZE SECURITY LAB").strip()
    top_l = f"{WHT}{title_txt}{RST}"
    top_r = f"{DIM}{user}@{host} · {time.strftime('%Y-%m-%d %H:%M %Z')}{RST}  {GRN}●{RST}"
    bot_l = f"{DIM}K'ZE SECURITY LAB · {get_version_tag()}{RST}"
    bot_r = f"{DIM}[{SLV}Ctrl+C{DIM}] SKIP{RST}"

    left_checks = [
        fmt_check(True, "OS", f"{WHT}{os_name}{RST}"),
        fmt_check(True, "CPU", f"{SLV}{cpu_name}{RST}"),
        fmt_check(True, "KERNEL", f"{SLV}Linux {kernel} · {ram_gb}{RST}"),
        fmt_check(True, "STORAGE", f"{SLV}{disk_str}{RST}"),
        fmt_check(True, "SHELL", f"{SLV}{shell_str}{RST}"),
    ]
    right_checks = [
        fmt_check(ip_addr != "127.0.0.1", "IP", f"{BLU}{ip_addr}{RST}"),
        fmt_check(dns_addr != "None", "DNS", f"{SLV}{dns_addr}{RST}"),
        fmt_check(vpn_up, "VPN", f"{GRN}{vpn_txt}{RST}" if vpn_up else f"{DIM}{vpn_txt}{RST}"),
        fmt_check(oll_up, "AI CORE", f"{GRN}{oll_txt}{RST}" if oll_up else f"{DIM}{oll_txt}{RST}"),
        fmt_check(True, "RUNTIME", f"{SLV}{rt_txt}{RST}"),
    ]

    slogan_wide = " ".join(sub_raw)
    slogan_med = sub_raw

    clock = FrameClock(fps=parse_boot_fps())
    phase = 0.0

    try:
        # PHASE 1 (~0.67s @ 60fps): Horizon Beam + Eased Viewport Open
        for f in range(1, 21):
            cols, rows = shutil.get_terminal_size((150, 40))
            t = ease_out_cubic(f / 20.0)
            bw = max(4, int((cols - 4) * t))
            mid_y = rows // 2
            pad_x = max(0, (cols - bw) // 2)
            edge = bw // 5
            core = max(2, bw - edge * 2)
            beam = f"{' ' * pad_x}{BDR}{'─' * edge}{WHT}{'━' * core}{BDR}{'─' * edge}{RST}\033[K"
            lines = ["\033[2K"] * rows
            lines[mid_y] = beam
            write_frame("\n".join(lines))
            clock.tick()

        for f in range(1, 21):
            cols, rows = shutil.get_terminal_size((150, 40))
            max_h = max(16, rows - 1)
            t = ease_out_cubic(f / 20.0)
            cur_h = max(4, int(round(4 + (max_h - 4) * t)))
            render_viewport(
                [f"{DIM}INITIALIZING WORKSPACE...{RST}"],
                top_l, top_r, bot_l, bot_r, target_h=cur_h, align="center",
            )
            clock.tick()

        # PHASE 2 (~1.00s @ 60fps): Environment & Hardware Verification + Wave
        for f in range(60):
            cols, _ = shutil.get_terminal_size((150, 40))
            rev = min(10, (f // 6) + 1)
            panel_w = min(114, max(56, cols - 12))
            wave_w = min(92, max(24, panel_w - 8))
            dual = build_dual_col(left_checks, right_checks, rev, panel_w)
            wave = build_resonance_wave(wave_w, phase, energy=0.32 + (f / 60.0) * 0.63)
            render_viewport(
                [f"{DIM}ENVIRONMENT INITIALIZATION{RST}", "", *dual, "", *wave],
                top_l, top_r, bot_l, bot_r,
            )
            phase += 0.16
            clock.tick()

        # PHASE 3 (~1.23s @ 60fps): Optical Decode + Metallic Sheen Sweep
        for f in range(42):
            cols, _ = shutil.get_terminal_size((150, 40))
            panel_w = min(114, max(56, cols - 12))
            wave_w = min(92, max(24, panel_w - 8))
            prog = ease_in_out_cubic(f / 41.0)
            rng = random.Random(100 + (f // 2))
            logo_frame = []
            for r_idx, raw in enumerate(LOGO_LINES):
                cutoff = int((prog * 1.24 - r_idx * 0.04) * len(raw))
                chars = []
                for c_idx, ch in enumerate(raw):
                    if ch == " ":
                        chars.append(" ")
                    elif c_idx < cutoff:
                        chars.append(f"{GRAD[r_idx]}{ch}")
                    elif c_idx < cutoff + 3:
                        chars.append(f"{DIM}{rng.choice(SCRAMBLE)}")
                    else:
                        chars.append(" ")
                logo_frame.append("".join(chars) + RST)

            dual = build_dual_col(left_checks, right_checks, 10, panel_w)
            wave = build_resonance_wave(wave_w, phase, energy=0.85)
            render_viewport([*logo_frame, "", "", *dual, "", *wave], top_l, top_r, bot_l, bot_r)
            phase += 0.15
            clock.tick()

        for f in range(32):
            cols, _ = shutil.get_terminal_size((150, 40))
            panel_w = min(114, max(56, cols - 12))
            wave_w = min(92, max(24, panel_w - 8))
            g_pos = -10.0 + (f / 31.0) * 86.0
            glint_logo = []
            for r_idx, raw in enumerate(LOGO_LINES):
                chars = []
                for c_idx, ch in enumerate(raw):
                    if ch == " ":
                        chars.append(" ")
                    else:
                        dist = abs((c_idx - r_idx * 2.0) - g_pos)
                        if dist <= 1.8:
                            chars.append(f"{PURE}{ch}{RST}")
                        elif dist <= 4.5:
                            chars.append(f"{GLNT}{ch}")
                        else:
                            chars.append(f"{GRAD[r_idx]}{ch}")
                glint_logo.append("".join(chars) + RST)

            dual = build_dual_col(left_checks, right_checks, 10, panel_w)
            wave = build_resonance_wave(wave_w, phase, energy=0.95)
            render_viewport([*glint_logo, "", "", *dual, "", *wave], top_l, top_r, bot_l, bot_r)
            phase += 0.15
            clock.tick()

        # PHASE 4 (~1.07s @ 60fps): Slogan Reveal + Session Ready + Loading Bar
        solid_logo = [f"{GRAD[i]}{LOGO_LINES[i]}{RST}" for i in range(len(LOGO_LINES))]
        for f in range(64):
            cols, _ = shutil.get_terminal_size((150, 40))
            iw = max(44, cols - 4)
            panel_w = min(114, max(56, cols - 12))
            wave_w = min(92, max(24, panel_w - 8))
            raw_t = f / 63.0
            frac = ease_in_out_cubic(raw_t)
            pct = int(round(frac * 100))

            slogan_src = slogan_wide if len(slogan_wide) <= iw - 6 else slogan_med
            rev_s = int(round(min(1.0, ease_out_cubic(min(1.0, raw_t * 1.45))) * len(slogan_src)))
            slogan_line = f"{SLV}{slogan_src[:rev_s]}{RST}"

            arm_max = 16
            arm_fill = int(round(min(1.0, ease_out_cubic(min(1.0, raw_t * 1.4))) * arm_max))
            if raw_t < 0.72:
                l_arm = f"{WHT}{'━' * arm_fill}{DIM}{'─' * (arm_max - arm_fill)}{RST}"
                r_arm = f"{DIM}{'─' * (arm_max - arm_fill)}{BLU}{'━' * arm_fill}{RST}"
                center_node = f"{AMB}◇ LOADING SESSION ◇{RST}"
            else:
                l_arm = f"{WHT}{'━' * arm_max}{RST}"
                r_arm = f"{BLU}{'━' * arm_max}{RST}"
                center_node = f"{GRN}◆ WORKSPACE READY ◆{RST}"
            status_bar = f"{WHT}SHELL{RST} {l_arm}  {center_node}  {r_arm} {BLU}TELEMETRY{RST}"

            bar_w = min(84, max(32, panel_w - 20))
            filled = int(round(frac * bar_w))
            bar = f"{WHT}{'━' * filled}{TRK}{'─' * (bar_w - filled)}{RST}"
            st_tag = f"{GRN}READY{RST} " if pct == 100 else f"{SLV}{pct:3d}%  {RST}"
            prog_line = f"{DIM}LOADING{RST}  {BDR}[{RST}{bar}{BDR}]{RST}  {st_tag}"

            dual = build_dual_col(left_checks, right_checks, 10, panel_w)
            wave = build_resonance_wave(wave_w, phase, energy=max(0.35, 1.0 - max(0.0, raw_t - 0.75) * 2.2))

            render_viewport(
                [*solid_logo, "", slogan_line, "", status_bar, "", *dual, "", *wave, "", prog_line],
                top_l, top_r, bot_l, bot_r,
            )
            phase += 0.14
            clock.tick()

        # PHASE 5 (~0.63s @ 60fps): Crisp Hold + Seamless Morph to 15-Line HUD
        cols, rows = shutil.get_terminal_size((150, 40))
        iw = max(44, cols - 4)
        panel_w = min(114, max(56, cols - 12))
        wave_w = min(92, max(24, panel_w - 8))
        slogan_src = slogan_wide if len(slogan_wide) <= iw - 6 else slogan_med
        dual = build_dual_col(left_checks, right_checks, 10, panel_w)
        bar_w = min(84, max(32, panel_w - 20))
        final_prog = f"{DIM}LOADING{RST}  {BDR}[{RST}{WHT}{'━' * bar_w}{RST}{BDR}]{RST}  {GRN}READY{RST} "
        final_lock = f"{WHT}SHELL{RST} {WHT}{'━' * 16}{RST}  {GRN}◆ WORKSPACE READY ◆{RST}  {BLU}{'━' * 16}{RST} {BLU}TELEMETRY{RST}"

        for _ in range(18):
            wave = build_resonance_wave(wave_w, phase, energy=0.35)
            render_viewport(
                [*solid_logo, "", f"{SLV}{slogan_src}{RST}", "", final_lock, "", *dual, "", *wave, "", final_prog],
                top_l, top_r, bot_l, bot_r,
            )
            phase += 0.10
            clock.tick()

        collapse_content = ["", *solid_logo, "", f"{DIM}{slogan_src}{RST}", ""]
        start_h = max(16, rows - 1)
        for f in range(1, 21):
            t = ease_out_cubic(f / 20.0)
            cur_h = max(15, int(round(start_h - (start_h - 15) * t)))
            render_viewport(
                collapse_content, top_l, top_r, bot_l, f"{GRN}WORKSPACE READY{RST}",
                target_h=cur_h, align="top",
            )
            clock.tick()

    except KeyboardInterrupt:
        pass
    finally:
        tail = "\033[?1049l" if use_alt else ""
        STDOUT.write(f"{SYNC_END}\033[?25h{RST}{tail}".encode("utf-8"))
        STDOUT.flush()


if __name__ == "__main__":
    main()
