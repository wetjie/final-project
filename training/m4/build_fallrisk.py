"""Feature table for the fall-risk older adults (docs/m4-v3-protocol.md): Caicedo et al., Mendeley Data
10.17632/xgw6bg3g8h.1, CC BY 4.0. Same features as Van Criekinge (features.py), one row per person, labelled
able-bodied; split by person (seed 20261120) into FR-train and FR-test.

    python training/m4/build_fallrisk.py
Writes training/data/fallrisk_older/features.csv (git-ignored).
"""
from __future__ import annotations

import csv
import re
import sys
import warnings
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from features import FEATURES, participant_features, read_events, trial_cycles  # noqa: E402

EXTRA = ("step_time_symmetry_ratio",)
DATA = HERE.parent / "data" / "fallrisk_older"
SEED = 20261120


def main():
    import pandas as pd
    demo = pd.read_excel(DATA / "01_demography_sppb_mmse.xlsx")
    demo = demo.dropna(subset=["Subject ID"])
    number = re.compile(r"^Subject\s*(\d+)$")                  # the sheet ends with summary rows (mean, SD)
    age = {"Subject%02d" % int(m.group(1)): a for s, a in zip(demo["Subject ID"], demo["Age (Years)"])
           if (m := number.match(str(s).strip()))}
    people = sorted({p.name[:9] for p in (DATA / "04_Dataset").glob("Subject*_0*.c3d")})
    rows, skipped = [], []
    for pid in people:
        files = sorted((DATA / "04_Dataset").glob(f"{pid}_0*.c3d"))
        trials = []
        for f in files:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                try:
                    trials.append(trial_cycles(read_events(f)))
                except Exception as e:                        # unreadable file: the person may still have enough
                    print(f"{f.name}: unreadable ({type(e).__name__})")
        feats = participant_features(trials) if trials else None
        if feats is None:
            skipped.append(pid)
            continue
        rows.append({"participant": f"FR:{pid}", "stroke": 0, "age": age.get(pid), "trials": len(files), **feats})
    ids = sorted(r["participant"] for r in rows)
    rng = np.random.default_rng(SEED)
    test = set(rng.choice(ids, size=len(ids) - len(ids) // 2, replace=False))   # half (rounded down) to train
    for r in rows:
        r["split"] = "FR-test" if r["participant"] in test else "FR-train"
    out = DATA / "features.csv"
    with open(out, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["participant", "stroke", "age", "trials", "split", "n_strides", *FEATURES,
                                           *EXTRA])
        w.writeheader()
        w.writerows(rows)
    print(f"{len(rows)} people written to {out}; skipped (too few events or unreadable): {skipped}")
    print(f"FR-train {sum(r['split'] == 'FR-train' for r in rows)}, FR-test {sum(r['split'] == 'FR-test' for r in rows)}; "
          f"missing age {[r['participant'] for r in rows if r['age'] is None]}")


if __name__ == "__main__":
    main()
