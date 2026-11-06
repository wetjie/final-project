"""docs/sway-alert-protocol.md: score the owner's home test of the sudden-sway alert (written 29 Oct 2026,
before any sway walk was recorded).

Reads the dev database (backend/instance) and a log kept by hand, backend/instance/sway_home_log.json:

    {"profile": "<elderly id>",
     "excluded": {"<session id>": "why, e.g. duplicate recording"},
     "sway_walks": {"<session id>": "weaving" | "lurch"},
     "test_days": {"<session id>": "label of a test day other than the calendar date"}}

test_days exists for the owner's decision of 1 Nov 2026 (see the protocol): it changes the test's day count
only, never the capture time. The log, not the system's output, says which walks are sway walks. Each walk is scored as the system would,
with the same rule (app.alerts.sway_limit), but against counted NORMAL walks only: sway walks never enter the
baseline. Writes training/evaluation/results/sway_home_test.json.

    python training/evaluation/sway_home_score.py
"""
from __future__ import annotations

import json
import os
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
BACKEND = HERE.parents[1] / "backend"
LOG = BACKEND / "instance" / "sway_home_log.json"
OUT = HERE / "results" / "sway_home_test.json"

PER_DAY = 10              # normal walks counted per day; later ones that day are kept but not used
NORMAL_WALKS, DAYS = 40, 5
SWAY_KINDS = {"weaving": 5, "lurch": 5}
MAX_FALSE_ALARMS, MIN_DETECTED = 1, 8


def walks(profile: str) -> list[dict]:
    """Every real recording of the profile, oldest first, with its peak sway (None if unmeasured)."""
    from datetime import timezone
    from zoneinfo import ZoneInfo

    from flask import current_app

    from app.daily import local_date
    from app.models import MonitoringSession
    tz = ZoneInfo(current_app.config["LOCAL_TIMEZONE"])
    rows = (MonitoringSession.query.filter(MonitoringSession.elderly_id == profile, MonitoringSession.origin != "simulated")
            .order_by(MonitoringSession.captured_at).all())
    out = []
    for s in rows:
        a = s.analysis
        busy = s.status in ("receiving", "queued", "processing")
        usable = s.status == "done" and a is not None and a.quality_passed and a.view == "front"
        out.append({"session": s.id, "day": local_date(s.captured_at).isoformat(),
                    "time": s.captured_at.isoformat() + "Z",
                    "local": s.captured_at.replace(tzinfo=timezone.utc).astimezone(tz).strftime("%d %b %H:%M:%S"), "busy": busy,
                    "peak_sway": a.sway_peak if usable else None, "median_sway": a.sway_median if usable else None,
                    "why_unmeasured": None if usable and a.sway_peak is not None else
                    ("still being analysed" if busy else s.status if s.status != "done" else
                     "quality failed" if not (a and a.quality_passed) else
                     f"view {a.view}" if a.view != "front" else "fewer than 4 measured strides")})
    return out


