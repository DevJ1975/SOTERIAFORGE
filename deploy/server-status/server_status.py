#!/usr/bin/env python3
"""Forge Server Status: a tiny, read-only MCP server for the VPS dashboard.

It exposes ONE tool, ``get_server_status``, over MCP Streamable HTTP
(stateless JSON responses). Claude.ai connects to it as a custom connector,
and the "Forge server status" artifact calls that tool to draw live numbers.

Standard library only, so the image is small and has nothing to patch but
Python itself. It reads:

* the host's /proc (mounted read-only at HOST_PROC) for CPU, load, memory,
  swap, network, disk I/O and uptime;
* the host's root filesystem (mounted read-only at HOST_ROOT) for disk space
  and the OS name;
* the Docker API through a socket proxy that only allows GET on containers,
  for per-container state, health, CPU and memory;
* a few HTTPS health URLs (STATUS_CHECKS) for "is the site up".

What it never returns: environment variables, commands, mounts, labels other
than the compose project/service names, IPs, ports or any secret.

Security model: the MCP endpoint lives at /mcp/<STATUS_TOKEN>, where the
token is a long random string, so the URL itself is the credential (the way
claude.ai's authless custom connectors work). Optional ALLOW_CIDRS limits
callers to Anthropic's published egress ranges. Every request is rate
limited. The tool is annotated read-only and takes no arguments.
"""

from __future__ import annotations

import collections
import hmac
import http.client
import ipaddress
import json
import os
import socket
import ssl
import sys
import threading
import time
import urllib.parse
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

VERSION = "1.0.0"
SUPPORTED_PROTOCOLS = ("2025-06-18", "2025-03-26", "2024-11-05")

HOST_PROC = os.environ.get("HOST_PROC", "/host/proc")
HOST_ROOT = os.environ.get("HOST_ROOT", "/hostfs")
# statvfs on any bind-mounted file reports the filesystem it lives on, so the
# compose file mounts only /etc/os-release instead of the whole host root.
DISK_PATH = os.environ.get("DISK_PATH", HOST_ROOT)
DOCKER_URL = os.environ.get("DOCKER_URL", "http://socket-proxy:2375")
SAMPLE_SECONDS = max(2, int(os.environ.get("SAMPLE_SECONDS", "10")))
SLOW_SECONDS = max(SAMPLE_SECONDS, int(os.environ.get("SLOW_SECONDS", "30")))
HISTORY_POINTS = int(os.environ.get("HISTORY_POINTS", "360"))  # 1 h at 10 s
SERVER_LABEL = os.environ.get("SERVER_LABEL", "Forge VPS")
SERVER_PLAN = os.environ.get("SERVER_PLAN", "")
RATE_PER_MIN = int(os.environ.get("RATE_PER_MIN", "60"))

IGNORED_IFACE_PREFIXES = ("lo", "docker", "br-", "veth", "virbr", "cni", "flannel", "tailscale", "wg", "tun", "tap", "ifb")
DISK_PREFIXES = ("nvme", "vd", "sd", "xvd")


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def read(path: str) -> str:
    with open(path, encoding="utf-8", errors="replace") as fh:
        return fh.read()


def proc(*parts: str) -> str:
    return os.path.join(HOST_PROC, *parts)


# ---------------------------------------------------------------- host metrics

def cpu_times() -> dict[str, list[int]]:
    out = {}
    for line in read(proc("stat")).splitlines():
        if line.startswith("cpu"):
            name, *vals = line.split()
            out[name] = [int(v) for v in vals[:8]] + [0] * max(0, 8 - len(vals))
    return out


def cpu_delta(a: list[int], b: list[int]) -> dict[str, float]:
    # user nice system idle iowait irq softirq steal
    d = [max(0, y - x) for x, y in zip(a, b)]
    total = sum(d) or 1
    idle = d[3] + d[4]
    return {
        "percent": round(100 * (total - idle) / total, 1),
        "iowait": round(100 * d[4] / total, 1),
        "steal": round(100 * d[7] / total, 1),
        "system": round(100 * (d[2] + d[5] + d[6]) / total, 1),
        "user": round(100 * (d[0] + d[1]) / total, 1),
    }


def meminfo() -> dict[str, int]:
    out = {}
    for line in read(proc("meminfo")).splitlines():
        key, _, rest = line.partition(":")
        parts = rest.split()
        if parts:
            out[key] = int(parts[0]) * 1024
    return out


