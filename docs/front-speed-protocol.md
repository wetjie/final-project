# Front-view speed: stretches that hold a turn (written 2 Nov 2026, before the change was run)

## Finding

The owner's 10 home walks of 2 Nov 2026 (one person, same room, same way of walking) gave front-view walking speeds from 0.15 to 0.75 m/s. `training/evaluation/home_speed.py` prints each straight stretch: stretches that hold one walk in each direction (the distance to the camera falls about half the time and rises the other half; 7 stretches in 6 walks, 8–11 s long) get a straight-line speed of 0.02–0.09 m/s, because the fit of distance against time is flat over a V. Stretches in one direction give 0.54–0.80 m/s. The long mixed stretches carry most of the weight of the average. Timing (cadence, stride time) does not use this fit.

## Change

`front_speed_split_reversals` (off until it passes): inside each stretch, the smoothed distance to the camera is split where its direction of change reverses; each piece of at least `front_min_segment_s` (1 s) is fitted on its own and weighted by its length. Speed and stride length (= speed x stride time) are the only values that change. Values stay `estimated` with the same note.

## Pass rule

1. GPJATK development split: front walking speed and stride length accuracy at most 0.005 lower and coverage not lower, per direction (its walks are straight, so little should change).
2. Owner's 2 Nov home walks: every walk that has a speed keeps one, and the spread of speed between walks (coefficient of variation) falls.
3. Then it becomes the default only if the GPJATK test split still passes `docs/accuracy-protocol.md` with front speed and stride length accuracy at most 0.005 lower per direction.

No reference speed exists for the home walks, so (2) shows consistency, not accuracy.

## Results

- 2 Nov 2026, rule 1: GPJATK development, front stride length 0.886 -> 0.910, speed 0.918 -> 0.937; towards 0.896 -> 0.912 and 0.917 -> 0.927, away 0.878 -> 0.909 and 0.918 -> 0.944; coverage unchanged. Passes.
- Rule 2 (`training/evaluation/home_speed_split.py`): all 10 walks keep a speed; 0.15–0.75 m/s (median 0.47, CV 41.6 %) -> 0.68–0.77 m/s (median 0.73, CV 3.8 %). Passes.
- Rule 3, GPJATK test split (9th use, together with the head fallback of `docs/placement-protocol.md`): away stride length 0.900 -> 0.914, speed 0.942 -> 0.950; **towards stride length 0.900 -> 0.895 (-0.006), speed 0.927 -> 0.907 (-0.019)**. All criteria still pass, but towards drops more than 0.005. **Fails; stays off.** Splitting at every change of sign also cuts straight approaching walks where the smoothed distance wobbles, so short pieces near the camera get their own fits.

## Second change (written 2 Nov 2026 after the failure above, before it was run)

Split a stretch only at real turns: the reversal times of `frontal.reversal_times` (the turn detector the sway alert already uses, `front_reversal_min_pass_s` = 3 s), not at every change of sign. `front_speed_split = "turns"` (the first change is `"sign"`; default `"off"`). Pieces shorter than 1 s are dropped. Same three rules. Honest limit: this change was chosen after the GPJATK test split had been seen once for the first change, so a pass on the test split is weaker evidence than a first look; the GPJATK walks are straight, so the change is expected to leave them nearly untouched.

- 2 Nov 2026, rule 1: GPJATK development, 0 of 192 walks changed. Rule 2: all 10 home walks keep a speed; 0.15–0.75 m/s (CV 41.6 %) -> 0.62–0.75 m/s (median 0.69, CV 5.0 %). Rule 3, GPJATK test split (10th use): 0 of 160 walks changed; all accuracy items identical. **Passes; default `front_speed_split = "turns"`, engine 0.3.7.** It fixes walks with turns only; it says nothing about how accurate the home speeds are (no reference there).
