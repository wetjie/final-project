# Milestone 4, version 2: protocol (fixed 23 Oct 2026, before the new data was opened)

v1 (`docs/m4-protocol.md`, `gait_rf_v1`) mostly detects slow walking, ignores age, and its test set has already been used. v2 tries to fix these problems. It is judged against v1 on data neither model has seen.

## Data and roles

| Dataset | Role | Licence |
| --- | --- | --- |
| **Van Criekinge et al. 2023 (VC)**: 138 able-bodied, 48 subacute stroke; mocap | training / internal CV (as v1) | data CC0, article CC BY 4.0 |
| **Schreiber & Moissenet 2019 (SM)**: 50 healthy adults aged 19–67, 5 speeds incl. 0–0.4 and 0.4–0.8 m/s; mocap, manual events | extra **healthy slow walkers** in training (label able-bodied), and a slow-walk specificity check | CC BY 4.0 |
| **Voisard et al. 2025 (VO)**: 49 stroke (CVA), 73 healthy aged 18–87, plus PD, hip/knee OA, ACL, CIPN, RIL; foot IMUs, own shoes, 6–10 m with U-turn, events by a validated algorithm | **external test only**, never used for any choice | data CC BY (figshare); article CC BY-NC-ND (cited, not copied) |

## v2 changes (all chosen on VC + SM internal CV only)

1. **Age as a feature.** The backend stores the person's age. A second model without age (`v2-noage`) is trained for profiles without one.
2. **Step-time symmetry ratio.** Larger / smaller mean step time of the two feet, label-free; hemiparesis typically gives unequal steps. It is added to the engine with the same definition.
3. **Healthy slow walkers.** SM trials at all speeds are added as able-bodied rows, one row per participant and speed.
4. **Noise-aware training.** Training rows are duplicated with real camera errors added (engine minus mocap, from the **GPJATK dev** walks; the GPJATK test errors stay for evaluation).
5. **Threshold for few false alarms.** The threshold is set at out-of-fold specificity ≥ 0.95 on the able-bodied rows. Sensitivity is reported, whatever it is.
6. **Explanations.** Each flag gives the features furthest from age-matched able-bodied norms (VC + SM, ±10 years). Example: "cadence lower than 95 % of healthy people of this age".

## Evaluation

- **Primary: external test on VO**, CVA vs healthy. It runs **once**, for v1 (unchanged) and for v2 / v2-noage. Each participant's trials are pooled (median 4–5 trials).
  - Reported: AUC, sensitivity, specificity and balanced accuracy, with bootstrap 95 % CIs.
  - Also reported: flag rates in the other VO cohorts (PD, OA, ACL, CIPN, RIL). These are information only: a flag there is not "correct" or "wrong".
- **External plus camera errors**: VO features with GPJATK **test** errors added, front and side, 200 runs.
- **Internal**: 10× repeated stratified 5-fold CV on VC + SM, grouped by participant, for the v2 variants. This is where choices are made.
- **Slow-walk check**: the share of SM participants flagged at each speed, out-of-fold.
- **VC test split from v1**: reported, but marked **already used, optimistic**.

## Decision rules (fixed now)

- **v2 replaces v1** only if v2's external balanced accuracy is ≥ v1's, **and** ≥ 0.70, **and** its front-view camera-error result is ≥ 0.70.
- **If v1's external balanced accuracy is below 0.70**, v1 does not generalise. It is withdrawn from the backend unless v2 meets the rules above, and the assessment returns to `not_assessed`.
- The VO results are reported in full, whatever they are.

## Known limits

- **VO time since stroke is not reported**, and its events come from an algorithm, not a gold standard.
- **SM slow speeds were set by a metronome**, so they are not natural slow walking.
- **Still no data from before a stroke**: awareness only, never diagnosis.

## Changes to this protocol


- 23 Oct 2026, before the external test: Voisard participants are taken from their **first session** only (later sessions may follow treatment), with all trials of that session pooled. Events inside the U-turn window are left out, and no stride spans the U-turn. 46 of the 250 Schreiber speed-condition rows were skipped, mostly at 0–0.4 m/s, because their steps are longer than 1.5 s. One Schreiber participant without an age is left out of the age model. v2 keeps v1's hyperparameters; they were not re-tuned, so that fewer choices are made.

## Results (23 Oct 2026)

The external test (Voisard) was run once, on frozen commit `4073ca9`.

- **v1**: balanced accuracy 0.76 (95 % CI 0.68–0.83), specificity 0.70.
- **v2**: balanced accuracy **0.86** (0.79–0.92), specificity 0.92, sensitivity 0.80.
  - With front-view camera errors: 0.84.
  - Age-matched: 0.75.
- **v2-noage**: 0.81.

**Decision**: v2 replaces v1, and v2-noage is used when the age is unknown. Details and limits: `training/reports/gait_rf_v2_model_card.md`.

## Experiment: timing-only model for the front view (written 6 Nov 2026, before it was run; owner's question)

Question: can a Random Forest that uses only the measures the front view gets right (cadence, stride time, step time; with and without age) separate stroke from healthy walking? **Internal cross-validation only** (VC + SM, the same 10 x 5-fold grouped CV, camera-error augmentation and specificity-0.95 threshold as v2); the external Voisard test is **not** touched. Reported against v2 and v2-noage from the same run. Reading, fixed now: if the timing-only model's balanced accuracy is within 0.05 of v2's, a front-view model is worth a protocol of its own; if not, the front view's reliable measures alone do not separate the groups, and that is reported. Also reported: the share of healthy SM walkers flagged at each speed (does it fall back to "slow = stroke", as v1 did).
- 6 Nov 2026, result (`training/m4/experiment_timing_only.py`, `training/reports/timing_only_internal.json`; internal CV only): v2 balanced accuracy **0.879** (AUC 0.930, sensitivity 0.802), v2-noage 0.807; **timing + age 0.820** (AUC 0.887, sensitivity 0.685, specificity 0.955); **timing only 0.718** (AUC 0.815, sensitivity 0.483). Timing + age is 0.059 below v2: **outside the 0.05 fixed above**, so the reliable front-view measures alone do not separate the groups as well, and no front-view model is pursued now. It also falls back towards "slow = stroke": it flags **40 %** of the healthy SM walkers at the slowest speed (v2: 3 %; timing only: 23 %). Note: timing + age (0.820) is a little above v2-noage (0.807), which uses the measures the front view gets wrong; with an age on the profile the difference to v2 is the stance and symmetry measures.