def score(log: dict, rows: list[dict]) -> dict:
    from app.alerts import SWAY_BASELINE_WALKS, sway_limit
    excluded, sway = log.get("excluded", {}), log.get("sway_walks", {})
    unknown = (set(excluded) | set(sway)) - {r["session"] for r in rows}
    if unknown:
        raise SystemExit(f"log names sessions not in this profile: {sorted(unknown)}")
    if set(excluded) & set(sway):
        raise SystemExit("a session is both excluded and a sway walk")
    if bad := {k for k in sway.values() if k not in SWAY_KINDS}:
        raise SystemExit(f"unknown sway kind(s): {bad}")

    per_day, counted, earlier = Counter(), 0, []     # earlier: counted normal walks' values, oldest first
    out = []
    for r in rows:
        r = dict(r)
        r["day"] = log.get("test_days", {}).get(r["session"], r["day"])
        if r["session"] in excluded:
            r.update(role="excluded", reason=excluded[r["session"]])
        elif r["busy"]:
            r.update(role="not yet analysed")
        elif r["session"] in sway:
            r.update(role="sway", kind=sway[r["session"]])
            if len(earlier) < SWAY_BASELINE_WALKS[0]:
                r.update(outcome="too early (baseline has fewer than 20 walks with a value), not scored")
            else:
                b = sway_limit(r["peak_sway"], earlier[::-1])
                r.update(rule=b, outcome="detected" if b["changed"] else
                         "missed (unmeasured)" if r["peak_sway"] is None else "missed")
        elif per_day[r["day"]] >= PER_DAY:
            r.update(role="normal, over the daily limit, not used")
        else:
            per_day[r["day"]] += 1
            counted += 1
            if len(earlier) < SWAY_BASELINE_WALKS[0]:     # the baseline: until 20 walks WITH a value
                r.update(role="normal, baseline")
            else:
                b = sway_limit(r["peak_sway"], earlier[::-1])
                r.update(role="normal, scored", rule=b, outcome="unmeasured" if r["peak_sway"] is None else
                         "false alarm" if b["changed"] else "no alert")
            if r["peak_sway"] is not None:
                earlier.append(r["peak_sway"])
        out.append(r)

    scored = [r for r in out if r["role"] == "normal, scored"]
    measured = [r for r in scored if r["outcome"] != "unmeasured"]
    false_alarms = sum(r["outcome"] == "false alarm" for r in scored)
    sway_scored = [r for r in out if r["role"] == "sway" and "rule" in r]
    by_kind = {k: {"walks": sum(r["kind"] == k for r in sway_scored),
                   "detected": sum(r["kind"] == k and r["outcome"] == "detected" for r in sway_scored)}
               for k in SWAY_KINDS}
    detected = sum(v["detected"] for v in by_kind.values())
    days = len({r["day"] for r in out if r["role"].startswith("normal") and "not used" not in r["role"]})
    complete = (counted >= NORMAL_WALKS and days >= DAYS
                and all(by_kind[k]["walks"] >= n for k, n in SWAY_KINDS.items())
                and not any(r["role"] == "not yet analysed" for r in out))
    return {
        "protocol": "docs/sway-alert-protocol.md", "profile": log["profile"],
        "complete": complete,
        "normal": {"counted": counted, "needed": NORMAL_WALKS, "days": days, "needed_days": DAYS,
                   "baseline": sum(r["role"] == "normal, baseline" for r in out),
                   "baseline_with_value": min(len(earlier), SWAY_BASELINE_WALKS[0]), "scored": len(scored),
                   "scored_measured": len(measured), "unmeasured": len(scored) - len(measured),
                   "false_alarms": false_alarms, "allowed": MAX_FALSE_ALARMS},
        "sway": {"scored": len(sway_scored), "detected": detected, "needed": MIN_DETECTED, "by_kind": by_kind,
                 "too_early": sum(r["role"] == "sway" and "rule" not in r for r in out)},
        "passes": (bool(complete and false_alarms <= MAX_FALSE_ALARMS and detected >= MIN_DETECTED)
                   if complete else None),
        "rows": out,
    }


def main():
    os.chdir(BACKEND)
    sys.path.insert(0, str(BACKEND))
    from wsgi import app
    log = json.loads(LOG.read_text(encoding="utf-8"))
    with app.app_context():
        rep = score(log, walks(log["profile"]))
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(rep, indent=1), encoding="utf-8")
    for r in rep["rows"]:
        v = "-" if r["peak_sway"] is None else f"{r['peak_sway']:.3f}"
        lim = (r.get("rule") or {}).get("limit")
        print(f"{r['local']}  {r['session'][:8]}  {v:>6}  limit {lim if lim else '-':>6}  "
              f"{r['role']}{' / ' + r['kind'] if 'kind' in r else ''}{' -> ' + r['outcome'] if 'outcome' in r else ''}")
    print(json.dumps({k: v for k, v in rep.items() if k != "rows"}, indent=1))


if __name__ == "__main__":
    main()