def net_totals() -> tuple[int, int, list[str]]:
    # /proc/net follows the reader's namespace; PID 1 is the host's.
    path = proc("1", "net", "dev")
    if not os.path.exists(path):
        path = proc("net", "dev")
    rx = tx = 0
    names = []
    for line in read(path).splitlines()[2:]:
        name, _, rest = line.partition(":")
        name = name.strip()
        if not name or name.startswith(IGNORED_IFACE_PREFIXES):
            continue
        f = rest.split()
        rx += int(f[0])
        tx += int(f[8])
        names.append(name)
    return rx, tx, names


def disk_io_totals() -> tuple[int, int]:
    rd = wr = 0
    try:
        for line in read(proc("diskstats")).splitlines():
            f = line.split()
            name = f[2]
            if not name.startswith(DISK_PREFIXES):
                continue
            # whole disks only: nvme0n1 (not nvme0n1p1), vda (not vda1)
            if name.startswith("nvme"):
                if "p" in name.split("n", 2)[-1]:
                    continue
            elif name[-1].isdigit():
                continue
            rd += int(f[5]) * 512
            wr += int(f[9]) * 512
    except OSError:
        pass
    return rd, wr


def disk_space() -> list[dict]:
    out = []
    for label, path in (("/", DISK_PATH),):
        try:
            st = os.statvfs(path)
        except OSError:
            continue
        total = st.f_blocks * st.f_frsize
        free = st.f_bavail * st.f_frsize
        used = total - st.f_bfree * st.f_frsize
        out.append({"mount": label, "total": total, "used": used, "free": free,
                    "percent": round(100 * used / (used + free), 1) if used + free else 0})
    return out


def host_info() -> dict:
    info = {"label": SERVER_LABEL, "plan": SERVER_PLAN}
    try:
        info["hostname"] = read(proc("sys", "kernel", "hostname")).strip()
    except OSError:
        info["hostname"] = socket.gethostname()
    try:
        info["kernel"] = read(proc("sys", "kernel", "osrelease")).strip()
    except OSError:
        pass
    try:
        for line in read(os.path.join(HOST_ROOT, "etc", "os-release")).splitlines():
            if line.startswith("PRETTY_NAME="):
                info["os"] = line.split("=", 1)[1].strip().strip('"')
    except OSError:
        pass
    try:
        models = [l.split(":", 1)[1].strip() for l in read(proc("cpuinfo")).splitlines()
                  if l.startswith("model name")]
        info["cpu_model"] = models[0] if models else ""
    except OSError:
        pass
    return info


# ---------------------------------------------------------------- docker

class Docker:
    def __init__(self, url: str):
        u = urllib.parse.urlparse(url)
        self.host, self.port = u.hostname or "localhost", u.port or 2375

    def get(self, path: str, timeout: float = 5):
        conn = http.client.HTTPConnection(self.host, self.port, timeout=timeout)
        try:
            conn.request("GET", path)
            resp = conn.getresponse()
            body = resp.read()
            if resp.status != 200:
                raise RuntimeError(f"docker {path} -> {resp.status}")
            return json.loads(body)
        finally:
            conn.close()


def container_row(c: dict) -> dict:
    labels = c.get("Labels") or {}
    status = c.get("Status") or ""
    health = None
    for word in ("healthy", "unhealthy", "starting"):
        if f"({word}" in status or f"(health: {word}" in status:
            health = word
            break
    name = (c.get("Names") or ["?"])[0].lstrip("/")
    return {
        "id": c.get("Id", "")[:12],
        "name": name,
        "service": labels.get("com.docker.compose.service") or labels.get("coolify.name") or name,
        "project": labels.get("com.docker.compose.project") or labels.get("coolify.projectName") or "",
        "image": (c.get("Image") or "").split("@")[0],
        "state": c.get("State") or "unknown",
        "status": status,
        "health": health,
        "created": c.get("Created"),
    }


# ---------------------------------------------------------------- checks

def parse_checks(raw: str) -> list[tuple[str, str]]:
    out = []
    for part in raw.replace("\n", ";").split(";"):
        name, sep, url = part.strip().partition("=")
        if sep and url.strip().startswith(("https://", "http://")):
            out.append((name.strip(), url.strip()))
    return out


