# Can the camera see real gait asymmetry? LIVE-GaitNeuroKids check (fixed 28 Oct 2026, before any video was analysed)

## Why

- Against motion capture on healthy adults (GPJATK dev), the front view adds about 0.08–0.14 of spurious step-time asymmetry (`docs/home-baseline-protocol.md`, measurement check).
- Healthy people have little real asymmetry, so that check could not show whether the camera **detects asymmetry when it is really there**.
- This dataset has children with one-sided cerebral palsy (hemiparesis), whose gait is truly asymmetric, and typically developing children (TD).

## Data

LIVE-GaitNeuroKids (Fernández-González et al., *Sci Data* 2026, doi:10.1038/s41597-026-08424-4; Zenodo 10.5281/zenodo.21278362, **CC BY 4.0**). Owner approved the download on 28 Oct 2026. Kept local in `training/data/livegait/` (git-ignored).
- **Video**: three views per walk (front-left, front-right, sagittal).
- **Reference**: Xsens IMU foot-contact flags per gait cycle, in `ANALYSIS/*_sync_segment.xlsx`.
  - Each foot's cycles are **time-normalised to 101 samples**, so the reference gives each foot's **stance %**, not times.
  - Step time cannot be checked without the raw files (`DATASET.zip`, 7.7 GB, not downloaded).
  - The IMU puts TD stance at about 50 % (typical gait: about 60 %), so its contact rule is offset. Only left-versus-right comparisons are used.
- **Groups used**: CP with hemiparesis (left or right), and TD. Diparesis and toe walking are left out, because their asymmetry is not one-sided.

## Measures

- **Engine**, per walk video, with the production engine: `step_time_symmetry_ratio` and `stance_time_symmetry_ratio`, plus signed left/right versions (log of left / right).
- Front and sagittal views are reported apart. A video the engine rejects (quality or view) is counted as not covered.
- **Reference**, per walk: IMU stance % of each foot (mean over its cycles), and the signed log ratio of left / right stance %.
- **Unit** for the group question: one child, first recorded session, all usable walks of one view pooled (like one day).

## Questions and rules (fixed now)

1. **Group separation** (main):
   - Measure: does the engine's step-time asymmetry, front views, separate the hemiparetic children from the TD children?
   - Statistic: AUC (Mann–Whitney), child level.
   - Ceiling: the IMU stance-% asymmetry AUC on the same children is reported as how separable the groups really are.
   - **Rule**: front AUC ≥ 0.70 counts as "sees real asymmetry".
2. **Agreement**: per walk, the engine's signed stance-time asymmetry against the IMU's signed stance-% asymmetry. Spearman ρ, front and sagittal apart. ρ ≥ 0.5 counts as "tracks it".
3. **Side**: for hemiparetic children, does the engine's longer-stance side match the IMU's? The share of walks that agree is reported.
4. **Change** (descriptive only, few children): between a hemiparetic child's sessions, does the engine's asymmetry move in the same direction as the IMU's? Counts are reported.

**What follows**:
- If question 1 fails in the front views, the step-time asymmetry alert of `docs/home-baseline-protocol.md` is dropped for the front view, even before the home test; only the cadence baseline remains.
- If it passes, the home test goes ahead as written.

## Known limits

- Children aged about 5–12 with cerebral palsy, not adults after stroke.
- Front-left and front-right are oblique views, not straight towards the camera like the corridor.
- The reference gives stance %, not step time; question 1 therefore compares the engine's step-time asymmetry with diagnosis, not with a measured step time.
- Video and IMU are not aligned in time, so only per-walk values are compared.

## Steps run

- 28–29 Oct 2026: production engine on all 431 CP and TD walk videos (`training/evaluation/livegait_check.py cache`), poses not reused between views. The run was stopped once overnight and resumed; finished videos were kept.
- The camera views turned out simpler than expected above: LEFT is the child walking **straight away** down the walkway, RIGHT **straight towards** the camera (not oblique).
- 29 Oct 2026, scored once (`livegait_check.py score`, `training/evaluation/results/livegait_check.json`). Before the run, the scorer crashed on one participant row with no pathology; it was fixed to skip it (no result had been computed).
- **Covered**: 302 videos of 9 hemiparetic and 24 TD children.
  - Passed quality: front-away 99/100, front-towards 96/101, sagittal 76/101 (all with the right view).
  - Many front videos passed but gave no gait cycle, mostly walking towards the camera. Only 5 hemiparetic and 16 TD children had a front step-time asymmetry.

| Question | Result | Rule | Outcome |
|---|---|---|---|
| 1. Group separation, front step-time asymmetry | AUC **0.625** (5 CP vs 16 TD; medians 1.15 vs 1.06) | ≥ 0.70 | **fails** |
| (ceiling) IMU stance-% asymmetry, same children | AUC 0.58 | — | the groups are not well separated by the reference either |
| 2. Agreement with IMU, signed stance asymmetry | front ρ = −0.04 (61 walks); sagittal ρ = 0.12 (41 walks) | ρ ≥ 0.5 | **fails** in both views |
| 3. Longer-stance side, hemiparetic walks | front 47 % (30 walks); sagittal 56 % (16 walks) | reported | about chance |
| 4. Change between sessions | 2 of 4 children in the same direction as the IMU | descriptive | — |

- **Reading**:
  - Question 1 fails, but the IMU ceiling (0.58) shows these hemiparetic children are only mildly asymmetric in stance, so question 1 alone is weak evidence.
  - The clearer result is question 2: the engine's stance asymmetry does **not follow the IMU** walk by walk, in the front view or in the side view.
  - Few children had a value, so all numbers are uncertain.
- **What follows (as fixed above)**: the front-view step-time asymmetry alert is dropped. `BASELINE_ASYMMETRY_ALERT` stays off and the home asymmetry test is not run. The cadence baseline and the sudden-sway alert remain.

## Later check: was standing still the cause? (31 Oct 2026)

Asked by the owner after `docs/front-standing-protocol.md`. Scored again from the cached front poses (`training/evaluation/livegait_rescore.py`), same questions and rules. These data had been seen, so this is an explanation check, not a new test.

| | 29 Oct | + pixel floor | + pixel floor + standing fix |
|---|---:|---:|---:|
| Children with a value (hemiparetic / TD) | 5 / 16 | 8 / 23 | 9 / 23 |
| Q1 front AUC (rule ≥ 0.70) | 0.625 | 0.440 | 0.425 |
| Q2 front ρ (rule ≥ 0.5) | −0.04 (61 walks) | −0.00 (138) | −0.03 (139) |
| Q3 longer-stance side, hemiparetic walks | 47 % | 54 % | 52 % |

More children got a value, and asymmetry still does not separate the groups or follow the IMU. **Standing still does not explain the failure.** The decision stands: the front-view asymmetry alert stays dropped.

