# Model card: gait_rf_v2 and gait_rf_v2_noage (Random Forest, Milestone 4 v2)

**Intended use: abnormal-gait awareness.** The model asks whether a walk's *timing*, for the person's age, looks more like that of people after a stroke than like that of healthy adults. It is **not stroke-specific**: on external data it also flags most people with hip or knee osteoarthritis. It does **not** diagnose, predict or rule out a stroke. A walk without a flag is `no_flag_raised`, never "normal".

Protocol, fixed before the new data was opened: `docs/m4-v2-protocol.md`. Numbers: `gait_rf_v2_internal.json`, `gait_rf_external_voisard.json`. Cards: `gait_rf_v2.card.json`, `gait_rf_v2_noage.card.json`.

## What changed from v1, and why

| Change | Reason |
| --- | --- |
| **Age** is a feature (`gait_rf_v2`); `gait_rf_v2_noage` is used when the profile has no age | v1 could not tell "slow because older" from "abnormally slow" |
| **Step-time symmetry ratio** is added (label-free) | Unequal steps are typical after a stroke and do not depend on speed: able-bodied median 1.03 (max 1.12), stroke median 1.12 |
| **Healthy slow walkers** from Schreiber & Moissenet 2019 are added to training | v1 learned "slow = stroke" |
| **Training with real camera errors** | Errors measured on the GPJATK dev walks, so the model is not surprised by camera noise |
| **Threshold** set for specificity ≥ 0.95 | Fewer false alarms for families |
| **Explanations** | Each assessment lists features outside the 5–95 % range of healthy people of about the same age |

## Data

- **Training:**
  - Van Criekinge et al. 2023: 138 able-bodied, 48 subacute stroke; data CC0, article CC BY 4.0.
  - Schreiber & Moissenet 2019: 50 healthy adults at 5 speeds, 204 rows; CC BY 4.0.
- **External test, run once:** Voisard et al. 2025, first session, trials pooled; data CC BY. It contains 49 stroke, 73 healthy aged 18–87, and 24 PD, 15 hip OA, 18 knee OA, 11 ACL, 19 CIPN and 51 RIL. It uses foot IMUs, own shoes and a U-turn, so it is a different centre, sensor and setting.

## Results

**Internal CV.** VC + SM, 10 × 5-fold grouped by participant, threshold at specificity 0.95:

| Variant | AUC | Sensitivity | Specificity | Balanced accuracy | Healthy flagged at 0–0.4 / 0.4–0.8 m/s |
| --- | --- | --- | --- | --- | --- |
| v1 features, VC only | 0.95 | 0.89 | 0.96 | 0.93 | (no slow walkers) |
| v1 features, VC + SM | 0.91 | 0.72 | 0.95 | 0.84 | 30 % / 13 % |
| v2-noage | 0.89 | 0.66 | 0.95 | 0.81 | 33 % / 7 % |
| **v2** | **0.93** | **0.80** | 0.96 | **0.88** | **3 % / 8 %** |

**External test (Voisard, stroke vs healthy, run once):**

| Model | AUC | Sensitivity | Specificity | Balanced accuracy (95 % CI) | Age-matched (healthy ≥ 50) | + front camera errors | + side camera errors |
| --- | --- | --- | --- | --- | --- | --- | --- |
| v1 | 0.82 | 0.82 | 0.70 | 0.76 (0.68–0.83) | 0.78 | 0.70 | 0.73 |
| **v2** | **0.91** | 0.80 | **0.92** | **0.86** (0.79–0.92) | 0.75 | **0.84** | **0.85** |
| v2-noage | 0.86 | 0.71 | 0.90 | 0.81 (0.74–0.88) | 0.78 | 0.75 | 0.75 |

**Decision, by the pre-set rule:** v2 replaces v1, and v2-noage is used when the age is unknown. v1 also generalised (≥ 0.70), but its external specificity of 0.70 means about 1 in 3 healthy people would be flagged.

**Share flagged in the other external cohorts** (information only):

| Model | PD | Hip OA | Knee OA | ACL | CIPN | RIL |
| --- | --- | --- | --- | --- | --- | --- |
| v2 | 38 % | 80 % | 78 % | 36 % | 47 % | 56 % |
| v2-noage | 8 % | 53 % | 56 % | 46 % | 21 % | 31 % |

## Limits

- **Not stroke-specific.** The model detects abnormal gait timing in general. A flag says "the gait looks impaired", not "stroke".
- **Age-matched check.** With healthy people aged ≥ 50 only, v2's external balanced accuracy is 0.75, slightly below v1's 0.78. v2 uses age, so older healthy people are flagged a bit more often.
- **Stroke phase.** Training is on subacute stroke and lab walks, with no gait from *before* a stroke.
- **Metronome speeds.** The SM slow speeds were set by a metronome, not natural slow walking.
- **External labels.** Time since stroke is not reported in the external data, and its events come from an algorithm.
- **Walk length.** The model needs ≥ 10 strides per walk, and the engine withholds very slow walking (steps > 1 s).
