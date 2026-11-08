"""Healthy stance % by cadence band for the gait model's explanation lines (docs/m4-v2-protocol.md, "Explanations:
stance compared at the same pace"). Rows: VC able-bodied and SM healthy, the model's own training rows.

    python training/m4/stance_cadence_norms.py   -> training/models/stance_cadence_norms.json
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
DATA = HERE.parent / "data"
BANDS = [(0, 80), (80, 105), (105, 115), (115, 200)]
MIN_PEOPLE = 15


def main() -> None:
    vc = pd.read_csv(DATA / "vancriekinge" / "features.csv")
    sm = pd.read_csv(DATA / "schreiber" / "features.csv")
    h = pd.concat([vc[vc.stroke == 0], sm], ignore_index=True)
    out = {"source": "Van Criekinge 2023 able-bodied (CC0) + Schreiber & Moissenet 2019 (CC BY 4.0), one row per "
                     "participant (and speed condition for SM)", "bands": []}
    for lo, hi in BANDS:
        g = h[(h.cadence >= lo) & (h.cadence < hi)]
        if len(g) < MIN_PEOPLE:
            raise SystemExit(f"band {lo}-{hi}: only {len(g)} rows")
        out["bands"].append({"cadence_from": lo, "cadence_to": hi, "n": int(len(g)),
                             **{k: [round(float(np.percentile(g[k], q)), 2) for q in (5, 50, 95)]
                                for k in ("stance_pct_high", "stance_pct_low")}})
    path = HERE.parent / "models" / "stance_cadence_norms.json"
    path.write_text(json.dumps(out, indent=1), encoding="utf-8")
    for b in out["bands"]:
        print(b)


if __name__ == "__main__":
    main()
