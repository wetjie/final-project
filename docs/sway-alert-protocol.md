# Sudden large sway: per-walk alert against the person's own walks (fixed 28 Oct 2026, before its data was recorded)

## Why

- **Owner's need** (28 Oct 2026): when the person suddenly sways a lot while walking, the family must be told straight away. The gait model's flag matters less.
- **Earlier result**: the sideways sway measure (`gait_engine/stability.py`, `trunk_sway`) failed its check on the Toronto older adults (`docs/stability-protocol.md` §1).
  - That check **compared different people**: did people who sway more have lower balance scores? It found ρ = −0.11 with BBS.
  - It never tested what is needed here: **is this walk far outside this person's own usual sway?** People differ a lot in their usual sway, which makes person-to-person comparison hard. A comparison with oneself avoids that.
- The front view, which the corridor camera has, sees sideways movement best.

## Measure

- `trunk_sway` per stride, unchanged: the peak-to-peak sideways range of the hip midpoint, high-passed at 0.3 Hz, in torso lengths, front view only.
- **Per-walk value: the second-highest stride range** (`peak_sway`), not the median. The median hides a sudden lurch of one or two strides. Using the second-highest means one wrong pose stride cannot alert on its own.
- A walk needs at least 4 measured strides; otherwise it gives no value.

## Rule (statistical process control, not a medical threshold)

- **Baseline**: this person's earlier front-view walks with a value, real or simulated kept apart; the most recent up to 60, at least 20. Below 20 walks, no alert.
- **Changed**: `peak_sway` > the baseline mean + 3 SD (Western Electric rule 1), **and** > the healthy floor.
  - The healthy floor is the 99th percentile of `peak_sway` over GPJATK development front walks (healthy adults).
  - It is computed **once**, before any test walk is scored, and frozen in `training/evaluation/results/sway_peak_reference_dev.json`.
  - The floor stops a person with very steady walking from being alerted for ordinary sway.
- **Alert**: one `sway_change` notification per person and view per day, sent as soon as the walk is analysed, not the next morning.
  - The message names the walk's sway and the person's usual range.
  - It suggests checking in, says it is not a diagnosis, and gives the FAST advice.
  - It is off by default (`SWAY_ALERT`), until this test passes.

## Test (the owner, at home, computer camera, front view)

**Set-up**: as `docs/home-baseline-protocol.md`, with the same recording rules:
- camera at one end of a straight path of at least 4 m;
- no chair in the picture;
- each recording is 3 round trips, uploaded through the gait viewer and kept.

A new test profile with no age is used.

**Normal walks**:
- at least 40 recordings over at least 5 different days, at most 10 a day, so that day-to-day differences are included;
- the first 20 build the baseline and are not scored;
- the remaining ones are the **false-alarm test**, each scored against the walks before it, as the system would.

**Sway walks** (only after the first 20 normal walks; on the same days, mixed with normal ones):
- at least 10 recordings, of 2 kinds, 5 each:
  - **weaving**: deliberately unsteady, swaying side to side along the whole path;
  - **lurch**: normal walking with one sudden large sideways stagger in the middle of the path.
- Safety: slow speed, a clear path beside a wall or furniture to hold, and stop at once if unsure.
- The owner notes in each recording's name or a log which recordings are sway walks. The scoring uses that log, not the system's output.

**Scoring**: a sway walk counts as detected if the system marks that walk as changed. Each sway walk is scored against the normal walks before it. The sway walks never enter the baseline in this test.

**Also reported**: every walk's `peak_sway` and the median sway, the baseline mean and SD, and walks the engine could not measure (counted against detection, reported apart for false alarms).

## Pass rule

- **False alarms**: at most 1 of the scored normal walks alerts (with 20 scored walks: specificity ≥ 0.95).
- **Detection**: at least 8 of the 10 sway walks alert (sensitivity ≥ 0.80). Weaving and lurch are reported apart.

If both pass, `SWAY_ALERT` is switched on as experimental. Otherwise it stays off, and the result is reported.

## Known limits

- **Simulated sway** by a healthy young adult is not real unsteadiness in an older person. A pass shows that clear sideways sway is noticed without false alarms for this person in this home.
- The front view sees **sideways** sway only. A forward stumble, or sway while walking across the picture, is not measured.
- The camera only records while someone passes. **This is not fall detection**: three fall detectors failed their checks (`docs/stability-protocol.md`).
- Computer camera at about 15–25 fps, not the ESP32.

## Steps run

