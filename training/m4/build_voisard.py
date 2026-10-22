"""Voisard et al. 2025 (data CC BY): EXTERNAL TEST ONLY (docs/m4-v2-protocol.md).

One row per participant from the FIRST session (later sessions may follow treatment), all its
trials pooled. Events: the dataset's per-foot [toe off, heel strike] sample pairs (100 Hz,
validated algorithm); events inside the U-turn window are left out, and no stride spans it.

    python training/m4/build_voisard.py   -> training/data/voisard/features.csv
"""
from __future__ import annotations

import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from features import FEATURES, TrialCycles, participant_features, trial_cycles  # noqa: E402

DATA = HERE.parent / "data" / "voisard"


def trial(meta: dict) -> TrialCycles:
    fs = float(meta.get("freq") or 100.0)
    u0, u1 = (meta.get("uturnBoundaries") or [None, None])[:2]

    def straight(sample):
        return u0 is None or sample < u0 or sample > u1

    ev = {"left": {"strike": [], "off": []}, "right": {"strike": [], "off": []}}
    for side, key in (("left", "leftGaitEvents"), ("right", "rightGaitEvents")):
        for to, hs in meta.get(key) or []:
            if straight(to):
                ev[side]["off"].append(to / fs)
            if straight(hs):
                ev[side]["strike"].append(hs / fs)
    # split at the U-turn so no stride or step spans it
    if u0 is None:
        return trial_cycles(ev)
    parts = []
    for keep in (lambda t: t < u0 / fs, lambda t: t > u1 / fs):
        parts.append(trial_cycles({s: {k: [t for t in v if keep(t)] for k, v in d.items()} for s, d in ev.items()}))
    return TrialCycles([x for p in parts for x in p.strides], [x for p in parts for x in p.steps],
                       [x for p in parts for x in (p.step_sides or [])])


def main():
    by_person = defaultdict(list)
    info = {}
    for f in sorted(DATA.rglob("*_meta.json")):
        meta = json.loads(f.read_text(encoding="utf-8"))
        if int(meta.get("session", 1)) != 1:
            continue
        pid = meta["subject"]
        by_person[pid].append(trial(meta))
        info[pid] = {"cohort": meta.get("pathologyKey") or ("HS" if meta.get("group") == "healthy" else meta.get("group")),
                     "age": meta.get("age"), "deficit_side": meta.get("clinicalDeficitSide"),
                     "sensor": meta.get("sensor")}
    rows, skipped = [], []
    for pid, trials in sorted(by_person.items()):
        feats = participant_features(trials)
        if feats is None:
            skipped.append(pid)
            continue
        i = info[pid]
        rows.append({"participant": f"VO_{pid}", "cohort": i["cohort"], "stroke": int(i["cohort"] == "CVA"),
                     "age": i["age"], "trials": len(trials), "deficit_side": i["deficit_side"], "sensor": i["sensor"],
                     **feats})
    out = DATA / "features.csv"
    names = ["participant", "cohort", "stroke", "age", "trials", "deficit_side", "sensor", "n_strides", *FEATURES,
             "step_time_symmetry_ratio"]
    with open(out, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=names, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    from collections import Counter
    print(f"{len(rows)} participants -> {out}; skipped {skipped}")
    print("by cohort:", dict(Counter(r["cohort"] for r in rows)))


if __name__ == "__main__":
    main()
