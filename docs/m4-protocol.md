# Milestone 4: Random Forest protocol (fixed 23 Oct 2026, before the data was opened)

## What the model is for, and what it is not

The model gives a **gait-pattern flag**: does a walk's *timing* pattern resemble that of people in the subacute phase after a stroke, more than that of able-bodied adults? It is part of abnormal-gait **awareness**. It does **not** diagnose, predict or rule out a stroke. A walk without a flag is `no_flag_raised`, never "normal". The score is a model score, not a probability of disease.

## Data

Van Criekinge et al. 2023, *Scientific Data* 10:852 ([doi:10.1038/s41597-023-02767-y](https://doi.org/10.1038/s41597-023-02767-y)). The figshare files are CC0; the article is CC BY 4.0 and is cited.

- **Able-bodied group**: 138 adults, aged 21–86 (mean 51).
- **Stroke group**: 50 people **14–139 days after a first stroke** (subacute, in rehabilitation). Mean age 64, FAC 2–5. Some walked with a physiotherapist alongside.
- **Recording**: barefoot, self-selected speed, 12 m walkway, Vicon motion capture. Gait events were set in Vicon Nexus from markers and force plates.

The data stays in `training/data/` (git-ignored).

## Unit and labels

- **One row per participant.** All clean strides from all of that person's trials are pooled, just as the backend pools a day of walks.
- **Label**: `stroke` (1) or `able_bodied` (0), as given by the dataset.

## Features: only what the camera engine outputs

These are the same definitions as `gait_engine`:
- cadence, stride time, step time;
- stance % as **higher side / lower side**. The camera does not reliably know left from right, and the affected side is unknown, so the model must not depend on labels;
- swing-time and stance-time symmetry ratios (larger / smaller, Patterson et al. 2010);
- stride-time CV.

Excluded: step length, speed and width (a single camera can only estimate them), and age, sex and height. Age is used only for the analysis below, never as a feature.

## Split

- Participants are split once, stratified by group, with fixed seed 20261023.
- **80 % development**: 5-fold stratified cross-validation, used to choose hyperparameters and the decision threshold.
- **20 % test**: run **once**, with the final model.

## Reported, whatever the result

On the test set, with bootstrap 95 % confidence intervals:
- AUC;
- sensitivity, specificity, balanced accuracy;
- the confusion matrix.

Three further analyses:
1. **Age-matched check**: the same test restricted to able-bodied participants aged ≥ 50, so the result is not simply "older vs younger".
2. **Camera-noise check**: test features with noise added at the size of the camera's errors measured in `docs/accuracy-protocol.md`, front and side separately. This shows what to expect when the input comes from the camera rather than motion capture.
3. **Feature importances**: permutation importance on the test set.

## Pass rule

No accuracy target is set in advance for this milestone. The model is used in the backend only if its test balanced accuracy is ≥ 0.80 **and** the age-matched and camera-noise results do not drop below 0.70. Otherwise the assessment stays `experimental_rules`, and the result is reported as it is.

## Known limits (stated in the model card)

- Subacute stroke is not the system's real target: older adults living alone, many of whom will never have a stroke. Gait after a stroke is not the gait that comes before one.
- Motion-capture features are cleaner than camera features. The camera-noise check estimates this gap, but it does not remove it.
- The data comes from a single centre, a single walkway speed and bare feet.

## Changes to this protocol



- 23 Oct 2026, before the test run: TVC29 and TVC33 have no usable gait events in their C3D files, so 186 participants are used (138 able-bodied, 48 stroke). The plausibility limits used here are stride 0.4–2.5 s, stance 35–85 % and step 0.2–1.5 s. They are wider than the engine's (stance up to 80 %, step up to 1.0 s) so that very slow stroke walking is kept. The model card states that the engine withholds values for such walkers.
- 23 Oct 2026, before the test run: the camera-noise check adds the engine's real per-walk errors (camera minus mocap) from the GPJATK test walks, drawn at random, instead of Gaussian noise. For the symmetry ratios and the CV, the reference values come from the mocap events of the same walks.
