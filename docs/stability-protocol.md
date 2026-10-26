# Unsteady walking and fall detection: validation protocol (fixed 26 Oct 2026, before the data was opened)

Owner's request (26 Oct 2026): a single walk should raise an alert for clearly unsteady walking (large sideways sway) or a fall. Both are **awareness only**: they never diagnose, and no alert never means "steady" or "safe".

Data, approved by the owner on 26 Oct 2026, kept local in `training/data/` (git-ignored) and cited in `THIRD_PARTY_NOTICES.md`:

- **Toronto Older Adults Gait Archive** (Mehdizadeh et al. 2022, *Scientific Data*; figshare 10.6084/m9.figshare.c.5515953, **CC0**). 14 retirement-home residents aged 75–99, walking ~13 m towards and away from two phone cameras (1080p, 30 fps), with Berg Balance Scale (BBS), Tinetti POMA and TUG scores. Video and IMU are not synchronised.
- **CAUCAFall** (Eraso Guerrero et al. 2022, *Data in Brief* 45:108610; Mendeley 10.17632/7w7fccy7ky.4, **CC BY 4.0**). 10 adults in a home, each performing 5 simulated falls (forward, backward, left, right, sitting) and 5 activities (walk, hop, kneel, pick up an object, sit down), as frame images.

## 1. Sideways sway (front view only)

**Measure** (`trunk_sway`): in each usable front-view stretch, the horizontal image position of the hip midpoint, with the slow walking-path drift removed (high-pass 0.3 Hz), divided by the torso length of the same frame. Per stride (heel strike to heel strike of the same foot): peak-to-peak range. Reported value: median over strides, in torso lengths. A side view cannot see sideways motion (it points at the camera), so the side view reports it as unavailable.

**Reference for "healthy"**: GPJATK development walks (healthy adults, front view). The alert threshold is fixed here as the **99th percentile** of their per-walk values, before any older adult is looked at.

**Checks on Toronto** (run once, after the threshold is fixed):

1. Spearman correlation of per-person median sway with BBS and with POMA (balance + gait). Expected direction: more sway, lower score.
2. Share of people flagged among those with BBS ≥ 45 (clinical fall-risk cut-off, Berg et al. 1992) and among those with BBS < 45.

**Pass rule**: the sway alert is shipped (still labelled experimental) only if (a) |ρ| ≥ 0.5 with BBS, in the expected direction, and (b) at most 1 in 5 people with BBS ≥ 45 are flagged. Otherwise the measure is shown as information only, with no alert. With 14 people this is a feasibility check, not a validation, and every result says so.

## 2. Falls (any view)

**Detector** (per recording, from the pose frames): a fall is

- a fast drop: the hip midpoint moves down by at least 30 % of the person's standing height (nose to ankles, median of the first standing second) within 1.0 s, and
- then a lying or fallen posture: the trunk (shoulder midpoint to hip midpoint) is at least 60° from vertical, or the pose is lost within 0.5 s of the drop with the hips in the lower half of the standing height, and
- it lasts: the hips stay low for at least 1.0 s, or until the recording ends.

These numbers are engineering starting values. They may be changed **only on the development subjects** (odd subject numbers 1, 3, 5, 7, 9).

**Test**: the even subjects (2, 4, 6, 8, 10), run once with the frozen detector. Per clip: sensitivity = falls detected / fall clips; specificity = activity clips without an alert / activity clips. "Fall sitting" counts as a fall; "sit down", "kneel" and "pick up object" are the hard negatives.

**Pass rule**: the fall alert is shipped (experimental) if test sensitivity ≥ 0.90 and specificity ≥ 0.90. Otherwise it is not shipped.

**Known limits, stated wherever the result is quoted**: the falls are simulated by young adults onto mats, not real falls of older people; the camera only records while the PIR and the motion rule keep it on, so a fall right after the recording stops is missed; MediaPipe often loses people lying on the floor.

## Steps run

- 26 Oct 2026, before any older-adult data was opened: **sway threshold fixed at 0.232 torso lengths**, the 99th percentile of 86 GPJATK development front walks (16 healthy adults; median 0.089, i.e. about 4–5 cm of sideways hip movement per stride; towards median 0.083, away 0.093). Values: `training/evaluation/results/sway_reference_dev.json` (git-ignored).

