"""Schreiber & Moissenet 2019 (CC BY 4.0): healthy adults at 5 speeds -> one row per participant
and speed condition (docs/m4-v2-protocol.md). Events: the dataset's manual foot strike / foot off.

    python training/m4/build_schreiber.py   -> training/data/schreiber/features.csv
"""
from __future__ import annotations

import csv
import re
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from features import FEATURES, participant_features, read_events, trial_cycles  # noqa: E402

DATA = HERE.parent / "data" / "schreiber"
CONDITIONS = {"C1": "0-0.4 m/s", "C2": "0.4-0.8 m/s", "C3": "0.8-1.2 m/s", "C4": "self-selected", "C5": "fast"}


def ages() -> dict[str, int]:
    import pypdf
    text = "\n".join(p.extract_text() for p in pypdf.PdfReader(DATA / "demographics.pdf").pages)
    return {m.group(1): int(m.group(2)) for m in re.finditer(r"(20\d{5})\s+[MW]\s+(\d+)\s", text)}


def main():
    age = ages()
    trials = defaultdict(list)
    for f in sorted(DATA.rglob("*.c3d")):
        m = re.match(r"(20\d{5})_(C\d)_\d+", f.stem)
        if m:
            trials[(m.group(1), m.group(2))].append(trial_cycles(read_events(f)))
    rows, skipped = [], []
    for (pid, cond), t in sorted(trials.items()):
        feats = participant_features(t)
        if feats is None:
            skipped.append(f"{pid}_{cond}")
            continue
        rows.append({"participant": f"SM{pid}", "condition": cond, "stroke": 0, "age": age.get(pid),
                     "trials": len(t), **feats})
    out = DATA / "features.csv"
    names = ["participant", "condition", "stroke", "age", "trials", "n_strides", *FEATURES, "step_time_symmetry_ratio"]
    with open(out, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=names, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    print(f"{len(rows)} rows ({len({r['participant'] for r in rows})} participants) -> {out}; skipped {len(skipped)}: {skipped[:10]}")
    print("missing age:", sorted({r["participant"] for r in rows if r["age"] is None}))


if __name__ == "__main__":
    main()