def run_check(name: str, url: str) -> dict:
    u = urllib.parse.urlparse(url)
    started = time.monotonic()
    result = {"name": name, "url": url, "ok": False, "status": None, "ms": None, "error": None}
    try:
        cls = http.client.HTTPSConnection if u.scheme == "https" else http.client.HTTPConnection
        kwargs = {"timeout": 8}
        if u.scheme == "https":
            kwargs["context"] = ssl.create_default_context()
        conn = cls(u.hostname, u.port, **kwargs)
        conn.request("GET", (u.path or "/") + (f"?{u.query}" if u.query else ""),
                     headers={"User-Agent": "forge-server-status/" + VERSION})
        resp = conn.getresponse()
        resp.read(4096)
        conn.close()
        result["status"] = resp.status
        result["ok"] = 200 <= resp.status < 400
    except Exception as exc:  # noqa: BLE001 - report any failure as "down"
        result["error"] = type(exc).__name__
    result["ms"] = round((time.monotonic() - started) * 1000)
    return result


# ---------------------------------------------------------------- collector

class Collector:
    def __init__(self):
        self.lock = threading.Lock()
        self.started = now_iso()
        self.history = collections.deque(maxlen=HISTORY_POINTS)
        self.snapshot: dict = {}
        self.containers: list[dict] = []
        self.container_note = None
        self.checks: list[dict] = []
        self.check_targets = parse_checks(os.environ.get("STATUS_CHECKS", ""))
        self.docker = Docker(DOCKER_URL) if DOCKER_URL else None
        self._cstats_prev: dict[str, tuple[int, int]] = {}
        self._info = host_info()

    # fast loop: host numbers every SAMPLE_SECONDS
    def fast_loop(self):
        prev_cpu = cpu_times()
        prev_net = net_totals()
        prev_io = disk_io_totals()
        prev_t = time.monotonic()
        while True:
            time.sleep(SAMPLE_SECONDS)
            try:
                cpu = cpu_times()
                net = net_totals()
                io = disk_io_totals()
                t = time.monotonic()
                dt = max(0.001, t - prev_t)
                total = cpu_delta(prev_cpu["cpu"], cpu["cpu"])
                cores = [cpu_delta(prev_cpu[k], cpu[k])["percent"]
                         for k in sorted(cpu, key=lambda k: int(k[3:]) if k[3:] else -1) if k != "cpu" and k in prev_cpu]
                mem = meminfo()
                load = [float(x) for x in read(proc("loadavg")).split()[:3]]
                uptime = float(read(proc("uptime")).split()[0])
                rx_bps = max(0, net[0] - prev_net[0]) / dt
                tx_bps = max(0, net[1] - prev_net[1]) / dt
                rd_bps = max(0, io[0] - prev_io[0]) / dt
                wr_bps = max(0, io[1] - prev_io[1]) / dt
                mem_total = mem.get("MemTotal", 0)
                mem_avail = mem.get("MemAvailable", 0)
                mem_used = mem_total - mem_avail
                swap_total = mem.get("SwapTotal", 0)
                swap_used = swap_total - mem.get("SwapFree", 0)
                snap = {
                    "cpu": {**total, "cores": cores, "count": len(cores)},
                    "load": {"m1": load[0], "m5": load[1], "m15": load[2]},
                    "memory": {
                        "total": mem_total, "used": mem_used, "available": mem_avail,
                        "cached": mem.get("Cached", 0) + mem.get("Buffers", 0),
                        "percent": round(100 * mem_used / mem_total, 1) if mem_total else 0,
                        "swap_total": swap_total, "swap_used": swap_used,
                    },
                    "network": {"rx_bps": round(rx_bps), "tx_bps": round(tx_bps),
                                "rx_total": net[0], "tx_total": net[1], "interfaces": net[2]},
                    "disk_io": {"read_bps": round(rd_bps), "write_bps": round(wr_bps)},
                    "disks": disk_space(),
                    "uptime_seconds": round(uptime),
                    "sampled_at": now_iso(),
                }
                point = {"t": snap["sampled_at"], "cpu": total["percent"], "steal": total["steal"],
                         "mem": snap["memory"]["percent"], "rx": round(rx_bps), "tx": round(tx_bps),
                         "load": load[0]}
                with self.lock:
                    self.snapshot = snap
                    self.history.append(point)
                prev_cpu, prev_net, prev_io, prev_t = cpu, net, io, t
            except Exception as exc:  # noqa: BLE001 - keep sampling
                print(f"sample failed: {exc!r}", file=sys.stderr, flush=True)

    # slow loop: containers + health checks every SLOW_SECONDS
    def slow_loop(self):
        while True:
            self.refresh_containers()
            self.refresh_checks()
            time.sleep(SLOW_SECONDS)

    def refresh_containers(self):
        if not self.docker:
            return
        try:
            rows = [container_row(c) for c in self.docker.get("/containers/json?all=1")]
            for row in rows:
                if row["state"] != "running":
                    continue
                try:
                    st = self.docker.get(f"/containers/{row['id']}/stats?stream=false&one-shot=true")
                except Exception:  # noqa: BLE001
                    continue
                cs = st.get("cpu_stats") or {}
                usage = (cs.get("cpu_usage") or {}).get("total_usage", 0)
                system = cs.get("system_cpu_usage", 0)
                online = cs.get("online_cpus") or len((cs.get("cpu_usage") or {}).get("percpu_usage") or []) or 1
                prev = self._cstats_prev.get(row["id"])
                if prev and system > prev[1]:
                    row["cpu_percent"] = round(100 * online * (usage - prev[0]) / (system - prev[1]), 1)
                self._cstats_prev[row["id"]] = (usage, system)
                ms = st.get("memory_stats") or {}
                stats = ms.get("stats") or {}
                mem = ms.get("usage", 0) - stats.get("inactive_file", stats.get("total_inactive_file", 0))
                row["mem_used"] = max(0, mem)
                row["mem_limit"] = ms.get("limit")
            rows.sort(key=lambda r: (r["state"] != "running", r["project"], r["service"]))
            with self.lock:
                self.containers = rows
                self.container_note = None
        except Exception as exc:  # noqa: BLE001
            with self.lock:
                self.container_note = f"Docker not reachable ({type(exc).__name__})"

    def refresh_checks(self):
        results = [run_check(n, u) for n, u in self.check_targets]
        with self.lock:
            self.checks = results

    def status(self) -> dict:
        with self.lock:
            snap = dict(self.snapshot)
            return {
                "server": self._info,
                "generated_at": now_iso(),
                "collector_started_at": self.started,
                "sample_seconds": SAMPLE_SECONDS,
                **snap,
                "containers": list(self.containers),
                "containers_note": self.container_note,
                "checks": list(self.checks),
                "history": list(self.history),
            }


