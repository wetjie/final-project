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
