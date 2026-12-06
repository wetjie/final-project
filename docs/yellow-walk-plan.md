# Yellow walks and the "take a look" level (plan agreed by the owner, 7 Dec 2026, not built yet)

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
