# NAS local dashboard

`nas-dashboard.html` is a single-screen, no-scroll metrics page served by `nas_dashboard_server.py` at `http://127.0.0.1:19998/` on the PC and `http://192.168.100.3:19998/` from the trusted home LAN. It uses only Python's standard library and reads live values from the local Netdata Agent at `http://127.0.0.1:19999/`. The server listens only on loopback and the Ubuntu NAS Ethernet address; it does not bind to every network interface and does not use Netdata Cloud.

## Start and open

- Start the dashboard on demand with `bash ~/nas-setup/start-dashboard.sh`. The launcher starts `nas-local-dashboard.service` if needed, waits for the web server, and opens a normal Chrome window.
- Closing Chrome or the terminal leaves the web server running. To stop it, run `systemctl --user stop nas-local-dashboard.service`. Netdata availability is reported by the dashboard.
- If upgrading from an installation that launched at sign-in, disable the previous GNOME Startup Applications entry and run `systemctl --user disable nas-local-dashboard.service`. The launcher can still start the service on demand.
- From the Windows laptop, open `http://192.168.100.3:19998/`. The page's **Netdata Dashboard** link follows the address used to open the page, so it opens the original Agent interface on the same host. On the PC, `~/nas-setup/open-netdata.sh` also opens the original interface from a terminal. Use `Alt+Left` to return to the local dashboard if the link replaced the current page.
- Use `Alt+F4` to close the dashboard window.

## Metrics and source validation

The web page polls its local server about every two seconds. The Python server requests a 60-second, 30-point history from the Agent API and validates the returned unit for every chart.

| Page card | Netdata chart | Expected unit | Source check |
|---|---|---|---|
| CPU | `system.cpu` | `percentage` | Sum the non-idle dimensions |
| RAM | `system.ram` | `MiB` | Used, free, cached, and buffers dimensions |
| CPU temperature | `sensors.temperature_coretemp-isa-0000_temp1_Package_id_0_input` | `degrees Celsius` | CPU package sensor |
| HDD temperature | `smartctl.device_<mounted-disk>_type_sat_temperature` | `Celsius` | SMART temperature for the parent disk of `/srv/nas` |
| NAS space | `disk_space./srv/nas` | `GiB` | Used, available, and root-reserved dimensions |
| HDD read/write | `disk.<mounted-disk>` | `KiB/s` | `/srv/nas` mount source is resolved through `/sys/class/block` before selecting the chart |
| Ethernet | `net.enp1s0` | `kilobits/s` | Requires the `enp1s0` interface to exist |

At setup time, `/srv/nas` is `/dev/sda1` on the WDC WD10EZEX-00BBHA0, so the HDD charts are `disk.sda` and `smartctl.device_sda_type_sat_temperature`. These are resolved again at runtime. The chart IDs and actual units appear on each card.

If Netdata is unreachable, a chart is missing, the mount or interface is missing, or a sample is older than its allowed freshness window, the page shows **DISCONNECTED**, **NO DATA**, or **STALE**. Missing values remain an em dash and are never converted to zero. The HDD temperature chart has a 30-second freshness limit because Netdata samples it every 10 seconds; other charts use at least an 8-second limit.

## Manual checks

```sh
systemctl is-active netdata smbd
systemctl --user is-active nas-local-dashboard.service
ss -ltn '( sport = :19998 )'
python3 -m py_compile ~/nas-setup/nas_dashboard_server.py
python3 - <<'PY'
import json, urllib.request
with urllib.request.urlopen('http://127.0.0.1:19998/api/metrics', timeout=5) as r:
    d = json.load(r)
print(d['netdata'])
print(d['disk'])
print(d['metric_health'])
PY
```

The local Netdata Metrics page remains available at `http://127.0.0.1:19999/`.
