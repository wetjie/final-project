# Front view: smaller timing errors on older adults (fixed 1 Nov 2026, before any change was tried)

## Why

Toronto Older Adults, engine 0.3.3, 11 people against Xsens (`training/evaluation/toronto_compare.py`): cadence 10.1 steps/min too high for all 11; stride time accuracy 0.904; stance about 10 points too low; stride-time variability 11.1 % against 3.6 % for Xsens without turn strides.

## Changes to try

On Toronto only, in this order:

1. Settings that exist: `front_ankle_filter_hz`, `front_strike_alternation`, `front_reversal_margin_s`, `front_stance_speed_fraction`.
2. Robust summary of the strides that were found: stride median instead of mean; drop strides at the ends of a stretch; turn margin; median ± 3 MAD (Kroneberg et al. 2019: turns inflate variability, a generous cut helps).

Anything else that turns out to be needed is written here before a test set is run.

## Data

- **Toronto "bottom" videos**: development. Used to choose, so its numbers are not an independent result. The 26 Oct result stays the only pre-planned one.
- **GPJATK** test split (8th use), **LIVE** test half (used twice before for front settings) and the **owner's home walks**: once at the end, with frozen settings. None of them is older adults, so they only check that nothing else got worse.

## Goals on Toronto (fixed before trying)

- cadence mean error ≤ 7 steps/min;
- stride-time accuracy ≥ 0.93;
- stride-time variability mean error ≤ 3 points against Xsens without turn strides;
- stance mean error ≤ 7 points;
- all 11 people keep a result.

A goal that is not reached is reported as not reached.

## Pass rule for adopting a change

1. GPJATK test: every pass criterion of `docs/accuracy-protocol.md` still passes; front cadence and stride-time accuracy at most 0.01 lower per direction.
2. LIVE test half: coverage falls by at most 5 points per direction.
3. Home walks: no recording with at least 2 strides loses them all; at most 15 % of strides lost.

If all three pass, the change becomes the default and the engine version rises. Otherwise it stays off. Front values keep `FRONT_NOTE` either way.

## Cadence estimate trial (fixed 2 Nov 2026, before it was run)

The owner asked for better accuracy with no new datasets. Toronto still has large errors for slow walkers (person 13: about 17 steps/min). `GaitSettings.front_cadence_source` tries three estimates of a walk's cadence from strides already found: `mean` (now), `median` (of the strides, less moved by a false stride), `consensus` (median of `median`, autocorrelation and still-foot cadence). Coverage cannot change: the same strides are kept.

Chosen on Toronto (against steady Xsens strides) and the GPJATK development split. It is adopted only if, on the GPJATK test split (8th use, run once), every pass criterion of `docs/accuracy-protocol.md` still passes and front cadence and stride-time accuracy are at most 0.005 lower per direction, and it lowers the Toronto mean error by at least 0.5 steps/min. Otherwise it stays `mean`.

## Steps run

