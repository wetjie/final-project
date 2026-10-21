# Accuracy evaluation protocol (fixed 21 Oct 2026, before any results were seen)

Goal set by the owner: **accuracy of at least 80 %**. This file fixes what that means and how it is measured *before* looking at results, so the target cannot be moved afterwards. Any later change to this protocol is listed at the bottom with its date and reason.

## Reference data

- **GPJATK dataset** ([Kwolek et al. 2019](https://doi.org/10.1007/s11042-019-07945-y), Zenodo record 15130800). It has four calibrated, synchronised RGB cameras (960×540, 25 fps) and Vicon motion capture (100 Hz), with 166 sequences from 32 people.
- **Licence**: CC BY-NC-ND 4.0 and the GPJATK Release Agreement, which the owner accepted on 21 Oct 2026. Scientific use only. No redistribution: the data stays in `training/data/gpjatk/` (git-ignored). No frames are committed or published. Any report using it must cite Kwolek et al. 2019.
- **Reference gait events** come from the mocap markers, not from video. The method is chosen before seeing results:
  - Heel strike and toe off use the coordinate method of [Zeni et al. 2008](https://doi.org/10.1016/j.gaitpost.2007.07.007), which was developed and validated on marker data against force plates. It takes the heel and toe markers relative to the sacrum/pelvis centre, along the walking direction (from the pelvis velocity).
  - A sequence is dropped from the reference only by automatic rules: markers missing for more than 10 % of the walk, or reference events that do not alternate left/right.
- **Reference distances**: stride length, step width and speed come straight from the marker positions, in millimetres.

## Which video counts as which view

For each sequence and camera, the view is decided by the angle between the walking direction (from the mocap pelvis, horizontal) and the horizontal direction from the person to the camera:

| Angle | View |
| --- | --- |
| ≤ 30° | **front**: walking towards the camera |
| ≥ 150° | **front**: walking away from the camera |
| 60–120° | **side** |
| anything else | **oblique**: reported, but not part of the pass/fail |

## Split, fixed in advance

People are split by ID: **odd IDs are the development set**, used for iterating; **even IDs are the test set**. The test set is run **once**, at the end, with the final code, and its result is reported whatever it is. If the code is changed after the test run, that is reported, and the test result counts as optimistic.

## What is scored

The engine runs with its **production settings**. Each metric is scored per walk (one sequence × one camera):

- **Accuracy** A = max(0, 1 − |engine − reference| / reference).
- **Coverage**: how many of the evaluable walks the engine publishes a value for. A withheld value never counts as accurate.
- **Also reported**: mean absolute error in the metric's own unit, the share of walks within ±10 %, and Bland–Altman bias and limits of agreement.
- **Event level**: F1 for heel strikes and toe offs, where a detection counts as a match if it is within ±2 frames (80 ms at 25 fps) of a reference event.

Metrics scored: cadence, stride time, step time, and stance % for the left and right leg. Distance estimates (stride length, speed, step width) are scored the same way but reported apart, because they are labelled `estimated`. They use each person's height from `ActorsData.txt` and the field of view from the camera calibration.

Symmetry ratios and stride-time CV need many strides; a lab walk of a few strides cannot give a meaningful reference for them. They are reported as **not evaluable** rather than scored.

## Pass criteria (strict)

A view (front, side) passes when, **on the test set**, every published temporal metric has:

1. mean accuracy **≥ 80 %**, and
2. coverage **≥ 80 %** of evaluable walks.

The event-level F1 target is ≥ 0.80. It is reported, but it is not a separate pass condition.

Passing would show agreement with mocap on healthy adults in a lab at 25 fps. It says nothing about older adults, stroke, the owner's corridor, or the ESP32 at about 20 fps. That limit is stated wherever the result is quoted.

As a stress test, the test set is also run with the video reduced to 20 fps, matching the ESP32. That result is reported, but it does not decide pass or fail.

## Changes to this protocol

- 22 Oct 2026, before any result was computed: the view angle is now defined against the direction from the person to the camera. The first wording used the optical axis, which reverses "towards" and "away". The thresholds are unchanged.
- 22 Oct 2026, before any result was computed: `ActorsData.txt` gives heights for only 20 of the 32 people. Distance estimates are therefore scored only for those 20. Heights are never estimated from the mocap, because the app would not have that either.
- 22 Oct 2026, a bug fix found by checking the reference on dev data before any engine result was scored: the walking direction is now taken from the pelvis path low-passed at 0.5 Hz. The per-frame pelvis velocity sways about ±8° within each step, which made the reference step width about 0.03 m when the heel markers were 0.08–0.11 m apart.
- 22 Oct 2026, implementation fix: the reference checks (missing markers, left/right alternation) now apply only inside the video window, not to the 1 s filter padding around it. Before this, 60 dev walks were dropped, mostly for stray events while the person stood still outside the video. This was found after the first dev scores, and it changes only which walks are evaluable, not how they are scored.
