# Evidence behind every gait formula (checked 19 Oct 2026)

Each formula in the gait engine is checked against a source that was opened and read: a paper, a guideline, or library documentation. Nothing here is cited from memory. Status:

- ✅ **supported**: the formula or method matches a published definition or validated method.
- ⚠️ **partly supported**: the method is published, but our setting differs (view, frame rate, population) or a parameter is a convention.
- ❌ **no evidence found**: an engineering default. It is labelled as such and needs validation, or a change.

## 1. Definitions and formulas

| Item | Our formula | Status | Source (opened) |
| --- | --- | --- | --- |
| Stride / gait cycle | Heel strike → next heel strike of the **same** foot | ✅ | [Beauchet et al. 2017](https://doi.org/10.3389/fnhum.2017.00353): stride time = "time elapsed from the first contact of two consecutive footsteps of the same foot" |
| Stride time | Mean cycle duration | ✅ | Beauchet et al. 2017 (same definition, averaged) |
| Cadence | 120 / mean stride time (steps/min, 2 steps per stride) | ✅ | Follows from the stride definition (2 steps per stride); it is also how [myogait](https://github.com/IDMDataHub/myogait) computes it (`analysis.py`). Cadence is reported in steps/min in all the validation studies below. |
| Step time | Mean interval between alternating left/right heel strikes | ✅ | Standard alternating-contact definition, as used by myogait's `_ordered_heel_strikes` and by [Stenum et al. 2024](https://journals.plos.org/digitalhealth/article?id=10.1371/journal.pdig.0000467) |
| Stance % | (toe-off − heel strike) / cycle duration × 100 | ✅ | Beauchet et al. 2017: stance time = initial to last contact of the same foot |
| Plausible stance 35–80 %, cycle 0.4–2.5 s | Cycles outside are dropped | ⚠️ | myogait's built-in bounds (code comment: implausible values "indicate event detection errors"); no paper cited for these exact numbers |
| Step-time asymmetry | Symmetry index \|L − R\| / ((L + R)/2) × 100 | ⚠️ | The symmetry index is from Robinson, Herzog & Nigg 1987, *J Manipulative Physiol Ther* 10(4):172–176. The citation was confirmed through secondary sources; the full text was not opened. **But** for stroke, [Patterson et al. 2010](https://experts.mcmaster.ca/scholarly-works/1644239) (161 people post-stroke) recommends the **symmetry ratio** for **step length, swing time and stance time** as the standard. [Herzog et al. 1989](https://www.bisp-surf.de/Record/PU198910038039/Details) warns that the index inflates for small values. |
| Stride-time variability | CV = SD / mean × 100 of cycle durations | ✅ formula | Beauchet et al. 2017: CoV = (SD / mean) × 100. [Hausdorff 2005](https://pmc.ncbi.nlm.nih.gov/articles/PMC1185560/): variability may relate to falls more closely than mean values do. |
| Distances / speed | `estimated` only, and only when the person's height is given (see §7); otherwise `unavailable` | ⚠️ owner's decision | One uncalibrated camera has no metric scale of its own. Front-view step-length asymmetry correlated only r = 0.23 with motion capture ([Stenum et al. 2024](https://journals.plos.org/digitalhealth/article?id=10.1371/journal.pdig.0000467)). Never `measured`. |

## 2. How many strides are needed

| Our rule | Status | Evidence |
| --- | --- | --- |
| Any timing metric from **≥ 2 cycles** | ❌ | [Commandeur et al. 2024](https://pmc.ncbi.nlm.nih.gov/articles/PMC11645060/) (40 older adults, GAITRite, ICC > 0.80): **about 10 strides** needed for reliable **mean** cadence and stride time |
| Variability from **≥ 4 cycles** | ❌ | [Kroneberg et al. 2019](https://doi.org/10.3389/fnagi.2018.00435): stride-time CoV needs **about 15–20 strides** (20 healthy older adults, 19 PD, 18 essential tremor, 8 ataxia), and strides next to turns differ. Commandeur et al. 2024: **20–30 strides** for stride-time variability. |
| Results averaged over the walk, not step-to-step | ✅ | [Mehdizadeh et al. 2021](https://pmc.ncbi.nlm.nih.gov/articles/PMC8443117/): better agreement when averaged; step-to-step values not recommended for clinical decisions |

## 3. Gait-event detection

| Method | Status | Evidence |
| --- | --- | --- |
| Side view: Zeni (heel/toe relative to pelvis) via myogait | ✅ for marker data, ⚠️ for video | [Zeni et al. 2008, Gait & Posture 27(4)](https://pmc.ncbi.nlm.nih.gov/articles/PMC2384115): validated against force plates (healthy treadmill: 94% of events within 1 frame at 60 Hz; overground: 98% within 2 frames). Validated on **3D markers**, not 2D video. On our real-person clip, Zeni's cadence (75.5) agreed with an independent frequency estimate (74.3 ± 3.4), while 8 other methods did not (`gait-methods-review.md`). |
| 6 Hz low-pass on landmarks | ⚠️ convention | myogait's default (`detect_events(cutoff_freq=6.0)`). Winter's residual analysis (myogait `residual_analysis`) on our real-person clip gave 1.5–2 Hz, but that result is unreliable: at 30 fps the residual curve has no linear noise region, and 1.5 Hz would remove the step signal (~1.25 Hz). No source confirmed 6 Hz for walking video. |
| Front view: still-foot detector (`frontal.py`) | ⚠️ | Same principle as the Taati lab's hallway method: heel strike at **35% of peak ankle vertical velocity** ([`gait_features_from_pose` README](https://github.com/TaatiTeam/gait_features_from_pose), validated against a Zeno walkway by [Sabo et al. 2022](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC9252334/)). Our threshold (30% of the 90th-percentile foot speed) is our own choice, checked only on simulated walkers. |
| Front view: which metrics are trustworthy | ⚠️ | [Stenum et al. 2024](https://journals.plos.org/digitalhealth/article?id=10.1371/journal.pdig.0000467) (44 people post-stroke): front-view step-time error 0.05 s (side view 0.01 s); walking **towards** the camera is more precise. Mehdizadeh et al. 2021: cadence R ≈ 0.97–1.00; step time R ≈ 0.71 at eye level; **variability weak**. Front-view stance %, asymmetry and variability are not supported. |

## 4. Quality checks

| Threshold | Status | Evidence / note |
| --- | --- | --- |
| Frame rate ≥ 10 fps | ❌ | No study found below 30 fps. Validation studies used 30 Hz tablets and phones (Stenum 2024, Mehdizadeh 2021) or 60 Hz. **The ESP32-S3-CAM streams ~18–20 fps, which is below every validated setting.** |
| Duration ≥ 3 s | ❌ | Engineering default; see §2 (about 10 strides ≈ 10–14 s of walking) |
| Camera at eye level | ✅ | Mehdizadeh 2021: step time R ≈ 0.71 at eye level (111 cm) vs 0.31–0.48 at 205 cm |
| Side-view deviation ≤ 15° (hip width / femur length) | ⚠️ | Ratio and 15° are myogait's `detect_sagittal_alignment` defaults; no paper cited. We compute it in pixels. |
| Hip travel ≥ 0.5 body heights; front stretch ≥ 8 %/s size change, ≥ 1 s | ❌ | Engineering defaults, set on our clips |
| Darkness, pose coverage, leg visibility, multiple people, out-of-frame | ❌ | Engineering defaults; they protect pose quality and make no clinical claim |

## 5. Changes the evidence called for (all applied 19 Oct 2026)

| # | Change | Based on |
| --- | --- | --- |
| A | Asymmetry: replace the step-time symmetry index with **symmetry ratios of swing time and stance time** (side view). Not reported for the front view. | Patterson 2010; Stenum 2024 |
| B | Variability: require **≥ 20 strides** (stride-time CV) | Kroneberg 2019; Commandeur 2024 |
| C | Mean timing metrics: require **≥ 10 strides**. One corridor walk is usually shorter, so either combine several walks (e.g. per day, in the backend, Milestone 5) or label single-walk values "fewer than 10 strides: low reliability". | Commandeur 2024 |
| D | Frame rate: flag recordings under **30 fps** as "below validated frame rate"; test the ESP32 at its highest stable rate | Stenum 2024; Mehdizadeh 2021 |
| E | Front view: publish only cadence, step time and stride time | Stenum 2024; Mehdizadeh 2021 |
| F | Keep engineering defaults labelled as such in `config.py`; tune them on recordings from the installed camera | — |

### What was changed in the code

| # | Applied as | Where |
| --- | --- | --- |
| A | `step_time_asymmetry` removed. New `swing_time_symmetry_ratio` and `stance_time_symmetry_ratio` = larger side / smaller side (1.0 = symmetric), from myogait cycles with plausible stance. Larger/smaller is used because the affected side is unknown; Patterson et al. use paretic / non-paretic. Contract `ENGINE_SCHEMA_VERSION` 2 → 3. | `schemas.py`, `gait.py` (`phase_times`, `symmetry_ratio`) |
| B | `min_cycles_for_variability` 4 → **20** | `config.py` |
| C | Fewer than **10** cycles: values stay `measured`, but carry the note "fewer than 10 strides: low reliability (… Commandeur et al. 2024)", plus a warning. Combining walks to reach 10 is left to the backend (Milestone 5). | `gait.py`, `frontal.py` |
| D | Recordings under **30 fps** get the warning "below the 30 fps used in the validation studies" (not a failure) | `pipeline.measure_for_view` |
| E | Front view reports only cadence, stride time and step time. Stance %, symmetry ratios and variability are `unavailable` with the literature reason. | `frontal.py` (`FRONT_METRICS`, `FRONT_UNSUPPORTED`). **Superseded 21 Oct 2026 by §7** (owner's decision). |
| F | Every default in `config.py` is tagged `[evidence]`, `[library]` or `[engineering]` | `config.py` |

Counting note: our cycle count includes left and right cycles together, as GAITRite stride counts do. Commandeur et al. 2024 describe one 6.4 m mat pass as "~10 strides".

## 6. Front-view robustness rules (21 Oct 2026)

These rules were added after testing on the owner's two corridor videos of 21 Oct 2026.

| Rule | Status | Basis |
| --- | --- | --- |
| Both directions measured (`front_directions = "both"`), but **each stretch must pass its own two-method cross-check**, and results including walking away are labelled | ⚠️ owner's decision | [Stenum et al. 2024](https://journals.plos.org/digitalhealth/article?id=10.1371/journal.pdig.0000467): walking away is less precise. The owner chose to include it (21 Oct 2026) to get more walking per corridor pass. `front_directions = "towards"` restores the evidence-preferred setting. |
| Second, independent method: heel strikes at the peaks of the vertical distance between the ankles | ✅ method | The front-view event method of Stenum et al. 2024, re-implemented from the paper (their code is GPL-3.0 and was not used) |
| Publish only if both methods agree on cadence **within 10 %**, and stride time ≈ 2 × step time within 10 % | ⚠️ evidence-informed | Stenum et al. 2024: front-view step-time error ~0.05 s on ~0.5–0.6 s steps, i.e. ~10 %. The tolerance itself is our choice. |
| Front-view cadence = 60 / mean step time | ⚠️ | Equivalent to 120 / stride time, but a short pass has more steps than complete strides |
| Turns excluded: shoulder width / torso length below 60 % of its median, plus 0.5 s either side | ❌ engineering | Set on the owner's video A (~0.63 walking straight, 0.03–0.27 in turns) |
| A stretch with any implausible event is dropped; the other stretches are kept | ❌ engineering | Replaces "any implausible event withholds the whole recording" |
| A detected pose is a person only if mean leg visibility ≥ 0.5, it is no wider than tall, and (for a second person) at least half the main person's height and not a duplicate (IoU < 0.5); the person followed is the one closest to the previous frame's | ❌ engineering | A towel on a hook and a "ghost" pose during a turn were counted as people. The ghost was even followed as the main person, because the largest pose was chosen. |
| Frame-rate warning below 28.5 fps (30 fps − 5 %) | ⚠️ | Nominal 30 fps cameras report 29.6–30 fps; the validation studies used 30 Hz devices |
| One foot's still periods less than 0.2 s apart count as one stance (`front_min_swing_s`) | ⚠️ physiological reasoning | A swing phase takes ~0.35–0.45 s, longer in older adults, so a shorter gap can't be a step. Without this, walking away was over-counted ~1.5× (e.g. 142 vs 93 steps/min against the ankle-distance method); with it, the methods agree (86 vs 93). |

## 7. More metrics computed (21 Oct 2026, owner's decisions)

The owner asked for the metrics that were `unavailable` to be computed, and for the stance phase in both views. What was done, and what it rests on:

| Change | Status | Basis and limits |
| --- | --- | --- |
| Front view: stance % (L/R), swing- and stance-time symmetry ratios, stride-time CV are computed from the still-foot detector's own events | ⚠️ owner's decision, not validated | Same definitions as the side view (Beauchet 2017; Patterson 2010). Published front-view studies report only averaged temporal measures (Stenum et al. 2024; Mehdizadeh et al. 2021), so these carry the note "front-view value, not validated against a reference". |
| Stride-time CV from **≥ 4 cycles** (`min_cycles_variability_any`); fewer than 20 cycles is labelled | ⚠️ owner's decision | Kroneberg 2019 / Commandeur 2024 need 15–30 strides. Below 20 (`min_cycles_for_variability`) the note says so. Trends never pool CV. |
| Side view: stride length and walking speed `estimated` from the person's height | ⚠️ estimate | myogait 0.9.1 scales pixels with femur length = 0.245 × height ([Winter 2009](https://doi.org/10.1002/9780470549148), anthropometric table). Accuracy depends on the camera being perpendicular to the walk and the person staying at one distance. Step width is not visible from the side: `unavailable`. |
| Front view: step width `estimated` from the height | ⚠️ estimate | Sideways gap between the ankles at heel strike, converted with torso length = 0.288 × height (Winter 2009: shoulder–hip ≈ 0.818 − 0.530 of height). The focal length cancels, so only the height is needed. |
| Front view: walking speed and stride length `estimated` with a pinhole camera model | ⚠️ estimate | Distance to camera Z = f · torso_m / torso_px, with f = (image height / 2) / tan(vertical FOV / 2); speed = slope of Z over each kept straight stretch (weighted by duration); stride length = speed × stride time. Needs the height **and** the camera's vertical field of view, which must be entered (it is never guessed). Front-view distances are imprecise (Stenum et al. 2024). |

**Checks** (synthetic data, so they test the arithmetic, not accuracy on real people): a simulated front walker with known truth (1.00 m/s, stride 1.10 m, step width 0.22 m, stance 60 %) gave 1.003 m/s, 1.112 m, 0.221 m and 56.8 / 58.4 %. The side fixture with height 1.70 m gave stride 0.701 m and 0.441 m/s (speed ≈ stride length / stride time). Nothing here has been validated against a reference on real recordings.

## 8. Checked against motion capture (22 Oct 2026)

The engine was evaluated against the GPJATK motion-capture dataset (Kwolek et al. 2019), with the protocol fixed in advance and a held-out test set: `docs/accuracy-protocol.md`.

On the test set, cadence, stride time, step time and stance % all pass the owner's 80 % target, in both views:
- **Front view**: accuracy 0.86–0.98, coverage 0.85–0.90.
- **Side view**: accuracy 0.94–0.98, coverage 0.95–1.00.

Front step width fails (0.60) and is labelled so.

The methods behind this, and their sources:
- **Label-free cycles**: alternating heel strikes; steps outside median ± 3 MAD are dropped (Leys et al. 2013).
- **Front heel strikes** at the ankle-distance extrema (Stenum et al. 2024).
- **Autocorrelation cross-check**: the same idea as trunk-accelerometry step regularity (Moe-Nilssen & Helbostad 2004).
- **Bootstrap intervals**: Efron & Tibshirani 1993.

The front-view label (`FRONT_NOTE`) stays: these results are healthy adults in a lab, not the corridor or the ESP32.
