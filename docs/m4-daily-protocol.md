# Daily pooled gait assessment (fixed 25 Oct 2026, before implementation)

Extends `docs/m4-v2-protocol.md` and `docs/m8-protocol.md`. The model itself (`gait_rf_v2`, `gait_rf_v2_noage`) does not change: same file, features, threshold and explanations. What changes is **which strides it is applied to**, and **which assessment can raise an alert**.

## Why

- The model needs at least 10 strides (`min_cycles` in its card). A walk past the corridor camera has about 2–6, so in practice every walk is `not_assessed` and `gait_pattern_flag` can never fire.
- The model was trained (Van Criekinge, Schreiber) and externally tested (Voisard) on features **pooled over all of a person's short walkway trials**. So pooling a day's short walks is the setting it was built for, while one short walk on its own is not.
- A sensitivity analysis on Voisard (`training/m4/experiment_walk_length.py`, `training/reports/walk_length_voisard.json`) used the frozen v2 model, real front-view camera errors and walks cut to 5 strides:

  | Applied to | Balanced accuracy | Healthy people flagged at least once over ~7 short walks |
  | --- | --- | --- |
  | each short walk on its own | 0.832 | **34 %** |
  | the whole set of short walks, pooled once | 0.834 (published external result) | **12 %** |

  **Correction (28 Oct 2026)**: the 12 % row pools *all* of a person's walks once (about a whole session). The rule actually used, a day of short walks assessed once it reaches ≥ 10 strides (`short_pooled`, k = 10), gives **22 %** healthy people flagged at least once with front-view camera errors: 15.5 % at k = 20, 12.3 % without camera errors. The comparison like for like is therefore 34 % → 22 %, not 34 % → 12 %.

  Scoring every walk gives a healthy person many chances to be flagged, so on a typical day a third of healthy people would get an alert. Pooling the day into one assessment keeps the false-alert rate near the model's tested level.
- **Honesty note**: Voisard was the external test and had been used once (23 Oct). This analysis reused it and **was seen before this protocol was written**. It is reported as a sensitivity analysis, not as an independent test.

## Rules

1. **Unit**: one person, one local day (`LOCAL_TIMEZONE`), one view (side or front). Real and simulated recordings are never pooled together. This is the same split as the personal baseline.
2. **Input**: the strides the engine kept (`gait_strides`) from that day's walks that finished and passed the quality checks.
3. **Features**: the training definitions (`training/m4/features.py`, `participant_features`), rebuilt from the strides:
   - heel strikes = stride starts and ends; toe offs = start + stance % × duration (when known);
   - a step is counted only from a heel strike to the next heel strike of the other foot **inside the same stride**, so no step spans a stride the engine dropped;
   - stride limits 0.4–2.5 s, steps 0.2–1.5 s, stance 35–85 %, as in training (`MIN_STRIDE_S`, `MAX_STANCE`).

   A test must show that this gives the same features as `participant_features` on the same events (rule check 1 below).
4. **Minimum**: at least `min_cycles` (10) pooled strides, both feet with a known stance, and every model feature present. Otherwise the day is `not_assessed`, and the reason is given.
5. **Model**: v2 when the person's age is known, v2-noage otherwise; same threshold, same wording and explanations.
6. **Today so far (provisional)**: computed when asked, from the walks so far. Shown in the app as "so far today". It is **never stored as final and never alerts**.
7. **Final day assessment**: computed **once**, after the local day has ended, by the sweep, and stored. Re-running it gives the same result (idempotent).
8. **Alerts**:
   - `gait_pattern_flag` now comes **only from a final day assessment** that is flagged: once per person, view and day, sent the morning after.
   - `gait_pattern_flag_repeated` counts days with a flagged final assessment (still ≥ 2 days in 7).
   - A single walk's own assessment (walks of ≥ 10 strides) is still shown on that walk but **no longer sends an alert**; otherwise long walks would add extra chances of a false flag.
   - `gait_change` (cadence against the personal baseline) and `device_offline` are unchanged.
9. **Wording**: as before. A flag is "the day's walking-timing pattern looks more like…", never a diagnosis; no flag is `no_flag_raised`, never "normal". Simulated days are marked `[Simulated]`.

## Checks before it is used

1. **Equivalence**: on synthetic event sequences, and on Voisard events turned into stride records, features from the stride path equal `participant_features` (to 1e-9). This includes a dropped stride, so a missing stride must not create a long step.
2. **Rules** (backend tests):
   - fewer than 10 strides → `not_assessed`;
   - views and real/simulated kept apart;
   - provisional never alerts;
   - final computed once and idempotent;
   - the flag alert comes from the final day only, once per day;
   - the repeated rule counts final days;
   - walk-level flags no longer alert.
