#!/bin/bash
set -u
dashboard_url="http://127.0.0.1:19998/"

if ! /usr/bin/python3 - "$dashboard_url" <<'PY'
import json
import sys
import urllib.request
try:
    with urllib.request.urlopen(sys.argv[1] + "health", timeout=1) as response:
        data = json.load(response)
    raise SystemExit(0 if response.status == 200 and data.get("service") == "nas-local-dashboard" else 1)
except Exception:
    raise SystemExit(1)
PY
then
  /usr/bin/systemctl --user start nas-local-dashboard.service
fi

ready=0
for attempt in {1..40}; do
  if /usr/bin/python3 - "$dashboard_url" <<'PY'
import json
import sys
import urllib.request
try:
    with urllib.request.urlopen(sys.argv[1] + "health", timeout=1) as response:
        data = json.load(response)
    raise SystemExit(0 if response.status == 200 and data.get("service") == "nas-local-dashboard" else 1)
except Exception:
    raise SystemExit(1)
PY
  then
    ready=1
    break
  fi
  sleep 0.25
done

if [ "$ready" -ne 1 ]; then
  exit 1
fi

exec /usr/bin/google-chrome-stable --new-window "$dashboard_url"