- 2 Nov 2026, cadence estimate trial. Toronto, 11 people, mean error (steps/min): mean 4.76, median 3.90; worst person 17.0 -> 15.3. Consensus was not better and was dropped. GPJATK development: towards 0.9721 -> 0.9759, away 0.9707 -> 0.9663.
- 2 Nov 2026, GPJATK test (8th use, run once), mean -> median. Towards: cadence 0.9504 -> 0.9645, stride time 0.9740 -> 0.9734, step time 0.9581 -> 0.9669. Away: cadence 0.9711 -> 0.9692, stride time 0.9801 -> 0.9752, step time 0.9711 -> 0.9700. Front overall: cadence 0.9612 -> 0.9670. Largest fall 0.0049, within the 0.005 limit; every front item still passes; coverage unchanged. **Passes: `front_cadence_source` = median is the default, engine 0.3.6.** Walking away gets slightly worse; person 13 (99 years) remains a large error.
- 1 Nov 2026, first grid (`training/evaluation/toronto_tune.py`, 72 settings × 9 summaries, Toronto only): filtering and strides near turns help, stance does not move.
- 1 Nov 2026, **the reference was wrong for this comparison, found while reading those results**. The Xsens whole-walk mean includes the turns, whose strides last up to about 2–3 s, while the engine leaves turns out. Mean against median stride per person: 1.27 vs 1.13 s, 1.63 vs 1.45 s. So part of the "10 steps/min too high" reported earlier comes from the reference, not the engine.
- **Change to the protocol, after seeing this**: stride time and cadence are now compared with the median of the Xsens strides, which turns barely touch; variability with Xsens median ± 3 MAD. Both sides use 3 MAD, so 2 MAD is not chosen: it cuts the engine's values harder than the reference's. The goals stay as written. The 26 Oct result stays as it was recorded.
- 1 Nov 2026, Toronto with that reference, 11 people, current engine: cadence mean error 3.8 steps/min, bias +0.3; stride-time accuracy 0.963; both goals already reached, with no filter added. Stride-time variability mean error 7.45 points. Stance about 9.7 points, unchanged by `front_stance_speed_fraction` up to 0.8. Person 13 (99 years, 82.8 vs about 98 steps/min) remains a large error.
- **Decision, before any test set**: timing stays as it is. Only stride-time variability changes, from a second stricter measurement (`pipeline._steady_variability`): ankle filter 3 Hz, alternating extrema, turn margin 1.0 s, 1 stride off each stretch end, median ± 3 MAD; Toronto mean error 1.46 points. Because strides, cadence and stride time are unchanged, pass rules 1 and 2 cannot change; they are replaced by a check that those values are identical. Rule 3 becomes: on the home walks every walk with variability today keeps a value, and the values fall.
- 1 Nov 2026, results with those settings:
  - Timing, 50 distinct home walks: every other metric and every stride identical. **Holds.**
  - Toronto (development): variability 4.2 % against 3.3 %, mean error 1.3 points, 10 of 11 people (person 13 lost it). Goal reached, not independent.
  - Home walks: **38 of 50 walks lost their value** (12 keep one). Medians: 29 Oct 6.8 -> 4.8 (1 walk), 31 Oct 3.2 -> 7.3 (4 walks), 1 Nov 5.9 -> 2.7 (7 walks). **Fails.**
  - Result: `front_cv_turn_margin_s` stays 0 (off), engine stays 0.3.3. The rule is not changed after seeing this.
  - Goals not reached: stance (about 9.7 points), person 13.
  - 2 Nov 2026, **owner's decision, overriding the failed home rule**: `front_cv_turn_margin_s` = 1.0 is on; engine 0.3.4. This is not a pass. On short home walks most recordings show no variability value; timing is unchanged. It is checked only on Toronto (development), and strict filtering can also hide real unsteadiness.
  - 2 Nov 2026, the 54 stored recordings re-analysed with 0.3.4 (backup `backend/instance/papa_go.before-cv034.db`): strides and sway unchanged. Of the 50 distinct walks, 12 keep a variability value. Same walks, old -> new median: 29 Oct 15.8 -> 4.8 (1 walk), 31 Oct 3.6 -> 7.3 (4, all higher), 1 Nov 5.9 -> 2.7 (7: 5 lower, 2 higher; range 0.3–9.8). These values rest on few strides and do not show that variability fell.
  - 2 Nov 2026, **owner's decision: variability per day**. Front walks show no variability value; a day's value comes from its pooled steady strides, median ± 3 MAD, at least 15 (`steady_variability`, engine 0.3.5, schema 8, migration b3d9e1f47a20). The 54 stored recordings were re-analysed (backup `backend/instance/papa_go.before-day-cv.db`). Strides, sway and alerts unchanged. Stored day results, duplicates included: 29 Oct no flag 0.232 -> 0.176; 31 Oct flagged 0.438 unchanged; 1 Nov flagged 0.404 -> no flag 0.146. Chosen after seeing these walks, so not an independent result; strict filtering can hide real unsteadiness.
  - 2 Nov 2026, **stance trial, written before it was run**: the stance goal (≤ 7 points) stays. Tried on Toronto only (`training/evaluation/toronto_stance.py`), against the median stance % of the Xsens strides: which landmark shows the still foot (ankle, heel, toe, all three, or heel for the start and toe for the end), image speed in both axes or vertical only, speed fraction 0.3–0.8, filter 4 or 6 Hz, towards or away. A fixed offset is not allowed: the same engine reads higher on the owner's home walks, so an offset would be wrong there. The best option must also not lower stance accuracy on the GPJATK development split before any test set is used.
  - 2 Nov 2026, stance trial result: best on Toronto in the trial script: heel, both axes, 6 Hz, fraction 0.6, mean error 4.4 points. In the engine (`front_stance_foot = heel`, fraction 0.6) it did not repeat: Toronto left 9.7, right 7.3 points. GPJATK development: front stance coverage 0.90 -> 0.69 left, 0.89 -> 0.80 right, and stance items no longer pass; accuracy lower walking towards, higher walking away. LIVE development: towards 66 -> 68 of 85, away unchanged. **Fails the check; no test set was used.** `front_stance_foot` stays "all", fraction 0.5. Stance goal not reached.
  - Stated plainly: earlier reports that all 11 people are 10 steps/min too high compared with a reference that includes turns. Against steady strides, the mean error is 3.8 steps/min.
  - 2 Nov 2026, **owner's question: do left and right swap after a turn** (walking away the camera sees the back)? `training/evaluation/home_stance_direction.py` split the 2 Nov home strides (10 walks, re-run from the uploaded bursts) by side and by the direction of their stretch. Median stance %: left towards 67.6 (10 strides), left away 65.6 (9), right towards 72.7 (12), right away 69.4 (8). A swap would make left-away look like right-towards; instead each side keeps its own level in both directions (right about 4–5 points higher). **No sign of a swap.** Only 39 of the day's strides have a stance value, and single walks range from 50 to 79 %, so the spread between walks, not a swap, is the main problem. Nothing changed.