3. **Live**: short walks sent through the mock camera on one day, then the final run, through the real engine and model. Whatever comes out is reported.

## Known limits

- The expected accuracy comes from the sensitivity analysis above: lab or clinic walks, IMU events plus GPJATK camera errors. It is not measured on older adults at home, on the ESP32 at about 11 fps, or before a stroke.
- Pooled walks of one day can differ in speed. Their stride-time CV then includes between-walk differences, while the training trials were also separate walks, so this matches training rather than a single long walk.
- A flag reaches the family the next morning, not right after the walk. Emergencies are covered by the FAST advice (999), which the system does not detect.
- Front-view stance % is coarse (`docs/accuracy-protocol.md`), and the model uses it.

## Changes to this protocol

- 25 Oct 2026, while implementing: the stance limit is 35–85 % (as in `training/m4/features.py`), not 35–80 % as first written.
- 25 Oct 2026, a finding while implementing, not a change to the rules: SQLite does not enforce `ON DELETE CASCADE` here, so deleting a person had left their notifications behind. Day assessments and notifications are now removed through the ORM, and a test checks it.

## Results (25 Oct 2026)

**Check 1, equivalence**
- Synthetic walks: features from stride records equal `participant_features` to 1e-9. Covered: one walk, five 2-stride walks pooled, and slow asymmetric walking. A dropped stride creates no long step. `gait_engine/tests/test_pooled.py`, 7 tests.
- Voisard events, all passes per person: **116 of 122 people identical**. The other 6 each had a stride outside the training limits, which is the intended difference, and differ by at most 0.8 % (median 0.5 %). `training/m4/check_pooled_equivalence.py`.

**Check 2, rules**: 8 backend tests in `backend/tests/test_day_assessment.py`, plus the alert tests rewritten for final days. One of the 8 uses the real installed v2 model on a pooled day. Totals: backend 93/93, gait engine 128/128.

**Check 3, live** (dev database, real engine and model, simulated walks only):

| Day | Walks | Strides | Final result |
| --- | --- | --- | --- |
| 23 Oct, side | 2 | 10 | `no_flag_raised`, score 0.138 |
| 24 Oct, side | 3 | 16 | **`flagged`**, score 0.203 (threshold 0.185): one `gait_pattern_flag` |
| 23 Oct front / 22 Oct front (real ESP32) | 1 each | 0 | `not_assessed`: the engine withheld these walks' timing, so they add no strides |
| 25 Oct "so far" | 2 | 10 | "flagged so far", score 0.286. **No alert was sent.** |

- The flags above are **false flags**. The walks are young healthy GPJATK participants replayed through the mock camera, but the test profile's age is 78, so they were judged against 78-year-old norms. This is the expected risk when the age is wrong, and it shows why one final check per day matters.
- Finalizing a second time created nothing new.

## First real walks (28 Oct 2026)

**Data.** The owner's 10 living-room webcam walks, filmed 25 Oct 2026 between 01:22 and 01:26 (Windows Camera, 15 fps). They were uploaded to the local dev backend with their filming time. This uses the upload API's new optional `captured_at` field. The profile is a new test person with no age, so the model without age (`gait_rf_v2_noage`) was used. The finalize sweep then judged the day.

**Pipeline.**
- All 10 walks passed quality: 7 front view (36 strides) and 3 side view (23 strides).
- The 25 Oct day was finalized for each view. One flag alert per view was created (push `not_configured`, so nothing was sent).

**Result: both views flagged.**

| View | Walks | Strides | Model score | Model threshold |
| --- | --- | --- | --- | --- |
| Front | 7 | 36 | 0.49 | 0.29 |
| Side | 3 | 23 | 0.37 | 0.29 |

- Front-view reasons: stance-time asymmetry 1.12, stride variability 9.9 %.
- Side-view reasons: stance-time asymmetry 1.14, step-time asymmetry 1.13, stride variability 14.5 %.
- The healthy-adult typical values are 1.01, 1.02 and 2.1 %.
- The owner has no known gait problem, so these are **false flags**.

**What the strides show.**
- Side-view strides ran from 0.79 to 1.51 s around a median of 1.25 s.
- Front-view strides ran from 1.07 to 1.53 s.
- The 15 fps frame step alone would add only about 2 % variability. The rest comes from the setting: short living-room passes with starts, stops and turns, plus event-detection errors (the 0.79 and 0.86 s side strides).
- The model was trained on steady walkway walking, so this variability looks abnormal to it.

