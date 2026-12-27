# NAS Home

A dashboard for monitoring an Ubuntu NAS on a local network. It shows CPU and RAM usage, CPU and HDD temperatures, storage capacity, disk I/O, and Ethernet traffic. The dashboard polls Netdata about every two seconds and displays 60 seconds of metric history. Missing or stale data is flagged on the page.

## Access

| Service | Default address |
| --- | --- |
| Dashboard on Ubuntu | `http://127.0.0.1:19998/` |
| Dashboard from another device on the LAN | `http://192.168.100.3:19998/` |
| Netdata on Ubuntu | `http://127.0.0.1:19999/` |

Use the dashboard to monitor the server. To open shared files, connect to Samba from Windows File Explorer, for example through a configured `V:` network drive.

## Run on Ubuntu

You need Python 3, Netdata Agent listening on port `19999`, and the `findmnt` and `lsblk` utilities. The web server uses the Python standard library.

```bash
git clone https://github.com/votanvu2006/NAS_Home.git
cd NAS_Home
python3 nas_dashboard_server.py
```

Open `http://127.0.0.1:19998/` to check the dashboard. For a different NAS host, adjust `LAN_HOST`, the network interface, and sensor chart IDs in `nas_dashboard_server.py` as needed. The storage chart uses the `/srv/nas` mount point.

```bash
curl -fsS http://127.0.0.1:19998/health
curl -fsS http://127.0.0.1:19998/api/metrics
```

`/health` checks the dashboard server. `/api/metrics` returns the metrics and Netdata connection status.

## Repository contents

| File | Purpose |
| --- | --- |
| `nas-dashboard.html` | Dashboard interface and charts |
| `nas_dashboard_server.py` | HTTP server and Netdata metrics API |
| `systemd/nas-local-dashboard.service` | User-level systemd service template |
| `autostart/netdata-dashboard-kiosk.desktop` | GNOME autostart template for Firefox kiosk mode |
| `start-dashboard.sh`, `open-netdata.sh` | Launch scripts for the dashboard and Netdata |

The startup templates reference the original installation under `~/nas-setup`. Update the absolute paths in the `.service` and `.desktop` files if you install under a different directory or user account. See the [operations guide](nas-dashboard-guide.md) for chart sources and service checks.

## Scope

Live metrics require the Ubuntu NAS and Netdata to be running. NAS files, Samba accounts, and backups are managed separately.