- 28 Oct 2026, before any test walk:
  - **healthy floor frozen at 0.2177 torso lengths** (`training/evaluation/sway_peak_reference.py`).
    - The GPJATK walks are short, so only 17 of 90 development front walks reached the 4 strides needed for a `peak_sway`. The floor is therefore close to the highest of 17 values, a rough reference.
    - Median 0.080.
  - Engine: `GaitResult.sway` (schema 7).
  - Backend: `gait_analyses.sway_*` columns (migration `5a7e2c91d0b4`) and the `sway_change` rule in `check_session`, off by default (`SWAY_ALERT`). Tests: backend 110/110, engine 148/148.
  - Test profile: "Sway home test (owner, from 29 Oct)".
  - The app has no label for `sway_change` yet (the app is on hold); it shows the code.
- 29 Oct 2026, day 1 of the normal walks (14:38–14:46 local, computer camera at 15–23 fps):
  - 15 recordings uploaded, all passed quality as front view. Each is about 15 s, one pass: the gait viewer stops when the person comes too close or leaves.
  - **Two are duplicates** (two recordings ran at the same time; about 31 s, each containing the walk uploaded 1 s earlier): sessions `827d15ec…` and `81ce2276…`. They are left out of the test. Their `peak_sway` (0.162, 0.201) is higher, as expected for twice as many strides, so walks of the same length are kept.
  - The first 10 distinct recordings count for day 1 (the limit is 10 a day); the last 3 are kept but not counted.
  - 9 of the 10 have a `peak_sway`: 0.115–0.152 (mean about 0.134).
  - **One walk is unmeasured** (`75ee73b9…`). The front-view cadence cross-check failed (ankle distance 108.5 vs autocorrelation 94.7 and still-foot 92.2 steps/min, outside 10 %). So the engine keeps no strides, and sway, which is measured per stride, has none. Owner's decision (29 Oct): keep the measure as fixed. Such walks are counted as unmeasured.
- 29 Oct 2026, before any sway walk: **scoring written and fixed**, `training/evaluation/sway_home_score.py` (tests: `backend/tests/test_sway_home_score.py`).
  - It uses the backend's own rule, `app.alerts.sway_limit`, shared with the live alert.
  - Inputs are the dev database plus a hand-kept log, `backend/instance/sway_home_log.json` (git-ignored). The log names the excluded walks with reasons and the sway walks with their kind.
  - Normal walks are counted up to 10 a day in time order. The baseline is built until it holds **20 walks with a value**; unmeasured walks do not count towards the 20, as the rule above says.
  - Every later walk is scored against the counted normal walks before it, never against sway walks.
  - A sway walk recorded before the baseline holds 20 values is reported, not scored.
  - Corrected 29 Oct 2026 after code review, before any walk was scored. The first version ended the baseline after 20 counted walks, unmeasured ones included, so the first scored walks could not alert.
  - The pass rule is applied only when the test is complete: ≥ 40 normal walks, ≥ 5 days, 5 weaving and 5 lurch walks, all analysed.
  - Output: `training/evaluation/results/sway_home_test.json`.
