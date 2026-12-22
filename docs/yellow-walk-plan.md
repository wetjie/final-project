# Yellow walks and the "take a look" level (plan agreed by the owner, 7 Dec 2026; built and deployed 7 Dec 04:51-04:59)

**Why** (owner, 7 Dec 2026): a walk that is far off today should show as yellow with the metric that is off; Home's
day should turn yellow the same way, without a push; a yellow walk can show its video like a red one, without
"I checked"; a push only after about 3 yellow walks in a row.

## Rules (to be frozen before any result, then tried once on the stored real recordings)

| Case | What happens |
| --- | --- |
| Walk with >= 10 strides, personal baseline not built yet (< 7 reliable days in 28) | Random Forest flag -> yellow walk, text "differs from healthy adults' walking (not compared with his own yet)"; no push |
| Walk with >= 10 strides, baseline built | Outside his own walk-level range (beyond 3 SD of his past walks and beyond the camera error) -> yellow walk, the metric that is off shown yellow; text "differs from his usual walking" |
| Walk with < 10 strides | Not judged; grey "Too few steps", as today |
| Home day | Yellow when the day is off (Random Forest before the baseline, his own range after); no push |
| 3 assessed walks in a row yellow (not-assessed walks skipped, may span days) | Push. "3" is a design choice, not evidence |
| Falls | Red as today, no baseline needed |

- Metrics judged: only those with accuracy evidence (cadence, step and stride time, stance %, symmetry). Speed and
  stride length are estimates and are not judged. Sway keeps its own red rule.
- Population "normal ranges" from the literature are not used as limits (height, age and camera error).
- A yellow walk keeps its video (like alert walks); the report's privacy section must say so.
- The existing `gait_change` push changes: a day off its range becomes yellow only; pushes stay for 3 yellow walks
  in a row, falls and sway.
- The app shows the baseline progress ("His usual range: N of 7 days").

## Owed before it ships
1. Write the walk-level range and the run rule as code with tests.
2. Run the frozen rule once on the stored real recordings: how many yellow walks and pushes a usual day gives.
3. Then the app: yellow walk, yellow metric, video, Home day colour.

## Built (7 Dec 2026), as code and tests

- Server: `backend/app/attention.py` (`walk_attention`, `day_attention`, `yellow_run`), stored in
  `gait_analyses.attention` and `day_assessments.attention` (migration `a3c9e5f2b8d1`), switch `YELLOW_WALKS`
  (default on). Tests: `backend/tests/test_yellow_walks.py` (14). With it on, the day-level `gait_change` and
  `gait_pattern_flag` alerts are no longer sent; the day becomes yellow instead. The push after 3 yellow walks is a
  `gait_change` notification with the text kind `gait_change_walks` (English and Chinese).
- App: yellow walk ("Take a look"), the reason line, the metrics that are off in yellow, "Watch this walk" on every
  analysed walk (also closes U36), yellow day and Home without a notification. Tests: `mobile/test/yellow_walk_test.dart`.

Choices made while building (written here before any real result):

- "Beyond the camera error" uses the held-out test-set mean absolute errors of docs/accuracy-protocol.md per metric
  and view (front: the larger of towards / away): cadence 2.6 / 5.5 steps/min, stride time 0.024 / 0.048 s, step
  time 0.015 / 0.031 s, stance % left 4.1 / 8.2 and right 4.2 / 9.5 points.
- Symmetry ratios are "not evaluable" in that document, so they are not judged per walk (the day keeps the existing
  step-time asymmetry rule).
- Directions: cadence low; stride and step time high; stance % either way.
- A metric needs at least 10 past walks with 10 or more strides in the last 28 days (60 on Azure since 21 Dec 2026, `docs/m8-protocol.md`); walks that were yellow are left
  out of "his usual walking" (otherwise a lasting change widens its own range and stops showing after a walk or two).
- The push is sent once when a run reaches 3; a run that goes on does not push again.

## Still owed

- Seeing it on the phone with real walks (a yellow walk, a yellow day, the push after 3).

- Step 2 above (the frozen rule once on the stored real recordings): on 7 Dec 2026 05:30-05:45 the database could not
  be reached from the PC (port 3306 timed out three times with the firewall rule in place); not run yet.

## Change, owner 7 Dec 2026 (~08:40): the first days only learn

- Before his own range exists (fewer than 7 reliable days in 28), walks and days are `learning`: the Random Forest
  result is kept as `model_outcome` (a note) and never makes a walk or day yellow. Reason: on his stored walks the
  model flagged about 6 in 10 of the walks it assessed, so the first week would have been yellow most of the time.
- Fixed with it: only walks that were yellow against his own range are left out of "his usual walking"; when no metric
  has enough usual walks, the walk is `not_judged` (`too_few_usual_walks`), never `none`.
- Dry run of this rule on the stored real walks (7 Dec 2026 08:50, read-only copy, `scratchpad/yellow_dryrun.py`):
  369 real walks of 5 profiles; 103 learning, 243 no result or too few strides, 23 judged against the person's own
  range, of which 4 yellow (all front view, 9-12 Nov, stance % left or right 41-49 % against a usual 67-69 %); 0 pushes.
  Final days: 19 learning, 5 none, 1 not judged.
- The app does not show "learning" yet (it shows the walk as usual); its wording is still owed.

## Change, owner 21 Dec 2026 ("一天就发"): a yellow day is told in the daily check

- Why: a recording is at most 25 s, and slow walks in the corridor gave 5 to 9 strides (21 Dec 2026), so a walk is
  rarely judged and 3 yellow walks in a row rarely happen; the day's strides together are judged more often. Also, the
  daily check used the Random Forest only and could say "Not enough walking" on a day that Home showed yellow.
- Now the 00:30 daily check also uses the day's own-range level (`docs/m8-protocol.md` `day_result`). One notice per
  day. The limits, the 10 strides and the push after 3 yellow walks in a row are unchanged.
- "Stride" here is one foot's contact to the next contact of the same foot; left and right strides are both counted.
- Evidence so far: of the 6 past final days judged against the own range, none was yellow. That is too few to state a
  false-alarm rate. Tests: `backend/tests/test_day_result_notice.py`. Not yet seen with a real day.
