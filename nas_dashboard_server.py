#!/usr/bin/python3
"""Loopback-only web server for the local NAS metrics dashboard."""

from __future__ import annotations

import datetime as dt
import json
import os
import re
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import urlopen


ROOT = Path(__file__).resolve().parent
HTML_PATH = ROOT / "nas-dashboard.html"
NETDATA_BASE = "http://127.0.0.1:19999/api/v1"
LOCAL_HOST = "127.0.0.1"
LAN_HOST = "192.168.100.3"
PORT = 19998
HISTORY_SECONDS = 60
HISTORY_POINTS = 30

BASE_CHARTS = {
    "cpu": ("system.cpu", "percentage"),
    "ram": ("system.ram", "MiB"),
    "nas": ("disk_space./srv/nas", "GiB"),
    "cpu_temp": (
        "sensors.temperature_coretemp-isa-0000_temp1_Package_id_0_input",
        "degrees Celsius",
    ),
    "network": ("net.enp1s0", "kilobits/s"),
}


def normalized_label(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", value.lower()).strip("_")


def json_request(url: str) -> dict | list:
    with urlopen(url, timeout=2.5) as response:
        return json.load(response)


def read_mount_device(mountpoint: str = "/srv/nas") -> dict:
    result = {
        "mounted": False,
        "mountpoint": mountpoint,
        "source": None,
        "block_device": None,
        "model": None,
        "serial": None,
        "error": None,
    }
    try:
        with open("/proc/self/mounts", encoding="utf-8") as mounts:
            for line in mounts:
                fields = line.split()
                if len(fields) >= 3 and fields[1].replace("\\040", " ") == mountpoint:
                    result["mounted"] = True
                    result["source"] = fields[0]
                    break
        if not result["mounted"]:
            result["error"] = f"{mountpoint} is not mounted"
            return result

        source = result["source"] or ""
        if not source.startswith("/dev/"):
            result["error"] = f"unexpected mount source: {source}"
            return result

        source_name = os.path.basename(os.path.realpath(source))
        sys_path = os.path.realpath(f"/sys/class/block/{source_name}")
        block_device = os.path.basename(os.path.dirname(sys_path))
        if not block_device.startswith("sd") and not block_device.startswith("nvme"):
            block_device = source_name
        result["block_device"] = block_device
        try:
            completed = subprocess.run(
                ["lsblk", "--json", "--nodeps", "--output", "NAME,MODEL,SERIAL", f"/dev/{block_device}"],
                check=True,
                capture_output=True,
                text=True,
                timeout=2,
            )
            devices = json.loads(completed.stdout).get("blockdevices", [])
            if devices:
                result["model"] = devices[0].get("model")
                result["serial"] = devices[0].get("serial")
        except (OSError, subprocess.SubprocessError, ValueError, json.JSONDecodeError):
            result["model"] = None
            result["serial"] = None
        return result
    except OSError as exc:
        result["error"] = str(exc)
        return result


def fetch_chart(chart_id: str, expected_units: str, charts: dict, now: float) -> dict:
    chart = charts.get(chart_id)
    base = {
        "chart_id": chart_id,
        "expected_units": expected_units,
        "units": None,
        "update_every": None,
        "status": "unavailable",
        "age_seconds": None,
        "latest": None,
        "history": [],
        "error": None,
    }
    if not chart:
        base["error"] = "chart is not present in Netdata API"
        return base

    units = chart.get("units")
    base["units"] = units
    base["update_every"] = chart.get("update_every")
    if units != expected_units:
        base["error"] = f"unit mismatch: expected {expected_units}, got {units}"
        return base

    query = urlencode(
        {
            "chart": chart_id,
            "after": -HISTORY_SECONDS,
            "points": HISTORY_POINTS,
            "format": "json",
        }
    )
    try:
        data = json_request(f"{NETDATA_BASE}/data?{query}")
        labels = data.get("labels", [])
        rows = data.get("data", [])
        if not labels or not rows:
            base["error"] = "Netdata returned no samples"
            return base

        dimension_names = [normalized_label(label) for label in labels[1:]]
        chart_dimensions = {normalized_label(name) for name in chart.get("dimensions", {})}
        missing_dimensions = chart_dimensions.difference(dimension_names)
        if missing_dimensions:
            base["error"] = "data is missing chart dimensions: " + ", ".join(sorted(missing_dimensions))
            return base
        samples = []
        for row in rows:
            if len(row) < len(labels):
                continue
            values = {}
            for index, name in enumerate(dimension_names, start=1):
                value = row[index]
                values[name] = float(value) if isinstance(value, (int, float)) else None
            samples.append({"time": float(row[0]), "values": values})
        if not samples:
            base["error"] = "Netdata returned no usable samples"
            return base

        # Netdata returns this API's multi-point rows newest-first.
        samples.sort(key=lambda sample: sample["time"])
        latest = samples[-1]
        empty_dimensions = [name for name in chart_dimensions if latest["values"].get(name) is None]
        if empty_dimensions:
            base["error"] = "latest sample has no values for: " + ", ".join(sorted(empty_dimensions))
            base["history"] = samples
            return base
        age = now - latest["time"]
        interval = max(1, int(chart.get("update_every") or 1))
        stale_after = max(8, interval * 3)
        if age < -5:
            base["status"] = "stale"
            base["error"] = "sample timestamp is ahead of the local clock"
        elif age > stale_after:
            base["status"] = "stale"
            base["error"] = f"last sample is {age:.0f}s old"
        else:
            base["status"] = "live"
        base["age_seconds"] = round(age, 1)
        base["latest"] = latest["values"]
        base["history"] = samples
        return base
    except (HTTPError, URLError, TimeoutError, OSError, ValueError, json.JSONDecodeError) as exc:
        base["error"] = f"{type(exc).__name__}: {exc}"
        return base


def chart_health(metric: dict) -> dict:
    return {key: metric.get(key) for key in ("status", "error", "age_seconds", "chart_id", "units")}


def collect_metrics() -> dict:
    checked_at = time.time()
    result = {
        "checked_at": checked_at,
        "checked_at_local": dt.datetime.fromtimestamp(checked_at).astimezone().isoformat(timespec="seconds"),
        "netdata": {"status": "disconnected", "version": None, "error": None},
        "disk": read_mount_device(),
        "interface": {"name": "enp1s0", "present": os.path.exists("/sys/class/net/enp1s0")},
        "metrics": {},
    }

    try:
        info = json_request(f"{NETDATA_BASE}/info")
        charts_response = json_request(f"{NETDATA_BASE}/charts")
        charts = charts_response.get("charts", {})
        result["netdata"] = {"status": "connected", "version": info.get("version"), "error": None}
    except (HTTPError, URLError, TimeoutError, OSError, ValueError, json.JSONDecodeError) as exc:
        result["netdata"]["error"] = f"{type(exc).__name__}: {exc}"
        charts = {}

    chart_specs = dict(BASE_CHARTS)
    disk_device = result["disk"].get("block_device")
    if disk_device:
        chart_specs["disk_io"] = (f"disk.{disk_device}", "KiB/s")
        chart_specs["hdd_temp"] = (f"smartctl.device_{disk_device}_type_sat_temperature", "Celsius")
    else:
        chart_specs["disk_io"] = ("disk.sda", "KiB/s")
        chart_specs["hdd_temp"] = ("smartctl.device_sda_type_sat_temperature", "Celsius")

    for name, (chart_id, units) in chart_specs.items():
        metric = fetch_chart(chart_id, units, charts, checked_at)
        if name == "disk_io" and (not result["disk"].get("mounted") or not disk_device):
            metric["status"] = "unavailable"
            metric["latest"] = None
            metric["error"] = result["disk"].get("error") or "cannot map /srv/nas to a block device"
        if name == "network" and not result["interface"]["present"]:
            metric["status"] = "unavailable"
            metric["latest"] = None
            metric["error"] = "network interface enp1s0 is not present"
        result["metrics"][name] = metric

    result["status"] = "live" if result["netdata"]["status"] == "connected" else "disconnected"
    result["metric_health"] = {name: chart_health(metric) for name, metric in result["metrics"].items()}
    return result


class Handler(BaseHTTPRequestHandler):
    server_version = "NASLocalDashboard/1.0"

    def send_bytes(self, status: int, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        path = urlsplit(self.path).path
        if path == "/health":
            body = json.dumps({"service": "nas-local-dashboard", "status": "ready"}).encode()
            self.send_bytes(200, body, "application/json; charset=utf-8")
            return
        if path == "/api/metrics":
            body = json.dumps(collect_metrics(), separators=(",", ":")).encode()
            self.send_bytes(200, body, "application/json; charset=utf-8")
            return
        if path in ("/", "/index.html"):
            try:
                body = HTML_PATH.read_bytes()
            except OSError as exc:
                self.send_bytes(500, str(exc).encode(), "text/plain; charset=utf-8")
                return
            self.send_bytes(200, body, "text/html; charset=utf-8")
            return
        self.send_bytes(404, b"Not found", "text/plain; charset=utf-8")

    def log_message(self, fmt: str, *args: object) -> None:
        sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % args))


def main() -> None:
    local_server = ThreadingHTTPServer((LOCAL_HOST, PORT), Handler)
    local_server.daemon_threads = True
    print(f"NAS dashboard listening at http://{LOCAL_HOST}:{PORT}/", flush=True)

    def serve_lan() -> None:
        while True:
            try:
                lan_server = ThreadingHTTPServer((LAN_HOST, PORT), Handler)
                lan_server.daemon_threads = True
                print(f"NAS dashboard listening at http://{LAN_HOST}:{PORT}/", flush=True)
                lan_server.serve_forever(poll_interval=0.5)
                return
            except OSError as exc:
                print(f"LAN listener {LAN_HOST}:{PORT} not ready: {exc}; retrying in 2s", flush=True)
                time.sleep(2)

    threading.Thread(target=serve_lan, name="nas-dashboard-lan", daemon=True).start()
    local_server.serve_forever(poll_interval=0.5)


if __name__ == "__main__":
    main()