- 1 Nov 2026, **owner's decision, before any sway walk**: the recordings of the evening of 1 Nov count as test day 4, about 19 hours after day 3 (01:14 on 1 Nov). This loosens "5 different days": days 3 and 4 share a calendar date. Their real capture times stay in the database, and the backend's day assessment still pools them into 1 Nov. Only the test's day count treats them as separate.
- 1 Nov 2026 evening, test day 4: 13 uploads, all passed quality as front view. `7de691b2…` is left out as a duplicate (39.6 s, started 1 s after `cfec7603…`, the same pattern as before; contents not compared). The first 10 distinct count; `cfec7603…` and `cf0a7b65…` are kept, not counted (`test_days` in the log). In total 40 normal walks, 4 test days.
- Scored so far, no sway walks yet: **2 false alarms in 20 scored walks; the rule allows 1.** `c998cb3a…` (0.405, limit 0.218): the two highest strides start 0.6 and 1.1 s after a turn. `c8381c86…` (0.533, limit 0.343): the stride starts 0.4 s before a reversal; a larger value (2.64) at the very start of the recording is not explained. Frames of these strides were not looked at. Unless the measure changes, the test cannot pass.
- 1 Nov 2026 evening, **proposed change, before any sway walk, after seeing these normal-walk false alarms**: strides that come within a margin of a towards/away reversal (`frontal.reversal_times`) leave the sway measure only; timing metrics do not change. Candidates 1.0 and 1.5 s, tried on the 40 counted walks (`training/evaluation/home_sway_turns.py`). The setting stays off unless the owner adopts it. The walks that showed the problem also choose the margin, so these walks cannot test it independently; a false-alarm count on later normal walks and the sway walks will. A sway that falls inside the margin is not seen, which is a real cost of this change.
- 1 Nov 2026 evening, tried on the walks above (`results/home_sway_turns.json`): margin 0: 2 false alarms in 20 scored; 1.0 s: 2 in 19 (`ad6caa84…`, `c8381c86…`); 1.5 s: 1 in 19, with 2 unmeasured. Nothing adopted; `front_sway_turn_margin_s` stays 0. The remaining alarm, `c8381c86…` at 1.5 s (0.369), comes from the first strides of the recording, while the person starts walking. Frames show no sway there. Test day 4 was filmed in a different room from test day 3 (days 1 and 2 not checked), which the protocol does not cover and may explain its higher sway median (not tested).
- 1 Nov 2026 evening, 28 combinations compared on the same 40 walks (`training/evaluation/home_sway_grid.py`, `results/home_sway_grid.json`): turn margin 0–2 s and 0–3 strides left out at each end of the recording. Leaving out 1 stride at each end removes all false alarms at margins up to 1.5 s. Best on these walks: **margin 1.0 s + 1 stride at each end**: 0 false alarms, 4 of 40 walks without a value (the same as with no margin), highest value 0.295. A larger margin leaves more walks unmeasured (7 at 1.25 s, 10 at 1.5 s). Selected on the walks it is measured on, so not an independent result.
- 1 Nov 2026 night, **owner's decision, before any sway walk: adopted and frozen**. `front_sway_turn_margin_s` = 1.0, `front_sway_skip_end_strides` = 1, engine 0.3.3; timing metrics do not change. On all 54 kept recordings the engine gives the same peak as the comparison. Scored with these values, the 40 walks give 0 false alarms in 16 scored walks; the baseline takes 24 walks to hold 20 values. Do not change this after seeing sway-walk results.
- 1 Nov 2026 night, the 54 stored recordings re-analysed with 0.3.3 (`training/evaluation/reanalyse_home.py`; backup `backend/instance/papa_go.before-sway033.db`): strides and walk assessments unchanged, no alert sent. The stored test now reads 40 counted walks, 4 test days, 16 scored, 0 false alarms. Still needed: 1 more test day and the 10 sway walks.
- 1 Nov 2026 night, owner's decision: `MODEL_FLAG_ALERTS` default is now `off` (`docs/home-baseline-protocol.md` item 4; supervisor still to confirm). The model's day flag stays visible as information, no alert. Personal-baseline alerts are unchanged.

## Relation to the asymmetry test

The step-time asymmetry home test (`docs/home-baseline-protocol.md`) becomes secondary.
- Its normal days can reuse these recordings.
- Its ankle-weight phase is run only if time allows before the report.
- 4 Nov 2026 (19:03–19:09 MYT), **the 10 sway walks**, recorded in order 5 weaving then 5 lurch and logged by that order before any result was looked at (`sway_walks` in the log; backup `sway_home_log.before-swaywalks.json`). Engine 0.3.9 (the sway rule is unchanged since 0.3.3). **Result: the test FAILS.** Normal walks: 50 counted over 5 days, 26 scored, 0 false alarms (allowed 1). Sway walks: **3 of 10 detected (needed 8)**; weaving 3 of 5 (peaks 0.508, 0.392, 0.462; limit 0.268), lurch **0 of 5**. `SWAY_ALERT` stays off.
- Diagnosis only, the rule is not changed (`training/evaluation/home_sway_walks.py`):
  - 3 walks (2 weaving, 1 lurch) have no strides at all: the cadence was not confirmed by the independent methods (weaving breaks the foot-strike pattern), and two ran at 17.6–19.4 fps. Unmeasured counts as missed.
  - Lurch `95170fa6`: one stride of 0.40, the rest 0.10–0.15. The rule uses the **second-highest** stride (so that one wrong pose stride cannot alert), so a one-stride lurch cannot alert by design.
  - The other 3 measured lurch walks have no stride above 0.20: the stagger did not show as a large stride sway in the measured stretches (it may fall between stretches or near the turn, which the 1 s turn margin leaves out); their frames were not looked at.
- Any new rule must be written before it is run and tested on **new** sway walks; these 10 may only show why it failed.
