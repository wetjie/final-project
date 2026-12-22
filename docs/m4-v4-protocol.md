# Milestone 4, version 4: still more healthy older adults (written 20 Nov 2026, before the new data was opened)

Owner, after v3 failed (`docs/m4-v3-protocol.md`): "v3你说消掉误报，继续加新的". v3 (21 more healthy older adults) moved
the model the intended way on lab data (one fewer of 22 new older adults flagged; healthy over-50 specificity on Voisard
0.70 -> 0.75) but not by the amount fixed beforehand, and at home it moved false flags between days (3 removed, 2 new).
v4 adds a larger set of healthy older adults, including slow walking.

## New data

**Fukuchi et al. 2018, "A public data set of overground and treadmill walking kinematics and kinetics of healthy
individuals"** (PeerJ 6:e4640; figshare 10.6084/m9.figshare.5722711, **CC BY 4.0**): 24 young and 27 older healthy
adults, barefoot, motion capture with force platforms, overground and treadmill at a range of speeds; C3D files with
gait events (`WBDSc3dWithGaitEvents.zip`) and a metadata file. Added to `THIRD_PARTY_NOTICES.md`.

Fixed before opening the files:
- **Overground trials only** (VC and SM are overground; treadmill walking differs). One row per person and speed, as
  for Schreiber, features with `training/m4/features.py` from the C3D events. A person-speed with too few events is
  skipped and listed.
- Label able-bodied (0); the dataset recruited healthy volunteers. Anyone the metadata marks with a disease or an
  assistive device is excluded.
- **Split by person, seed 20261121**: half of the people (rounded down; young and old split separately) go to training
  (`WB-train`), the rest to a **held-out test** (`WB-test`), never used for any choice.
- The fall-risk older adults (`docs/m4-v3-protocol.md`) are **all** used for training now (their test half was used
  once, for v3, and is development data from here on).

## v4

v2's recipe unchanged (as v3): VC + SM + all 43 fall-risk older adults + WB-train; also v4-noage. Nothing is tuned.

## Tests and decision (fixed now; the same limits as v3, not relaxed)

1. **WB-test older adults** (new, independent): share flagged, v2 vs v4, all their speeds counted per person (a person
   counts as flagged if any of their speeds is flagged). Young WB-test adults reported.
2. **Voisard, third use** (optimistic): all, age-matched (healthy >= 50), front camera errors.
3. **Stored home days** (development): scored as for v3, on a copy of the database.

**v4 replaces v2 only if all hold:** WB-test older adults flagged strictly fewer than with v2; Voisard age-matched
specificity >= 0.80; Voisard balanced accuracy >= 0.84 and with front camera errors >= 0.70; Voisard sensitivity >=
0.75; **no stored real home day that is not flagged with v2 becomes flagged with v4**. v4-noage against v2-noage with
the same margins as in v3. Otherwise v2 stays. Limits are not changed after the results.

## Known limits

Lab walking, barefoot; Voisard has been used twice before; only WB-test is new; still no gait from before a stroke.

## Data as opened (20 Nov 2026)

`WBDSc3dWithGaitEvents.zip` (md5 matches figshare) holds overground files for 42 people (18 older, 24 young; the
metadata lists 51); events are labelled LHS / RHS / LOFF / ROFF without contexts, read by `training/m4/build_fukuchi.py`.
The metadata notes only marker and force-plate issues, so nobody was excluded. 126 person-speed rows, none skipped.
WB-train 21 people (9 older), WB-test 21 (9 older). Medians, older adults: slow 97 steps/min (stance 64 %), comfortable
115, fast 130.

## Results (20 Nov 2026)

Internal CV (`training/reports/gait_rf_v4_internal.json`; VC 186 + SM 204 + FR 43 + WB 63 rows): v4 balanced
accuracy 0.848 (sensitivity 0.744), v4-noage 0.787 (0.621).

Tests (`training/m4/evaluate_v4.py`, `training/reports/gait_rf_v4_tests.json`; Voisard third use):

| | WB-test older flagged (of 9) | of which slow / comfortable / fast | WB-test young (of 12) | Voisard bal | sensitivity | age-matched spec | front camera errors |
| --- | --- | --- | --- | --- | --- | --- | --- |
| v2 | **9** | 9 / 3 / 0 | 1 | 0.857 | 0.796 | 0.70 | 0.835 |
| v4 | 8 | 8 / 3 / 0 | 0 | 0.806 | 0.694 | 0.70 | 0.783 |
| v2-noage | 8 | 8 / 0 / 0 | 5 | 0.809 | 0.714 | 0.85 | 0.748 |
| v4-noage | **3** | 3 / 0 / 0 | 1 | 0.772 | 0.612 | 0.85 | 0.735 |

Stored real home days (every assessed day used the no-age model): v4-noage removed 28 Oct's flag (0.322 -> 0.151),
kept 31 Oct (0.346) and 9 Nov side (0.305) flagged, and flagged no day that v2 did not.

**Decision: v4 fails; v2 stays.** v4 fails the age-matched specificity (0.70 < 0.80), balanced accuracy (0.806 < 0.84)
and sensitivity (0.694 < 0.75) rules; v4-noage fails balanced accuracy and sensitivity. Both pass the WB-test and home
rules.

**Finding for the report.** The new held-out older adults show what v2's card warned: v2 flags **all 9 healthy older
adults when they walk slowly** (and 3 of 9 at their own comfortable pace, 0 of 9 fast). Adding healthy slow walkers
lowers these false flags (v4-noage 3 of 9) but lowers stroke sensitivity with it (0.71 -> 0.61): in these data slow
walking carries most of what separates the stroke group, so a timing-only model cannot drop one without the other.
