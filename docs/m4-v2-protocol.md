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
- 6 Nov 2026, owner's question (does the side view make the model usable at home?), on the only kept living-room recordings with both views (`backend/instance/kept_videos/viewer_2026-10-26_*`, copies of the 24 Oct "Webcam test (owner, living room)" walks; healthy adult, 15 fps; `training/evaluation/recheck_rf.py`, engine 0.3.11, no database change). No single walk reaches the model's 10 strides. Pooled like a day: **front** 4 files (two are the same recording), 20 strides, **flagged, score 0.92**; **side** 2 walks, 19 strides, **flagged, score 0.44** (threshold 0.29), reasons swing-time asymmetry 1.10 and stance-time asymmetry 1.14 (healthy 95th percentile about 1.03 / 1.01). Side stance % (61-68) is close to the healthy typical 61.6, unlike front (67-77). So on this one day the side view scores lower than the front view but still flags a healthy adult; two short side walks in a small room (15 fps) are far too few to say whether the side view makes the model usable at home. That needs side-view recordings over a longer path, several days.

## Experiment: training with home stance coverage (written 7 Nov 2026, before it was run; owner's "direction 2")

Why: at home the front view sees a whole stance on **27 %** of strides (278 of 1040 stored real front strides; side 10 of 23), while every lab stride in VC and SM has one. With about 12 strides per lab participant, home coverage leaves one or two stances per side, which is how the home asymmetry values became noisy (`docs/home-baseline-protocol.md`, 25 Oct). Cutting lab walks into short pieces is **not** done: the lab walks have no speeding-up, slowing-down, turns or camera misses to reproduce, and inventing those would be made-up data. Only the measured coverage is used.

Change (`training/m4/experiment_home_stance.py`): for training rows, each stride keeps its stance % with probability 0.27 (else none), several masked copies per participant, then the same features, camera-error augmentation, 10 x 5-fold grouped CV and specificity-0.95 threshold as v2. Evaluated on test folds masked the same way ("home-like") and unmasked ("lab"), against v2 trained as before. External Voisard data: not touched. Then the owner's stored home days are scored with both models.

Reading, fixed now: worth a protocol of its own only if (1) on home-like test folds its balanced accuracy is at least v2's, (2) on lab test folds it is not more than 0.03 below v2's, and (3) on the owner's healthy home days (sway-test profile 29 Oct-2 Nov, living room 25 Oct front and side) it flags fewer days than v2 and none that v2 leaves unflagged. The 28 Oct ankle-weight pilot is reported only. The 27 % was measured on the owner's own walks, which are also scored here; this is stated with the result.
- 7 Nov 2026, result (`training/m4/experiment_home_stance.py`, `training/reports/home_stance_internal.json`; v2-noage features, internal CV with **3** repeats, Voisard untouched). 390 rows (48 stroke); with home coverage 35 % of lab rows lose a stance on one side and cannot be assessed. Balanced accuracy, v2-style training: lab 0.820, home-like 0.836; training with home coverage: lab 0.813, home-like **0.823**. Rule (1) fails (home-like below v2's). Owner's home days (stored strides, same pooling as the backend; v2-style reproduces the stored day results): v2-style flags 3 healthy days (29 Oct, 25 Oct front, 25 Oct side); the masked model flags **5** (adds 31 Oct 0.423 and 2 Nov 0.305) and unflags the ankle-weight pilot (0.322 -> 0.215). Rule (3) fails. **Fails**; not pursued. Learning from noisier stance values made the model rely more on timing alone, which the home walks also make noisy. With the data available, the model's home false flags cannot be removed by training changes; that needs labelled walks recorded in homes, or a view (side, longer path) that measures stance and asymmetry well.

## Explanations: stance compared at the same pace (8 Nov 2026)

The model's reasons compared stance % with healthy people of about the same age at **any** speed (e.g. "typical 62.4"), but stance % rises as walking slows: healthy rows in the training data have a median higher-side stance of about 69 % below 80 steps/min and 61 % above 115. The explanation lines for stance % now use healthy people at about the **same cadence** (bands below 80, 80-105, 105-115, 115+ steps/min, at least 15 people each; VC able-bodied + SM, the model's own training rows; `training/m4/stance_cadence_norms.py` -> `training/models/stance_cadence_norms.json`). Only the explanation text changes; the model, its score, threshold and outcome do not. Without the table the old age-band lines stay.
