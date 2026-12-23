#!/usr/bin/env python3
import base64
import getpass
import json
import os
import platform
import re
import shutil
import signal
import socket
import struct
import subprocess
import sys
import threading
import time
import urllib.parse

ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")
BDR = "\033[38;2;48;54;61m"
DIM = "\033[38;2;110;118;129m"
SLV = "\033[38;2;177;186;196m"
WHT = "\033[38;2;240;246;252m"
BLU = "\033[38;2;108;182;255m"
CYN = "\033[38;2;57;197;207m"
GRN = "\033[38;2;86;211;100m"
AMB = "\033[38;2;227;179;65m"
RED = "\033[38;2;248;81;73m"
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

# Pure UDP DNS query for one.one.one.one (0 TCP TIME_WAIT footprint)
DNS_UDP_QUERY = (
    b"\x13\x37\x01\x00\x00\x01\x00\x00\x00\x00\x00\x00"
    b"\x03one\x03one\x03one\x03one\x00\x00\x01\x00\x01"
)

IS_WSL = (
    bool(os.environ.get("WSL_DISTRO_NAME") or os.environ.get("WSL_INTEROP"))
    or os.path.exists("/proc/sys/fs/binfmt_misc/WSLInterop")
    or "microsoft" in platform.release().lower()
)

PS_SCRIPT = r"""
$ProgressPreference = 'SilentlyContinue'
while ($true) {
  try {
    $cpuObj = Get-CimInstance Win32_PerfFormattedData_Counters_ProcessorInformation -Filter "Name='_Total'" -ErrorAction SilentlyContinue
    if ($cpuObj -and $null -ne $cpuObj.PercentProcessorUtility) {
      $cpu = [double]$cpuObj.PercentProcessorUtility
    } else {
      $cpuObj2 = Get-CimInstance Win32_PerfFormattedData_PerfOS_Processor -Filter "Name='_Total'" -ErrorAction SilentlyContinue
      $cpu = if ($cpuObj2) { [double]$cpuObj2.PercentProcessorTime } else { 0.0 }
    }
    if ($cpu -gt 100) { $cpu = 100.0 }
    if ($cpu -lt 0) { $cpu = 0.0 }

    $os = Get-CimInstance Win32_OperatingSystem
    $tot = [double]$os.TotalVisibleMemorySize
    $free = [double]$os.FreePhysicalMemory
    $used = [math]::Max(0.0, $tot - $free)

    $nics = Get-CimInstance Win32_PerfFormattedData_Tcpip_NetworkInterface | Where-Object {
      $_.Name -notmatch 'Loopback|vEthernet|isatap|Teredo|Virtual|Hyper-V|WSL'
    }
    $rx = 0.0; $tx = 0.0
    foreach ($n in $nics) {
      $rx += [double]$n.BytesReceivedPersec
      $tx += [double]$n.BytesSentPersec
    }

    $line = [string]::Format(
      [System.Globalization.CultureInfo]::InvariantCulture,
      "{0:F1}|{1:F0}|{2:F0}|{3:F0}|{4:F0}|{5}",
      $cpu, $used, $tot, $rx, $tx, $env:COMPUTERNAME
    )
    [Console]::WriteLine($line)
  } catch {}
  Start-Sleep -Seconds 2
}
"""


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


def vlen(s):
    return len(ANSI_RE.sub("", s))


def fit_cell(s, width):
    if width <= 0:
        return ""
    vl = vlen(s)
    if vl <= width:
        return s + (" " * (width - vl))
    plain = ANSI_RE.sub("", s)
    if width <= 1:
        return plain[:width]
    return f"{SLV}{plain[:width - 1]}…{RST}"


def div_seg(width, title):
    if width >= len(title) + 4:
        return f"{BDR}─ {SLV}{title}{BDR} {'─' * (width - len(title) - 3)}{RST}"
    return f"{BDR}{'─' * max(0, width)}{RST}"


def fmt_speed(bps):
    if bps >= 1048576:
        return f"{bps / 1048576:.1f} MB/s"
    return f"{bps / 1024:.1f} KB/s"


