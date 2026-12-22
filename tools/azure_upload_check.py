"""Check that a walk video is analysed on Azure end to end (developer tool, 30 Nov 2026).

Signs in (the password is typed here and never shown or saved), uploads one recorded walk as SIMULATED to the person
you pick, then waits for the Azure Function's result and prints it. Simulated walks are labelled as such everywhere
and do not count as real walks.

    .venv\\Scripts\\python.exe tools\\azure_upload_check.py [video.mp4]
"""
from __future__ import annotations

import getpass
import json
import sys
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

BASE = "https://gaitguard-api-b240022a.azurewebsites.net/api/v1"
DEFAULT_VIDEO = Path(__file__).resolve().parents[1] / "backend" / "instance" / "count_clips" / "C01.mp4"


def call(method: str, path: str, token: str | None = None, body: bytes | None = None,
         content_type: str = "application/json") -> dict:
    req = urllib.request.Request(BASE + path, data=body, method=method)
    if body is not None:
        req.add_header("Content-Type", content_type)
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        err = json.loads(e.read() or b"{}").get("error") or {}
        sys.exit(f"{method} {path} failed: HTTP {e.code} {err.get('code')} {err.get('message')}")


def main() -> None:
    video = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_VIDEO
    if not video.is_file():
        sys.exit(f"No video at {video}")
    email = input("Email: ").strip()
    password = getpass.getpass("Password (not shown): ")
    token = call("POST", "/auth/login", body=json.dumps({"email": email, "password": password}).encode())[
        "data"]["tokens"]["access_token"]
    people = call("GET", "/elderly", token)["data"]
    for i, p in enumerate(people):
        print(f"  {i}: {p['full_name']}")
    while True:   # a wrong number asks again instead of stopping
        answer = input(f"Upload to which person (0-{len(people) - 1}, Enter = 0): ").strip() or "0"
        if answer.isdigit() and int(answer) < len(people):
            pick = people[int(answer)]
            break
        print(f"  Type a number from 0 to {len(people) - 1}.")

    boundary = uuid.uuid4().hex
    body = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"origin\"\r\n\r\nsimulated\r\n"
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"video\"; filename=\"{video.name}\"\r\n"
            f"Content-Type: video/mp4\r\n\r\n").encode() + video.read_bytes() + f"\r\n--{boundary}--\r\n".encode()
    started = time.monotonic()
    rec = call("POST", f"/elderly/{pick['id']}/recordings", token, body, f"multipart/form-data; boundary={boundary}")
    sid = rec["data"]["id"]
    print(f"Uploaded {video.name} ({video.stat().st_size / 1e6:.1f} MB) as simulated to {pick['full_name']}: {sid}")

    status = None
    while time.monotonic() - started < 600:
        data = call("GET", f"/recordings/{sid}", token)["data"]
        if data["status"] != status:
            status = data["status"]
            print(f"{time.monotonic() - started:6.1f} s  {status}")
        if status in ("done", "failed"):
            break
        time.sleep(5)
    if status == "failed":
        sys.exit(f"Analysis FAILED: {data.get('error')}")
    if status != "done":
        sys.exit("No result after 10 minutes.")
    a = data.get("analysis") or {}
    print(f"Analysed in {time.monotonic() - started:.1f} s. View: {data.get('view')}, quality passed: "
          f"{data.get('quality_passed')}, cycles: {data.get('cycles_detected')}")
    issues = [i.get("code") for i in (a.get("quality") or {}).get("issues") or []]
    if issues:
        print(f"  quality issues: {issues}")
    for name, m in (a.get("metrics") or {}).items():
        if isinstance(m, dict) and m.get("value") is not None:
            print(f"  {name}: {m['value']} {m.get('unit') or ''} ({m.get('status')})")


if __name__ == "__main__":
    main()
