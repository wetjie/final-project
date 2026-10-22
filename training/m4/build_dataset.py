"""Build the participant-level feature table (docs/m4-protocol.md).

    python training/m4/build_dataset.py

Reads training/data/vancriekinge/ (C3D files + the article's supplementary PDF for age),
writes training/data/vancriekinge/features.csv (git-ignored).
"""
from __future__ import annotations

import csv
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from features import FEATURES, participant_features, read_events, trial_cycles  # noqa: E402
EXTRA = ("step_time_symmetry_ratio",)

DATA = HERE.parent / "data" / "vancriekinge"


def ages() -> dict[str, int]:
    import pypdf
    text = "\n".join(p.extract_text() for p in pypdf.PdfReader(DATA / "supplementary.pdf").pages)
    out = {f"SUBJ{int(m.group(1))}": int(m.group(2)) for m in re.finditer(r"SUBJ(\d+)\s+(\d+)\s+[MF]\b", text)}
    out.update({f"TVC{int(m.group(1)):02d}": int(m.group(2)) for m in re.finditer(r"TVC\s?(\d+)\s+(\d+)\s+[MF]\b", text)})
    return out


def participants():
    for folder in sorted(d for d in (DATA / "138_HealthyPiG_10.05").glob("SUBJ*") if d.is_dir()):
        yield f"SUBJ{int(folder.name[4:])}", 0, [p for p in folder.glob("*.c3d") if not p.stem.endswith("(0)")]
    for folder in sorted(d for d in (DATA / "50_StrokePiG").glob("TVC*") if d.is_dir()):
        yield f"TVC{int(folder.name[3:]):02d}", 1, [p for p in folder.glob("*.c3d") if "cal" not in p.stem.lower()]


def main():
    age = ages()
    rows, skipped = [], []
    for pid, label, files in participants():
        trials = [trial_cycles(read_events(f)) for f in sorted(files)]
        feats = participant_features(trials)
        if feats is None:
            skipped.append(pid)
            continue
        rows.append({"participant": pid, "stroke": label, "age": age.get(pid), "trials": len(files), **feats})
    out = DATA / "features.csv"
    with open(out, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["participant", "stroke", "age", "trials", "n_strides", *FEATURES, *EXTRA])
        w.writeheader()
        w.writerows(rows)
    print(f"{len(rows)} participants written to {out}; skipped (too few events): {skipped}")
    print(f"able-bodied {sum(r['stroke'] == 0 for r in rows)}, stroke {sum(r['stroke'] == 1 for r in rows)}, "
          f"missing age {[r['participant'] for r in rows if r['age'] is None]}")


if __name__ == "__main__":
    main()