- 26 Oct 2026, **Toronto checks, run once** (`training/evaluation/toronto_check.py`, results in `results/toronto_check.json`, git-ignored). All 14 "bottom" videos passed the quality checks as front view, with 12–37 gait cycles each.
  - **Sway: does NOT pass.** Spearman ρ with BBS = −0.11 (p = 0.70; needed ≤ −0.5); with POMA −0.47 (p = 0.09). Flagged: 0 of 8 people with BBS ≥ 45, 1 of 6 with BBS < 45 (the 99-year-old, POMA 19, the lowest score). By the pass rule, sway is shown as information only and raises **no alert**.
  - **Front-view cadence on older adults: passes the pre-set rule** (accuracy 0.835, coverage 11/11), but every person was higher than the Xsens value (+3 to +28 steps/min, MAE 15.4). Looking at why, **after** the result: the reference cadence averaged every gap between consecutive steps over the whole 60 s, including the U-turns and pauses at the ends of the room, which the engine leaves out. Counting only straight-walking steps (pelvis heading changing < 30°/s, speed > 0.3 m/s, steps 0.3–1.0 s) gives accuracy **0.913** (median step time: 0.918). This reference change was made after seeing the result and is reported as such; the pre-set result stays 0.835. Even with it, 4 of 11 people are still 12–20 % too high (e.g. the 99-year-old: 100 vs 84 steps/min): the front detector over-counts steps for some slow, short-stepping older walkers. This is an open problem; the investigation (26 Oct) is in `docs/accuracy-protocol.md` "Changes".

- 26 Oct 2026, **CAUCAFall** (`training/evaluation/fall_check.py`; results `results/fall_dev.json`, `fall_test.json`, git-ignored). The files are 20 fps, 720×480 (the article says 23 fps, 1080×960; the files are used as they are).
  - **Development (odd subjects)**: the first detector (hip drop + trunk ≥ 60°) gave sensitivity 0.52 / specificity 0.72; it missed every backward fall, because a person falling towards or away from the camera keeps a trunk that looks upright. A hip-drop + body-height version gave 0.44 / 0.80. Per-clip features showed two postures that separate falls from the activities: **lying across the picture** (body width / height ≥ 1.3 for a whole second; activities ≤ 1.11) and **lying towards the camera** (head lower than the hips by ≥ 0.52 standing heights for a whole second; activities ≥ −0.50). With these: 0.80 / 1.00; dropping an "upright first" condition (it only lost falls whose first poses were already wrong): **0.84 / 1.00**. Frozen.
  - **Test (even subjects), run once: sensitivity 0.72 (18/25), specificity 0.88 (22/25). Does NOT pass** (needs ≥ 0.90 / ≥ 0.90). By the pass rule the fall alert is **not shipped**. Misses: 3 falls had a pose in 0–18 % of frames (subject 6 was filmed in darkness, 0 lux; subject 8 also lost); 4 more were backward, right or sitting falls that never reached either posture. False alarms: kneeling (twice) and picking up an object, at −0.53 and 1.30, just past the thresholds.

## Changes to this protocol

- 26 Oct 2026, before any Toronto pose or result was looked at (only the participant table): the **"bottom" camera** (about 111 cm, eye level) is used, because it is closest to the planned corridor camera; "top" (205 cm, tilted down) is not used. The videos are about 70 s long, so the engine's 60 s cap is raised for this check only. BBS split: 6 people below 45, 8 at or above.
- 26 Oct 2026, same time, before any result: an extra **front-view check on older adults**. For the 11 Toronto participants with usable Xsens data, the engine's cadence from the whole "bottom" video is compared with the Xsens cadence of the same session (Zeni events on the Xsens foot and toe positions, the method of `training/evaluation/reference.py`). The two are not synchronised, so this compares per-person means, not single steps. Pass: mean accuracy ≥ 0.80 and coverage ≥ 0.80, as in `docs/accuracy-protocol.md`.