# ---------------------------------------------------------------- MCP over HTTP

TOOL = {
    "name": "get_server_status",
    "title": "Get server status",
    "description": (
        "Live status of the Soteria Forge VPS: CPU (with steal and iowait), load, memory, swap, "
        "disk space and I/O, network throughput, uptime, every Docker container's state, health, "
        "CPU and memory, HTTPS health checks for the Forge sites, and the last hour of history. "
        "Read-only; takes no arguments."
    ),
    "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    "annotations": {"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False},
}


def rpc_result(msg_id, result):
    return {"jsonrpc": "2.0", "id": msg_id, "result": result}


def rpc_error(msg_id, code, message):
    return {"jsonrpc": "2.0", "id": msg_id, "error": {"code": code, "message": message}}


def handle_rpc(msg: dict, collector: Collector):
    if not isinstance(msg, dict) or msg.get("jsonrpc") != "2.0" or "method" not in msg:
        return rpc_error(msg.get("id") if isinstance(msg, dict) else None, -32600, "Invalid Request")
    method, msg_id = msg["method"], msg.get("id")
    if msg_id is None:  # notification
        return None
    if method == "initialize":
        asked = (msg.get("params") or {}).get("protocolVersion")
        version = asked if asked in SUPPORTED_PROTOCOLS else SUPPORTED_PROTOCOLS[0]
        return rpc_result(msg_id, {
            "protocolVersion": version,
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": {"name": "forge-server-status", "title": "Forge Server Status", "version": VERSION},
            "instructions": "Call get_server_status for live VPS metrics. It is read-only.",
        })
    if method == "ping":
        return rpc_result(msg_id, {})
    if method == "tools/list":
        return rpc_result(msg_id, {"tools": [TOOL]})
    if method == "tools/call":
        name = (msg.get("params") or {}).get("name")
        if name != TOOL["name"]:
            return rpc_error(msg_id, -32602, f"Unknown tool: {name}")
        data = collector.status()
        return rpc_result(msg_id, {
            "content": [{"type": "text", "text": json.dumps(data, separators=(",", ":"))}],
            "structuredContent": data,
            "isError": False,
        })
    if method in ("resources/list", "prompts/list", "resources/templates/list"):
        key = method.split("/")[0] if "templates" not in method else "resourceTemplates"
        return rpc_result(msg_id, {key: []})
    return rpc_error(msg_id, -32601, f"Method not found: {method}")


