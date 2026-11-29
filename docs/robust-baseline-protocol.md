# Robust personal limits: one bad walk or day must not raise the limit (written 29 Nov 2026, before any run)

## Why

Owner's question (29 Nov 2026): what if wrong values get into the personal baseline while it is being built and push
the limit up, so the alert can no longer fire?

It has happened. On 8 Nov two ordinary walks (`5cba5427`, `ab1ff63c`) had the skeleton jump onto the fan for a few
frames; their sway scores became the highest of the baseline and the live sway limit rose to **61.85** (later 65.03),
so no walk could ever reach it (`docs/sway-anomaly-protocol.md`, 10-13 Nov). Iterations 8-10 removed that kind of pose
error, but the cause is in the rule itself:

- **Sway** (`gait_engine/sway_anomaly.py`, `threshold`): the limit is the **highest** score among the baseline walks
  (40-60 walks, at least 5 earlier days). One bad walk sets it.
- **Cadence** (`backend/app/alerts.py`, `baseline`): the limit is mean - max(3 SD, measurement error) of the reliable
  daily values (at least 7 of the last 28 days). One wrong day pulls the mean and inflates the SD, which lowers the
  limit (for a drop alert that is the same as a higher bar): fewer alerts.

What already limits it: reliable days only (at least 10 gait cycles), measured values only, the most recent 60 walks
(a bad walk leaves after about 60 more walks), and the manual exclusion of a walk (`excluded_reason`).

## Candidates (one per measure, fixed now)

- **Sway, B1**: the limit is the **95th percentile** of the baseline walks' scores (numpy default, linear
  interpolation) instead of the maximum. With 40-60 walks this is about the 2nd-3rd highest score, so up to two bad
  walks cannot set it. Everything else of iteration 11 stays (features, windows, guards, `fit` with median / MAD,
  `walk_score` held over 2 windows).
- **Cadence, B2**: limit = median - max(3 x 1.4826 x MAD, measurement error) of the reliable daily values, instead
  of mean and SD. The measurement error floor (front 5.5, side 2.6 steps/min) stays.

## Data (already stored; nothing new recorded)

- Sway: the pose cache of the sway-test profile (`training/data/home/pose_cache`, 128 front walks with stored
  windows: 102 normal, 20 acted, 6 other), the backend's baseline rule replayed as in `sway_iteration10_check.py`.
  The two known bad walks are scored **with the pose guards off** (`FROZEN_7` windows), which reproduces the 8 Nov
  error.
- Cadence: the reliable front-view day values of the sway-test profile in the local database (engine 0.3.20), and a
  known wrong measurement as the injected bad day: `f0a17192` (8 Nov side walk, published 192.7 steps/min from swapped
  ankle labels; `docs/placement-protocol.md`).

## Checks and pass rules (all must hold; otherwise the candidate stays off)

**B1, sway**
1. *Robustness*: for every normal day as "today" (leave one day out over the normal days up to 5 Nov), add the two
   bad walks (guards off) to that day's baseline. The limit with them may rise by **at most 25 %** over the limit
   without them. Reported for the current rule (maximum) too.
2. *False alarms*: leave one day out over the normal walks up to 5 Nov, as rule 1 of the sway protocol: **at most 1**
   normal walk above its limit (the current rule: 2 of 64 with iteration 10's guards; reported side by side).
3. *Acted walks* (all 20 have been seen, so reference only): reported, flagged with B1 and with the current rule.
   B1 lowers the limit, so it can only flag more; check 2 is the price.

**B2, cadence**
1. *Robustness*: with the bad day (192.7) added to the baseline, the limit may move by **at most 2 steps/min**
   (report the current rule's shift too).
2. *False alarms*: on every reliable real day of the profile with at least 7 earlier days, **no** day below the limit
   (the current rule has none; this may not get worse).
3. Reported: the limit on each day under both rules.

## Afterwards

- Passing changes nothing by itself. Using B1 means **unfreezing iteration 11** (sha `66486534a0f5a361`): the owner
  decides, B1 becomes iteration 12, the stored windows are unchanged (only the limit rule changes), the code is frozen
  again with its new sha, and the pending real test (new normal days, then 5 weaving + 5 lurch walks, at least 8 of 10
  flagged, at most 1 false alarm) is run on iteration 12. `SWAY_ALERT` stays off until that test passes.
- B2 changes when the yellow day alert fires; it is switched on only if both checks hold and the owner agrees.
- Every number above is fixed before the run. Nothing is tuned after seeing a result; a failed candidate is reported,
  not adjusted.

## Results (29 Nov 2026, run once; `.wt-turn/training/evaluation/robust_limit_check.py`, engine iteration 11 from
## fix/front-turn-cut, report `results/robust_limit_check.json`)

**B1, sway** (64 normal walks up to 5 Nov, 20 acted, the two 8 Nov bad walks with guards off):
1. Robustness: the largest limit rise with the two bad walks is **40.4 %** with the 95th percentile, against
   **1053.7 %** with the current maximum. **Fails** (limit 25 %).
2. False alarms, leave one day out: **5** with the 95th percentile (`deb6cbeb`, `558a3b22`, `e50dd16d`, `814da517`
   on 1 Nov, `dc635274` on 2 Nov), against 2 with the current maximum. **Fails** (limit 1). A 95th percentile puts
   about 5 % of ordinary walks above the limit by construction (5 of 64 here); the current rule's 2 also exceed 1.
3. Acted walks (reference): flagged 20 of 20 with the 95th percentile (limit 4.83), 18 of 20 with the maximum (8.63).

**B2, cadence** (10 reliable front days of the sway-test profile, 3 of them with at least 7 earlier days):
1. Robustness: with the 192.7 day in the baseline the limit moves by up to **3.47** steps/min with median / MAD,
   against **79.55** with mean / SD. **Fails** (limit 2).
2. False alarms: none on the 3 judged days with either rule. Holds.
3. Limits: 9 Nov 89.07 / 88.45, 10 Nov 89.72 / 88.98, 12 Nov 89.02 / 90.63 (current / robust).

**Reading: both candidates fail as written and stay off.** What the numbers show: with the current rules one bad
value is enough to disable an alert. The two bad walks raise the sway limit about 11-fold, and one wrong cadence day
moves the cadence limit by about 70-80 steps/min, so the yellow alert could never fire. The robust versions cut that
to 40 % and 3.5 steps/min but miss the limits fixed beforehand, and the 95th percentile costs false alarms. Only 3
cadence days could be judged. Not tuned after seeing this; any next candidate needs its own rule first.
