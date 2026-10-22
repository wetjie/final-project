"""Live view of a camera and its recordings, from the backend API (development tool).

    python tools/watch_device.py --login backend/instance/dev_login.json [--base http://127.0.0.1:5000]

The login file is a git-ignored JSON {"email", "password", "elderly_id"}. Every few seconds
this prints the device status / last heartbeat when it changes, and each new recording's
result once it is analysed. Nothing is stored. Ctrl-C to stop.
"""
from __future__ import annotations

import argparse
import json
import time
import urllib.error
import urllib.request
from pathlib import Path

SHOW = ("cadence", "stride_time", "step_time", "stance_pct_left", "stance_pct_right", "stride_time_variability")


class Api:
    def __init__(self, base: str, login: dict):
        self.base, self.login, self.token = base.rstrip("/") + "/api/v1", login, None

    def _req(self, method, path, body=None, auth=True):
        headers = {"Content-Type": "application/json"}
        if auth:
            headers["Authorization"] = f"Bearer {self.token}"
        req = urllib.request.Request(self.base + path, method=method, headers=headers,
                                     data=None if body is None else json.dumps(body).encode())
        with urllib.request.urlopen(req, timeout=15) as r:
            return json.loads(r.read())["data"]

    def get(self, path):
        if self.token is None:
            self.sign_in()
        try:
            return self._req("GET", path)
        except urllib.error.HTTPError as e:
            if e.code != 401:
                raise
            self.sign_in()                       # access token expired
            return self._req("GET", path)

    def sign_in(self):
        d = self._req("POST", "/auth/login", {"email": self.login["email"], "password": self.login["password"]},
                      auth=False)
        self.token = d["tokens"]["access_token"]


def describe(rec: dict) -> str:
    a = rec.get("analysis") or {}
    q = a.get("quality") or {}
    head = f"[{rec['captured_at']}] {rec['origin']} {rec['status']}"
    if rec["status"] != "done":
        err = rec.get("error") or {}
        return f"{head} {err.get('code', '')} {err.get('message', '')}".rstrip()
    if not q.get("passed"):
        return f"{head}: quality failed: " + ", ".join(i["code"] for i in q.get("issues", []))
    m = a.get("metrics", {})
    parts = []
    for k in SHOW:
        v = m.get(k) or {}
        if v.get("value") is not None:
            iv = f" ({v['interval'][0]}-{v['interval'][1]})" if v.get("interval") else ""
            parts.append(f"{k} {v['value']}{iv}")
    return (f"{head}: view {q.get('view')}, fps {q.get('fps')}, {a.get('cycles_detected')} cycles\n    "
            + ("\n    ".join(parts) or "no metric published: " + "; ".join(a.get("warnings", [])[-2:])))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--login", type=Path, required=True)
    ap.add_argument("--base", default="http://127.0.0.1:5000")
    ap.add_argument("--every", type=float, default=3.0)
    args = ap.parse_args(argv)
    login = json.loads(args.login.read_text(encoding="utf-8"))
    api = Api(args.base, login)
    eid = login["elderly_id"]
    seen, last_dev = {}, None
    print(f"watching {args.base} (Ctrl-C to stop)")
    while True:
        try:
            for d in api.get(f"/elderly/{eid}/devices"):
                hb = d.get("last_heartbeat") or {}
                line = (f"device '{d['name']}': {d['status']}, last seen {d['last_seen_at']}, "
                        f"fps {hb.get('last_burst_fps')}, frames {hb.get('last_burst_frames')}, "
                        f"rssi {hb.get('rssi_dbm')}, temp {hb.get('temperature_c')}")
                if line != last_dev:
                    print(line, flush=True)
                    last_dev = line
            for rec in api.get(f"/elderly/{eid}/recordings?limit=10"):
                if seen.get(rec["id"]) != rec["status"]:
                    seen[rec["id"]] = rec["status"]
                    print(describe(api.get(f"/recordings/{rec['id']}")), flush=True)
        except (urllib.error.URLError, OSError) as exc:
            print(f"backend not reachable: {exc}", flush=True)
        time.sleep(args.every)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
