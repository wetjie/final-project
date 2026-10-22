# Model card: gait_rf_v1 (Random Forest, Milestone 4)

**Intended use: abnormal-gait awareness only.** The model answers one question: does a walk's *timing* look more like that of people in the subacute phase after a stroke than like that of able-bodied adults? It does **not** diagnose, predict or rule out a stroke. A walk without a flag is `no_flag_raised`, never "normal". The score is a model score, not a probability of disease.

Protocol, fixed before the data was opened: `docs/m4-protocol.md`. Full numbers: `gait_rf_v1_evaluation.json`. Machine-readable card: `gait_rf_v1.card.json`.

## Data

Van Criekinge et al. 2023, *Scientific Data* 10:852 ([doi:10.1038/s41597-023-02767-y](https://doi.org/10.1038/s41597-023-02767-y)). The data files are CC0; the article is CC BY 4.0.

- **Participants used: 186.** That is 138 able-bodied adults aged 21–86 and 48 people **14–139 days after a first stroke**. Two stroke files had no usable gait events.
- **Recording:** Vicon motion capture, barefoot, self-selected speed, 12 m walkway. Gait events were set in Vicon Nexus from markers and force plates.
- **Unit:** one row per participant, with all clean strides pooled. The median is 12 strides for able-bodied participants and 14.5 for the stroke group.

## Features

These are only the timing measures the camera engine produces, with the same definitions:

1. cadence
2. stride time
3. step time
4. stance % on the higher side
5. stance % on the lower side
6. swing-time symmetry ratio
7. stance-time symmetry ratio
8. stride-time CV

Stance % is taken as higher and lower side, so the model does not depend on left/right labels. Age, sex, height and distances are **not** used.

## Model

The model is a scikit-learn 1.5.2 `RandomForestClassifier`:
- 500 trees, `min_samples_leaf=3`, balanced class weights.
- Decision threshold 0.36, chosen by Youden's J on 5-fold cross-validation of the development set.

## Results

The participant split was 80 % development and 20 % test. The test set was run **once**.

| Check | AUC | Sensitivity | Specificity | Balanced accuracy |
| --- | --- | --- | --- | --- |
| Development, 5-fold CV (148 people) | 0.94 | 0.92 | 0.96 | 0.94 |
| **Test** (38 people, 10 stroke) | **0.95** (0.83–1.00) | **0.90** (0.67–1.00) | **0.93** (0.82–1.00) | **0.91** (0.79–1.00) |
| Test, able-bodied aged ≥ 50 only (27) | 0.95 | 0.90 | 0.88 | 0.89 |
| Test + **front-view camera errors** (200 runs) | 0.93 | 0.89 | 0.80 | 0.84 (5th percentile 0.78) |
| Test + **side-view camera errors** (200 runs) | 0.93 | 0.90 | 0.87 | 0.88 (5th percentile 0.84) |

The values in brackets are bootstrap 95 % confidence intervals.

Test confusion matrix: 9 of 10 stroke participants were flagged, and 2 of 28 able-bodied participants were flagged wrongly.

The camera-error rows add, at random, the engine's real errors (camera minus mocap) measured on the GPJATK test walks: `docs/accuracy-protocol.md`.

**Protocol rule:** test balanced accuracy ≥ 0.80, with the age-matched and camera-noise checks ≥ 0.70. **This model passes.** The backend therefore uses it, with method `random_forest`.

## What the model actually relies on

Permutation importance on the test set:

| Feature | Importance |
| --- | --- |
| cadence | 0.025 |
| stride time | 0.024 |
| step time | 0.024 |
| stance % (higher side) | 0.010 |
| stance % (lower side) | 0.006 |
| symmetry ratios and CV | 0.000 |

So in practice the model is close to a **slow-walking detector**. That matters for how it should be read:

- Older adults who walk slowly but are healthy will sometimes be flagged. Four of the 28 test participants were 80 or older, and the age-matched specificity was 0.88.
- The symmetry features, which are more specific to stroke, add nothing measurable on this data.

## Limits

- **Wrong target population.** The model was trained on subacute stroke patients in rehabilitation, not on older adults living alone, and it saw no gait from *before* a stroke. It cannot warn of a stroke; it can only notice a gait pattern resembling post-stroke gait.
- **Motion capture versus camera.** Training used clean mocap events pooled over about 12–15 strides per person. Camera walks are noisier and shorter, so the backend assesses a walk only when it has **at least 10 strides**. Shorter walks get `not_assessed` and are left to later pooled assessment.
- **Small test set.** With 38 people the confidence intervals are wide; sensitivity could be as low as about 0.67.
- **Very slow walkers are not assessed.** The engine withholds steps longer than 1 s (cadence below 60), so the slowest and most affected walkers are never assessed.
- **One dataset.** Single centre, barefoot, one walkway, and no external validation.