class WindowsHostMonitor:
    def __init__(self):
        self.lock = threading.Lock()
        self.stop_evt = threading.Event()
        self.ready = False
        self.data = {
            "cpu": 0.0,
            "mem_used_kb": 0.0,
            "mem_tot_kb": 1.0,
            "rx": 0.0,
            "tx": 0.0,
            "device": "",
        }
        self.proc = None

    def start(self):
        threading.Thread(target=self._supervise, daemon=True).start()

    def _supervise(self):
        ps_bin = (
            shutil.which("powershell.exe")
            or "/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe"
        )
        if not os.path.exists(ps_bin):
            return
        encoded = base64.b64encode(PS_SCRIPT.encode("utf-16le")).decode("ascii")
        restarts = 0
        while not self.stop_evt.is_set() and restarts < 6:
            try:
                self.proc = subprocess.Popen(
                    [ps_bin, "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.DEVNULL,
                    text=True,
                    bufsize=1,
                )
                if self.proc.stdout:
                    for raw in self.proc.stdout:
                        if self.stop_evt.is_set():
                            break
                        parts = raw.strip().split("|")
                        if len(parts) < 5:
                            continue
                        try:
                            vals = [float(p.replace(",", ".")) for p in parts[:5]]
                            dev_name = parts[5].strip().upper() if len(parts) >= 6 and parts[5].strip() else ""
                            with self.lock:
                                self.data["cpu"] = max(0.0, min(100.0, vals[0]))
                                self.data["mem_used_kb"] = vals[1]
                                self.data["mem_tot_kb"] = max(1.0, vals[2])
                                self.data["rx"] = max(0.0, vals[3])
                                self.data["tx"] = max(0.0, vals[4])
                                if dev_name:
                                    self.data["device"] = dev_name
                                self.ready = True
                            restarts = 0
                        except Exception:
                            continue
            except Exception:
                pass
            finally:
                with self.lock:
                    self.ready = False
                self._terminate_proc()
            restarts += 1
            self.stop_evt.wait(min(15.0, 2.0 * restarts))

    def _terminate_proc(self):
        proc = self.proc
        self.proc = None
        if proc:
            try:
                proc.terminate()
                proc.wait(timeout=1)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass

    def snapshot(self):
        with self.lock:
            return self.ready, dict(self.data)

    def stop(self):
        self.stop_evt.set()
        self._terminate_proc()


def read_active_ports():
    """Read listening TCP ports from /proc, ignoring internal stub port 53."""
    ports = set()
    for path in ("/proc/net/tcp", "/proc/net/tcp6"):
        if not os.path.exists(path):
            continue
        try:
            with open(path, encoding="utf-8", errors="ignore") as f:
                next(f, None)
                for line in f:
                    parts = line.split()
                    if len(parts) >= 4 and parts[3] == "0A":
                        p = int(parts[1].split(":")[1], 16)
                        if p != 53:
                            ports.add(p)
        except Exception:
            continue
    return sorted(ports)


def detect_lan_ip():
    # 1. Distro-agnostic global IPv4 address via iproute2 (works off-grid & on Arch/CachyOS/Alpine)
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
    # 2. Route-based source IP
    try:
        out = subprocess.check_output(
            ["ip", "-4", "route", "get", "1.1.1.1"], stderr=subprocess.DEVNULL, text=True
        )
        m = re.search(r"\bsrc\s+(\d+\.\d+\.\d+\.\d+)", out)
        if m:
            return m.group(1)
    except Exception:
        pass
    # 3. Zero-dependency Python UDP socket probe (no packets sent, works even without iproute2/hostname)
    for probe_ip in ("10.255.255.255", "1.1.1.1"):
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
                s.connect((probe_ip, 1))
                ip = s.getsockname()[0]
                if ip and not ip.startswith("127."):
                    return ip
        except Exception:
            pass
    # 4. Legacy GNU hostname -I fallback (Debian/Ubuntu)
    try:
        out = subprocess.check_output(
            ["hostname", "-I"], stderr=subprocess.DEVNULL, text=True
        ).strip()
        if out:
            return out.split()[0]
    except Exception:
        pass
    return "127.0.0.1"


class NetHealthMonitor:
    """Zero-TIME_WAIT background monitor for IP/VPN, WAN/DNS, and Ollama."""

    def __init__(self):
        self.lock = threading.Lock()
        self.stop_evt = threading.Event()
        self.net_probe = os.environ.get("HYPERION_NET_PROBE", "1") != "0"
        self.ollama_host, self.ollama_port = parse_ollama_endpoint()
        self.state = {
            "lan_ip": "127.0.0.1",
            "vpn_iface": "",
            "vpn_ip": "",
            "wan_ok": True,
            "dns_ok": True,
            "rtt_ms": 0,
            "offgrid": not self.net_probe,
            "ollama_up": False,
            "ollama_port": self.ollama_port,
        }

    def start(self):
        threading.Thread(target=self._loop, daemon=True).start()

    def stop(self):
        self.stop_evt.set()

    def _check_once(self):
        lan_ip = detect_lan_ip()

        vpn_iface, vpn_ip = "", ""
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
                        vpn_iface, vpn_ip = iface, m.group(1)
                        break
        except Exception:
            pass

        wan_ok, dns_ok, rtt_ms = True, True, 0
        if self.net_probe:
            wan_ok, rtt_ms = False, 0
            try:
                with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as u:
                    u.settimeout(1.2)
                    t0 = time.monotonic()
                    u.sendto(DNS_UDP_QUERY, ("1.1.1.1", 53))
                    u.recvfrom(512)
                    rtt_ms = max(1, int((time.monotonic() - t0) * 1000))
                    wan_ok = True
            except Exception:
                wan_ok = False

            dns_ok, dns_ms = False, 0
            try:
                t1 = time.monotonic()
                socket.getaddrinfo("cloudflare.com", 443, socket.AF_INET)
                dns_ms = max(1, int((time.monotonic() - t1) * 1000))
                dns_ok = True
            except Exception:
                dns_ok = False

            if not wan_ok and dns_ok:
                wan_ok = True
                rtt_ms = dns_ms

        o_host, o_port = self.ollama_host, self.ollama_port
        is_local = o_host in ("127.0.0.1", "localhost", "::1")
        ollama_up = is_local and (o_port in read_active_ports())
        if not ollama_up and (IS_WSL or not is_local):
            try:
                with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                    s.settimeout(0.15)
                    s.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii", 1, 0))
                    s.connect((o_host, o_port))
                    ollama_up = True
            except Exception:
                ollama_up = False

        with self.lock:
            self.state.update({
                "lan_ip": lan_ip,
                "vpn_iface": vpn_iface,
                "vpn_ip": vpn_ip,
                "wan_ok": wan_ok,
                "dns_ok": dns_ok,
                "rtt_ms": rtt_ms,
                "offgrid": not self.net_probe,
                "ollama_up": ollama_up,
                "ollama_port": o_port,
            })

    def _loop(self):
        while not self.stop_evt.is_set():
            self._check_once()
            self.stop_evt.wait(6.0)

    def snapshot(self):
        with self.lock:
            return dict(self.state)


def read_linux_cpu():
    try:
        with open("/proc/stat", encoding="utf-8") as f:
            p = list(map(int, f.readline().split()[1:]))
        return sum(p), p[3] + (p[4] if len(p) > 4 else 0)
    except Exception:
        return 1, 1


def read_linux_mem():
    try:
        info = {}
        with open("/proc/meminfo", encoding="utf-8") as f:
            for line in f:
                k, v = line.split(":", 1)
                info[k] = int(v.strip().split()[0])
        tot = max(1, info.get("MemTotal", 1))
        avail = info.get("MemAvailable", info.get("MemFree", 0))
        return max(0, tot - avail), tot
    except Exception:
        return 0, 1


def read_linux_net():
    rx = tx = 0
    try:
        with open("/proc/net/dev", encoding="utf-8") as f:
            for line in f.readlines()[2:]:
                if ":" not in line:
                    continue
                iface, data = line.split(":", 1)
                if iface.strip() == "lo":
                    continue
                cols = data.split()
                rx += int(cols[0])
                tx += int(cols[8])
    except Exception:
        pass
    return rx, tx


def read_primary_disk():
    target = "/mnt/c" if (IS_WSL and os.path.exists("/mnt/c")) else "/"
    label = "C:" if target == "/mnt/c" else "/"
    try:
        st = os.statvfs(target)
        tot = (st.f_blocks * st.f_frsize) / (1024**3)
        used = max(0, (st.f_blocks - st.f_bfree) * st.f_frsize) / (1024**3)
        pct = (used * 100.0 / tot) if tot else 0.0
        return label, used, tot, pct
    except Exception:
        return label, 0.0, 0.0, 0.0


def main():
    signal.signal(signal.SIGINT, signal.SIG_IGN)
    wakeup = threading.Event()
    if hasattr(signal, "SIGWINCH"):
        signal.signal(signal.SIGWINCH, lambda *_: wakeup.set())

    def handle_exit(*_):
        sys.exit(0)

    signal.signal(signal.SIGTERM, handle_exit)
    if hasattr(signal, "SIGHUP"):
        signal.signal(signal.SIGHUP, handle_exit)

    host_mon = WindowsHostMonitor() if IS_WSL else None
    if host_mon:
        host_mon.start()
    net_mon = NetHealthMonitor()
    net_mon.start()

    sys.stdout.write("\033[?25l\033[2J")
    sys.stdout.flush()

    user = get_operator_name()
    host = get_host_name()
    base_device = get_device_name()
    prev_tot, prev_idl = read_linux_cpu()
    prev_rx, prev_tx = read_linux_net()
    prev_t = time.time()

    try:
        while True:
            cols, term_rows = shutil.get_terminal_size((150, 15))
            now = time.time()
            dt = max(0.1, now - prev_t)

            tot, idl = read_linux_cpu()
            d_tot, d_idl = tot - prev_tot, idl - prev_idl
            lin_cpu = max(0.0, min(100.0, 100.0 * (d_tot - d_idl) / d_tot)) if d_tot > 0 else 0.0
            prev_tot, prev_idl = tot, idl

            rx_b, tx_b = read_linux_net()
            lin_rx = max(0.0, (rx_b - prev_rx) / dt)
            lin_tx = max(0.0, (tx_b - prev_tx) / dt)
            prev_rx, prev_tx, prev_t = rx_b, tx_b, now

            if host_mon:
                ready, hdata = host_mon.snapshot()
            else:
                ready, hdata = False, {}

            if ready:
                cpu_pct = hdata["cpu"]
                mem_u_g = hdata["mem_used_kb"] / 1048576.0
                mem_t_g = hdata["mem_tot_kb"] / 1048576.0
                mem_pct = (hdata["mem_used_kb"] * 100.0) / hdata["mem_tot_kb"]
                rx_rate, tx_rate = hdata["rx"], hdata["tx"]
                sync_dot = f"{GRN}●{RST}"
            else:
                wsl_u, wsl_t = read_linux_mem()
                cpu_pct = lin_cpu
                mem_u_g = wsl_u / 1048576.0
                mem_t_g = wsl_t / 1048576.0
                mem_pct = (wsl_u * 100.0) / wsl_t
                rx_rate, tx_rate = lin_rx, lin_tx
                sync_dot = f"{AMB}○{RST}" if IS_WSL else f"{GRN}●{RST}"

            nstate = net_mon.snapshot()
            dsk_lbl, dsk_u, dsk_t, dsk_pct = read_primary_disk()
            user_ports = [p for p in read_active_ports() if p != nstate["ollama_port"]]

            iw = max(24, cols - 2)

            cpu_c = RED if cpu_pct >= 80 else (AMB if cpu_pct >= 50 else WHT)
            mem_c = RED if mem_pct >= 85 else (AMB if mem_pct >= 65 else WHT)
            dsk_c = RED if dsk_pct >= 90 else (AMB if dsk_pct >= 80 else SLV)
            rx_c = GRN if rx_rate >= 1024 else SLV
            tx_c = AMB if tx_rate >= 1024 else SLV

            # Column 1: NETWORK
            if nstate["vpn_ip"]:
                col1_r1 = f"  {DIM}VPN {RST} {GRN}● {nstate['vpn_ip']} ({nstate['vpn_iface']}){RST}"
            else:
                col1_r1 = f"  {DIM}NET {RST} {BLU}{nstate['lan_ip']}{RST}"

            if nstate["offgrid"]:
                col1_r2 = f"  {DIM}LINK{RST} {CYN}OFF-GRID{RST}"
            elif not nstate["wan_ok"]:
                col1_r2 = f"  {DIM}LINK{RST} {RED}OFFLINE{RST}"
            elif not nstate["dns_ok"]:
                col1_r2 = f"  {DIM}LINK{RST} {RED}DNS FAIL{RST}"
            else:
                col1_r2 = f"  {DIM}LINK{RST} {GRN}ONLINE{RST} {DIM}· {nstate['rtt_ms']}ms{RST}"

            # Column 2: TRAFFIC
            col2_r1 = f"  {DIM}DOWN{RST} {BLU}↓{RST} {rx_c}{fmt_speed(rx_rate)}{RST}"
            col2_r2 = f"  {DIM}UP  {RST} {DIM}↑{RST} {tx_c}{fmt_speed(tx_rate)}{RST}"

            # Column 3: COMPUTE
            col3_r1 = f"  {DIM}CPU {RST} {cpu_c}{cpu_pct:.1f}%{RST}"
            col3_r2 = f"  {DIM}MEM {RST} {mem_c}{mem_u_g:.1f} / {mem_t_g:.1f}G{RST} {DIM}({mem_pct:.0f}%){RST}"

            # Column 4: STORAGE & AI
            if dsk_t > 0:
                col4_r1 = f"  {DIM}DISK{RST} {dsk_c}{dsk_lbl} {dsk_u:.0f} / {dsk_t:.0f}G{RST} {DIM}({dsk_pct:.0f}%){RST}"
            else:
                col4_r1 = f"  {DIM}DISK{RST} {DIM}{dsk_lbl} N/A{RST}"
            oll_str = f"{GRN}OLLAMA:READY{RST}" if nstate["ollama_up"] else f"{DIM}OLLAMA:OFF{RST}"
            if user_ports:
                p_str = " ".join(f":{p}" for p in user_ports[:2])
                col4_r2 = f"  {DIM}AI  {RST} {oll_str} {DIM}·{RST} {GRN}{p_str}{RST}"
            else:
                col4_r2 = f"  {DIM}AI  {RST} {oll_str}"

            # Slogan centered under HYPERION & dynamic device workstation header
            active_device = (
                os.environ.get("HYPERION_DEVICE", "").strip().upper()
                or hdata.get("device")
                or base_device
            )
            custom_title = os.environ.get("HYPERION_TITLE", "").strip()
            title_txt = custom_title if custom_title else f"{active_device} · WORKSTATION"
            sub_raw = os.environ.get("HYPERION_SUBTITLE", "SOVEREIGN OFF-GRID MAINFRAME · K'ZE SECURITY LAB").strip()
            slogan_wide = " ".join(sub_raw)
            slogan_med = sub_raw
            slogan_short = "K'ZE SECURITY LAB"

            if len(slogan_wide) <= iw - 4:
                slogan = slogan_wide
            elif len(slogan_med) <= iw - 4:
                slogan = slogan_med
            else:
                slogan = slogan_short[: max(0, iw - 2)]

            out_rows = []

            # Row 1: Top Border
            l_hdr = f" {WHT}{title_txt}{RST} "
            r_hdr = f" {DIM}{user}@{host} · {time.strftime('%Y-%m-%d %H:%M:%S %Z')}{RST}  {sync_dot} "
            mid1 = iw - vlen(l_hdr) - vlen(r_hdr) - 2
            if mid1 < 0:
                r_hdr = f" {WHT}{time.strftime('%H:%M:%S')}{RST} {sync_dot} "
                mid1 = iw - vlen(l_hdr) - vlen(r_hdr) - 2
            if mid1 >= 0:
                out_rows.append(f"{BDR}┌─{RST}{l_hdr}{BDR}{'─' * mid1}{RST}{r_hdr}{BDR}─┐{RST}")
            else:
                out_rows.append(f"{BDR}┌{'─' * iw}┐{RST}")

            # Row 2: Blank line above wordmark
            out_rows.append(f"{BDR}│{RST}{' ' * iw}{BDR}│{RST}")

            # Rows 3-8: Centered 6-line Metallic Wordmark HYPERION
            for idx, line in enumerate(LOGO_LINES):
                if len(line) > iw:
                    shown = line[:iw]
                    pl = pr = 0
                else:
                    shown = line
                    pl = (iw - len(shown)) // 2
                    pr = iw - len(shown) - pl
                out_rows.append(f"{BDR}│{RST}{' ' * pl}{GRAD[idx]}{shown}{RST}{' ' * pr}{BDR}│{RST}")

            # Row 9: Blank line above slogan
            out_rows.append(f"{BDR}│{RST}{' ' * iw}{BDR}│{RST}")

            # Row 10: Centered Slogan
            pl = max(0, (iw - len(slogan)) // 2)
            pr = max(0, iw - len(slogan) - pl)
            out_rows.append(f"{BDR}│{RST}{' ' * pl}{DIM}{slogan}{RST}{' ' * pr}{BDR}│{RST}")

            # Row 11: Blank line below slogan
            out_rows.append(f"{BDR}│{RST}{' ' * iw}{BDR}│{RST}")

            # Rows 12-15: Responsive Telemetry Grid
            if iw >= 72:
                cw = iw - 3
                c1 = cw // 4
                c2 = cw // 4
                c3 = cw // 4
                c4 = cw - c1 - c2 - c3
                out_rows.append(
                    f"{BDR}├{RST}{div_seg(c1, 'NETWORK')}"
                    f"{BDR}┬{RST}{div_seg(c2, 'TRAFFIC')}"
                    f"{BDR}┬{RST}{div_seg(c3, 'COMPUTE')}"
                    f"{BDR}┬{RST}{div_seg(c4, 'STORAGE & AI')}{BDR}┤{RST}"
                )
                out_rows.append(
                    f"{BDR}│{RST}{fit_cell(col1_r1, c1)}"
                    f"{BDR}│{RST}{fit_cell(col2_r1, c2)}"
                    f"{BDR}│{RST}{fit_cell(col3_r1, c3)}"
                    f"{BDR}│{RST}{fit_cell(col4_r1, c4)}{BDR}│{RST}"
                )
                out_rows.append(
                    f"{BDR}│{RST}{fit_cell(col1_r2, c1)}"
                    f"{BDR}│{RST}{fit_cell(col2_r2, c2)}"
                    f"{BDR}│{RST}{fit_cell(col3_r2, c3)}"
                    f"{BDR}│{RST}{fit_cell(col4_r2, c4)}{BDR}│{RST}"
                )
                out_rows.append(f"{BDR}└{'─' * c1}┴{'─' * c2}┴{'─' * c3}┴{'─' * c4}┘{RST}")
            elif iw >= 44:
                cw = iw - 1
                c1 = cw // 2
                c2 = cw - c1
                out_rows.append(
                    f"{BDR}├{RST}{div_seg(c1, 'NETWORK')}"
                    f"{BDR}┬{RST}{div_seg(c2, 'COMPUTE & AI')}{BDR}┤{RST}"
                )
                out_rows.append(
                    f"{BDR}│{RST}{fit_cell(col1_r1, c1)}"
                    f"{BDR}│{RST}{fit_cell(col3_r1, c2)}{BDR}│{RST}"
                )
                out_rows.append(
                    f"{BDR}│{RST}{fit_cell(col1_r2, c1)}"
                    f"{BDR}│{RST}{fit_cell(col4_r2, c2)}{BDR}│{RST}"
                )
                out_rows.append(f"{BDR}└{'─' * c1}┴{'─' * c2}┘{RST}")
            else:
                out_rows.append(f"{BDR}├{RST}{div_seg(iw, 'TELEMETRY')}{BDR}┤{RST}")
                out_rows.append(f"{BDR}│{RST}{fit_cell(col3_r1, iw)}{BDR}│{RST}")
                out_rows.append(f"{BDR}│{RST}{fit_cell(col4_r2, iw)}{BDR}│{RST}")
                out_rows.append(f"{BDR}└{'─' * iw}┘{RST}")

            sys.stdout.write("\033[H" + "\n".join(out_rows[:term_rows]))
            sys.stdout.flush()

            wakeup.wait(1.0)
            wakeup.clear()
    finally:
        net_mon.stop()
        if host_mon:
            host_mon.stop()
        sys.stdout.write("\033[?25h" + RST)
        sys.stdout.flush()


if __name__ == "__main__":
    main()