class RateLimiter:
    def __init__(self, per_min: int):
        self.per_min = per_min
        self.hits: dict[str, collections.deque] = {}
        self.lock = threading.Lock()

    def allow(self, key: str) -> bool:
        now = time.monotonic()
        with self.lock:
            q = self.hits.setdefault(key, collections.deque())
            while q and now - q[0] > 60:
                q.popleft()
            if len(q) >= self.per_min:
                return False
            q.append(now)
            if len(self.hits) > 5000:
                self.hits = {k: v for k, v in self.hits.items() if v}
            return True


def parse_cidrs(raw: str):
    nets = []
    for part in raw.replace(",", " ").split():
        nets.append(ipaddress.ip_network(part, strict=False))
    return nets


def make_handler(collector: Collector, token: str, allow: list, limiter: RateLimiter):
    mcp_path = f"/mcp/{token}"

    class Handler(BaseHTTPRequestHandler):
        server_version = "forge-server-status"
        sys_version = ""

        def log_message(self, fmt, *args):  # never log the token path
            sys.stderr.write(f"{self.client_ip()} {self.command} {self.path_label()} {args[1] if len(args) > 1 else ''}\n")

        def path_label(self):
            return "/mcp/<token>" if self.path.split("?")[0] == mcp_path else self.path.split("?")[0][:40]

        def client_ip(self) -> str:
            # Traefik sets X-Real-Ip / appends to X-Forwarded-For with the real client.
            real = self.headers.get("X-Real-Ip")
            if real:
                return real.strip()
            fwd = self.headers.get("X-Forwarded-For")
            if fwd:
                return fwd.split(",")[-1].strip()
            return self.client_address[0]

        def send_json(self, code: int, body, extra: dict | None = None):
            raw = b"" if body is None else json.dumps(body, separators=(",", ":")).encode()
            self.send_response(code)
            if body is not None:
                self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.end_headers()
            if raw:
                self.wfile.write(raw)

        def gate(self) -> bool:
            path = self.path.split("?")[0]
            if not hmac.compare_digest(path.encode(), mcp_path.encode()):
                self.send_json(404, {"error": "not found"})
                return False
            ip = self.client_ip()
            if allow:
                try:
                    addr = ipaddress.ip_address(ip)
                except ValueError:
                    addr = None
                if addr is None or not any(addr in n for n in allow):
                    self.send_json(403, {"error": "forbidden"})
                    return False
            if not limiter.allow(ip):
                self.send_json(429, {"error": "slow down"}, {"Retry-After": "30"})
                return False
            return True

        def do_GET(self):
            if self.path == "/healthz":
                self.send_json(200, {"ok": True})
                return
            if self.gate():
                # No server-initiated stream: stateless JSON responses only.
                self.send_json(405, {"error": "use POST"}, {"Allow": "POST"})

        def do_DELETE(self):
            if self.gate():
                self.send_json(405, {"error": "stateless server"}, {"Allow": "POST"})

        def do_POST(self):
            if not self.gate():
                return
            length = int(self.headers.get("Content-Length") or 0)
            if length <= 0 or length > 64 * 1024:
                self.send_json(413 if length else 400, rpc_error(None, -32600, "bad body size"))
                return
            try:
                msg = json.loads(self.rfile.read(length))
            except (ValueError, UnicodeDecodeError):
                self.send_json(400, rpc_error(None, -32700, "Parse error"))
                return
            if isinstance(msg, list):
                replies = [r for r in (handle_rpc(m, collector) for m in msg[:20]) if r]
                self.send_json(200 if replies else 202, replies or None)
            else:
                reply = handle_rpc(msg, collector)
                self.send_json(200 if reply else 202, reply)

    return Handler


def main():
    token = os.environ.get("STATUS_TOKEN", "")
    if len(token) < 32 or not token.replace("-", "").replace("_", "").isalnum():
        sys.exit("STATUS_TOKEN must be at least 32 letters/digits (try: openssl rand -hex 32)")
    allow = parse_cidrs(os.environ.get("ALLOW_CIDRS", ""))
    collector = Collector()
    threading.Thread(target=collector.fast_loop, daemon=True).start()
    threading.Thread(target=collector.slow_loop, daemon=True).start()
    port = int(os.environ.get("PORT", "8080"))
    srv = ThreadingHTTPServer(("0.0.0.0", port), make_handler(collector, token, allow, RateLimiter(RATE_PER_MIN)))
    srv.daemon_threads = True
    print(f"forge-server-status {VERSION} on :{port} (sample {SAMPLE_SECONDS}s, "
          f"{len(collector.check_targets)} checks, allowlist {'on' if allow else 'off'})", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
