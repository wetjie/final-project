"""Feature table for Fukuchi et al. 2018 (docs/m4-v4-protocol.md): figshare 10.6084/m9.figshare.5722711, CC BY 4.0.
Overground trials only, one row per person and speed (S slow, C comfortable, F fast), features as for Van Criekinge
(features.py). Events are read from the C3D EVENT group, whose labels here are LHS / RHS (heel strike) and LOFF / ROFF
(toe off) without contexts. Split by person (seed 20261121; young and older separately): WB-train / WB-test.

    python training/m4/build_fukuchi.py
Writes training/data/fukuchi_wbds/features.csv (git-ignored).
"""
from __future__ import annotations

import csv
import re
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from features import FEATURES, participant_features, trial_cycles  # noqa: E402

EXTRA = ("step_time_symmetry_ratio",)
DATA = HERE.parent / "data" / "fukuchi_wbds"
SEED = 20261121
SPEEDS = {"S": "slow", "C": "comfortable", "F": "fast"}


def read_events(path: Path) -> dict[str, dict[str, list[float]]]:
    import ezc3d
    c = ezc3d.c3d(str(path))
    ev = c["parameters"].get("EVENT", {})
    out = {"left": {"strike": [], "off": []}, "right": {"strike": [], "off": []}}
    n = int(ev["USED"]["value"][0]) if "USED" in ev else 0
    if n == 0:
        return out
    labels = [s.strip().upper() for s in ev["LABELS"]["value"]][:n]
    times = np.asarray(ev["TIMES"]["value"])
    times = times.T if times.shape[0] == 2 else times               # (n, 2): minutes, seconds
    for (minutes, seconds), label in zip(times[:n], labels):
        side = {"L": "left", "R": "right"}.get(label[:1])
        kind = "strike" if label[1:] == "HS" else "off" if label[1:] == "OFF" else None
        if side and kind:
            out[side][kind].append(float(minutes) * 60 + float(seconds))
    for s in out.values():
        for k in s:
            s[k].sort()
    return out


def main():
    import pandas as pd
    info = pd.read_csv(DATA / "raw" / "WBDSinfo.csv").drop_duplicates("Subject").set_index("Subject")
    rows, skipped = [], []
    files = sorted((DATA / "extracted").glob("WBDS*walkO*.c3d"))
    people = sorted({int(re.search(r"WBDS(\d+)", f.name).group(1)) for f in files})
    for pid in people:
        for code, speed in SPEEDS.items():
            fs = [f for f in files if re.fullmatch(rf"WBDS{pid:02d}walkO\d+{code}\.c3d", f.name)]
            trials = [trial_cycles(read_events(f)) for f in fs]
            feats = participant_features(trials) if trials else None
            if feats is None:
                skipped.append(f"{pid}{code}")
                continue
            rows.append({"participant": f"WB:{pid:02d}", "stroke": 0, "age": float(info.loc[pid, "Age"]),
                         "group": info.loc[pid, "AgeGroup"], "condition": speed, "trials": len(fs), **feats})
    rng = np.random.default_rng(SEED)
    test = set()
    for group in ("Young", "Older"):
        ids = sorted({r["participant"] for r in rows if r["group"] == group})
        test |= set(rng.choice(ids, size=len(ids) - len(ids) // 2, replace=False))
    for r in rows:
        r["split"] = "WB-test" if r["participant"] in test else "WB-train"
    out = DATA / "features.csv"
    with open(out, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["participant", "stroke", "age", "group", "condition", "trials", "split",
                                           "n_strides", *FEATURES, *EXTRA])
        w.writeheader()
        w.writerows(rows)
    people_split = {s: sorted({(r["participant"], r["group"]) for r in rows if r["split"] == s}) for s in ("WB-train", "WB-test")}
    print(f"{len(rows)} person-speed rows to {out}; skipped: {skipped}")
    for s, p in people_split.items():
        print(s, "people", len(p), "older", sum(g == "Older" for _, g in p))


if __name__ == "__main__":
    main()
