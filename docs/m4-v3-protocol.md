# Milestone 4, version 3: more healthy older adults (written 20 Nov 2026, before the new data was opened)

Owner: "random forest继续训练对我们有帮助吗", then "加入" (add the older-adult dataset).

## Why

`gait_rf_v2` (`docs/m4-v2-protocol.md`) scored balanced accuracy 0.86 on the external Voisard test, but **0.75 when the
healthy group is limited to people aged 50 or more** (specificity 0.70: 6 of 20 healthy older people flagged). Its
able-bodied training rows are mostly younger adults (Van Criekinge, Schreiber), so slow walking in healthy old age is
under-represented. One stored home day of a healthy adult (31 Oct) is also flagged. v3 adds healthy older adults.

## New data

**Fall-risk older adults** (Caicedo et al., Data in Brief 2020; Mendeley Data 10.17632/xgw6bg3g8h.1, **CC BY 4.0**):
44 community older adults (37 women, 7 men, 70 ± 9 years), Vicon motion capture at 100 Hz, five C3D files each, events
from Vicon Nexus 2.9.3 (same system family as Van Criekinge). Added to `THIRD_PARTY_NOTICES.md`.

Fixed before opening the files:
- **Label able-bodied (0).** Anyone the demographic file marks with a stroke, another neurological disease or an
  assistive device is **excluded** (not labelled). No other exclusion; low SPPB or POMA scores stay (healthy old age
  includes slow, careful walking, which is the point).
- Features exactly as for Van Criekinge (`training/m4/features.py`: `read_events`, `trial_cycles`,
  `participant_features`), one row per person, age from the demographic file. A person whose C3D files carry too few
  events is skipped and listed.
- **Split by person, fixed seed 20261120**: half of the people (rounded down) go to training (`FR-train`), the other half
  to a **held-out test** (`FR-test`), never used for any choice.

## v3

Exactly v2's recipe (`training/m4/train_v2.py`: features, 500 trees, `min_samples_leaf` 3, 3 noise-augmented copies with
GPJATK dev camera errors, threshold at out-of-fold specificity 0.95 on the able-bodied rows) on VC + SM + FR-train. Also
v3-noage. Nothing is tuned.

## Tests and decision (fixed now)

1. **FR-test** (new, independent): share of these healthy older adults flagged, v2 vs v3.
2. **Voisard external test, second use** (it was the v2 deciding test on 23 Oct, so this use is marked "second use,
   optimistic"; no choice is made on it other than the rule below): all, age-matched (healthy >= 50), with front
   camera errors, same script and the same participants as on 23 Oct.
3. **Stored home days** (development): every real day re-assessed with v3 in a copy of the database; reported per day.

**v3 replaces v2 only if all hold:**
- FR-test: v3 flags **fewer** people than v2 (strictly);
- Voisard age-matched specificity of v3 is **at least 0.10 higher** than v2's 0.70 (i.e. >= 0.80);
- Voisard overall balanced accuracy of v3 **>= 0.84** (v2 0.857 minus 0.02) and with front camera errors **>= 0.70**;
- Voisard stroke sensitivity of v3 **>= 0.75** (v2 0.796);
- **no stored real home day that is not flagged with v2 becomes flagged with v3**.

Otherwise v2 stays and v3 is recorded as failed. The same rules apply to v3-noage against v2-noage. Limits are not
changed after the results.

## Known limits

- The new people are healthy older adults in a lab, barefoot or own shoes as recorded, not at home in front of a camera.
- Voisard has been used before; only FR-test is new.
- Still no gait from before a stroke: awareness only, never diagnosis.

## Data as opened (20 Nov 2026)

The demographic file has no stroke, neurological or assistive-device columns (only sex, age, mass, height, BMI, falls
in the last month, SPPB, MMSE), so the exclusion rule removed nobody; this is a limit (the cohort is described only as
community older adults). Subject 01's five C3D files could not be read (no point labels, no events with either C3D
reader) and it was skipped. 43 people: FR-train 21, FR-test 22 (`training/m4/build_fallrisk.py`); age 54-87 (median
68), cadence median 110 steps/min, about 31 strides per person.

## Results (20 Nov 2026)

Internal CV (`training/reports/gait_rf_v3_internal.json`; VC 186 + SM 204 + FR-train 21 rows): v3 balanced accuracy
0.864 (AUC 0.925, sensitivity 0.773; v2 0.879), v3-noage 0.795 (v2-noage 0.807).

Tests (`training/m4/evaluate_v3.py`, `training/reports/gait_rf_v3_tests.json`; Voisard second use):

| | FR-test flagged (of 22) | Voisard balanced accuracy | sensitivity | age-matched specificity (20 healthy >= 50) | front camera errors |
| --- | --- | --- | --- | --- | --- |
| v2 | 4 | 0.857 | 0.796 | 0.70 | 0.835 |
| **v3** | **3** | 0.854 | 0.776 | **0.75** | 0.836 |
| v2-noage | 1 | 0.809 | 0.714 | 0.85 | 0.748 |
| v3-noage | 1 | 0.792 | 0.694 | 0.80 | 0.738 |

Stored real home days (copy of the database, the backend's own day features, both models scored on the same values;
every assessed day used the no-age model):

| Day | v2 | v3 |
| --- | --- | --- |
| 28 Oct front | flagged 0.322 | no flag 0.263 |
| 29 Oct front | no flag 0.216 | **flagged 0.294** |
| 31 Oct front | flagged 0.433 | no flag 0.257 |
| 1 Nov, 2 Nov, 10 Nov front; 10 Nov side; one 9 Nov front | no flag | no flag |
| 9 Nov front (second) | no flag 0.193 | **flagged 0.282** |
| 9 Nov side | flagged 0.345 | no flag 0.241 |

**Decision: v3 fails; v2 stays.** v3 met the FR-test, overall, sensitivity and camera-error rules but not the
age-matched specificity rule (0.75 < 0.80), and it newly flags two healthy home days (29 Oct and one 9 Nov), which the
home rule forbids. v3-noage fails the FR-test rule (1 = 1) and the age-matched rule (0.80 < 0.95). Adding 21 healthy
older adults moved the model in the intended direction on lab data (one fewer of 22 new older adults flagged, healthy
over-50 specificity 0.70 -> 0.75) but not by the amount set beforehand, and at home it moved false flags between days
rather than removing them. `gait_rf_v3*.joblib` stay in `training/models/` without a model card, so the backend refuses
them.