**Meaning.** Home walking is far more variable than the training data. The walk-level and pooled specificity estimates from Voisard and the lab data do not carry over to a living room. Nothing was changed. Possible remedies need their own protocol and re-validation, because they change the features the model sees:
- keep only steady strides (for example, drop each pass's first and last stride);
- record longer straight corridor walks (the 45 s firmware plan).

## Steady strides at home: protocol (fixed 28 Oct 2026, before any of it was run)

**Problem** (section above): home walks contain starts, stops, turns and wrong events. That inflates stride variability and asymmetry, so a healthy person's day was flagged. The model and its training are **not changed**. Only the strides that go into a day's features are filtered, so that home walks look more like the steady walkway passes the model was trained on.

**Candidate filters** (applied per walk, before pooling; `gait_engine/pooled.py`, off by default):
- **T, trim ends**: drop each foot's first and last stride of the walk (gait starting and stopping). A foot with fewer than 3 strides in that walk keeps none.
- **M, median band**: drop strides whose duration differs from the walk's median stride by more than *m*. *m* is not chosen by hand. It is the 99th percentile of |stride / walk median − 1| over the **healthy** Van Criekinge training walks (the model's own training data). It is computed once and frozen before step E1.
- **TM**: both.

**E1, sensitivity analysis on Voisard** (used before, so not an independent test). `training/m4/experiment_walk_length.py`, mode `short_pooled`, k = 10, with GPJATK front-view camera errors. For no filter, T, M and TM, report:
- stroke_any_flag (now 0.816);
- healthy_any_flag (now 0.123);
- the share of people still assessed.

A filter is **acceptable** if stroke_any_flag falls by at most 0.05, healthy_any_flag does not rise, and coverage stays ≥ 0.90 of the no-filter coverage.

**Choice**: among acceptable filters, the one with the lowest healthy_any_flag. Ties: higher stroke_any_flag, then the simpler one (T or M before TM). If none is acceptable, nothing changes and the attempt ends.

**E2, development (already seen)**: the owner's 25 Oct living-room day is re-run with the chosen filter. It is reported, but it does not choose.

**E3, home test** (new recordings, made only after the filter is frozen; computer camera or ESP32, uploaded with their filming time):
- healthy adults at home on at least 3 different days (the owner, and any family member who agrees);
- each final day and view counts once;
- at least 6 view-days.

**Pass rule**: at most 1 in 6 healthy view-days flagged (specificity ≥ 0.83), with at least 80 % of view-days assessed. If it passes, the filter is switched on (`docs/milestones.md` records it). If it fails, it stays off, and home specificity is reported as the known limit.

**Known limits**: no stroke survivors at home, so home sensitivity is not measured. E1 is the only check that the filter does not hide real asymmetry or variability.

### Results (28 Oct 2026)

- **m frozen at 0.0814**: the 99th percentile of 1,685 healthy Van Criekinge strides (`training/reports/steady_band.json`).
- **E1** (`training/m4/experiment_steady.py e1` → `training/reports/steady_e1_voisard.json`). 438 Voisard days, with front-view camera errors:

  | Filter | Days assessed | People assessed | Stroke flagged ≥ once | Healthy flagged ≥ once |
  | --- | --- | --- | --- | --- |
  | none | 438 | 1.00 | 0.839 | 0.226 |
  | T | 0 | 0.00 | – | – |
  | M | 131 | 0.60 | 0.373 | 0.050 |
  | TM | 0 | 0.00 | – | – |

  Without camera errors, none gives 0.816 / 0.123. This reproduces `walk_length_voisard.json`, so the new path is the same as before.

- **No filter is acceptable. By the rule the attempt ends: nothing is switched on, and E2 and E3 are not run.**
  - T removes almost everything from 5-stride walks (2–3 strides per foot, so 0–1 are kept), and no day reaches 10 strides.
  - M keeps healthy days quiet, but it also removes most of what separates stroke survivors (0.84 → 0.37) and leaves 40 % of people unassessed. It hides the very variability the model looks for.
- **Conclusion**: with walks this short, the false flags at home cannot be filtered away without losing the signal. What remains open is longer, straighter walks (the 45 s corridor recordings) and data from real homes. Until then, the home false-flag rate is a stated limit: the 25 Oct living-room day was flagged on both views.
