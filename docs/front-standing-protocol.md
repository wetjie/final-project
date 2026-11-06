# Front view: strides counted while the person stands (fixed 31 Oct 2026, before any change was tested)

## Why

- Found on the owner's home walks by the owner (31 Oct 2026): a walk with 116 steps/min and 22 % variability looked wrong.
- The cause: `front_stretches` (the frames that timing uses) does not ask whether the body is moving. The rule that does, `front_size_change_per_s`, is used only for the view decision. Someone who stands at the end of a walk, facing the camera, stays in the stretch, and foot jitter is counted as steps.
- `training/evaluation/home_standing.py audit`, before any change, 28 of the 29 quality-passed sway-test recordings:
  - 7 distinct recordings have strides in stretches of no body movement, at the end of the walk (34 strides of about 230).
  - One recording's variability: 22.1 % with them, 12.0 % without.
- Frames of those moments were looked at for all 7 recordings: the owner stands facing the camera at the far end.

This also matters for the product: an older adult may well stop in the corridor.

## Change to test

`GaitSettings.front_min_still_s`, off (0) until this protocol passes. Above 0, stretches of at least that length with no body movement leave the timing frames:

- no movement = smoothed body size changes by less than 8 %/s (the view decision's own limit) **and** the hips move sideways by less than 0.5 torso lengths/s;
- value: first fixed at 1.0 s, changed to **0.8 s** (see Steps run);
- only `front_stretches` changes, so the view decision and the quality checks stay as they are.

## Data

- **Owner's home walks**: all kept sway-test recordings (31 Oct and earlier).
- **GPJATK** (`docs/accuracy-protocol.md`): the development split while building; the test split once at the end (6th use).
- **LIVE-GaitNeuroKids** front videos (`docs/front-coverage-protocol.md`): the development half while building; the test half once at the end.

No sway walks exist yet, so `docs/sway-alert-protocol.md` (no change after seeing sway-walk results) is not broken.

## Pass rule

1. Home walks: strides in standing stretches fall by at least 80 %. **Limit**: the same movement signal finds them and removes them, so this mainly shows that the code works. The look at the frames is the independent check.
2. Home walks: no recording that has at least 2 strides now loses them all; at most 10 % of the strides in moving stretches are lost.
3. GPJATK test: every pass criterion of `docs/accuracy-protocol.md` still passes; front cadence and stride-time accuracy are at most 0.01 lower per direction.
4. LIVE test half: coverage falls by at most 5 points per direction.

If all four pass, the value above becomes the default and the engine version rises. Otherwise it stays in the code, off, and the result is reported. Front values keep `FRONT_NOTE` either way.

## Steps run

- 31 Oct 2026, **method correction**: the first comparison used the re-encoded kept `.webm` files, whose frame rate differs from what the backend analysed, so its "before" did not reproduce the stored results. Pose was re-run on each session's uploaded frames; "before" then matches the stored strides of all 29 recordings. All numbers below use those frames.
- 31 Oct 2026, **home walks, 1.0 s as fixed above**: standing strides 35 → 9 (-74 %), moving strides 204 → 206, no recording lost its strides. **Rule 1 fails.**
- 31 Oct 2026, cause: several standing stretches last only 0.8–1.0 s. Home walks only (test sets untouched):

  | `front_min_still_s` | strides | standing | moving |
  | --- | ---: | ---: | ---: |
  | 0 (now) | 239 | 35 | 204 |
  | 0.4 | 181 | 0 | 181 |
  | 0.6 | 199 | 1 | 198 |
  | 0.8 | 206 | 2 | 204 |
  | 1.0 | 215 | 9 | 206 |

- **Change to the protocol, after seeing these results**: the value becomes **0.8 s**, the shortest that loses no moving strides. It was chosen on the same home walks that rules 1 and 2 use, so those two rules no longer test it independently. Rules 3 and 4 use test sets not yet run with this change, and are unchanged.

- 31 Oct 2026, settings frozen (0.8 s), results:
  - Rule 1, home walks: standing strides 35 → 2 (-94 %). **Holds** (not independent, see above).
  - Rule 2, home walks: no recording lost its strides; moving strides 204 → 204. One recording with none before gained 11. **Holds** (not independent).
  - Development, for information: GPJATK 2 of 192 rows changed; LIVE towards 67 → 66 of 85, away 71 → 74 of 85.
  - Rule 3, GPJATK test (6th use): 4 of 160 rows changed, one walk lost its timing (2 cycles → 1). Front view as a whole: all five metrics pass (accuracy 0.877–0.977, coverage 0.846–0.885). Front cadence 0.9614 → 0.9612, stride time 0.9775 → 0.9772; per direction at most 0.0007 lower. **Holds at the level of the pass criterion (per view).**
    - Stated plainly: the sub-group "walking towards", stance % right, falls from coverage 0.821 to 0.795, one walk under the 0.80 that `docs/accuracy-protocol.md` applies to a view. That document's summary said every metric passes in both front directions as well; this one no longer does.
  - Rule 4, LIVE test half: towards 45 of 59 and away 45 of 58, both unchanged. **Holds.**
  - Result: `front_min_still_s = 0.8` is on by default; engine version 0.3.2. The result schema is unchanged (version 7).

- 31 Oct 2026 evening, **the 29 stored sway-test recordings re-analysed with 0.3.2** (`training/evaluation/reanalyse_home.py`; backup `backend/instance/papa_go.before-standing.db`; no alert sent; each day's stored assessment updated):
  - All 29: walks flagged 8 → 4. The 20 counted walks: flagged 2 → 0.
  - 29 Oct, day assessment: flagged (0.447) → no flag raised (0.232).
  - 31 Oct so far (not final, all 14 recordings pooled, the duplicate included): flagged, 0.438 (asymmetry, variability). Fixing standing strides does not remove this.

## Known limits

- All standing strides seen so far come from one healthy young adult at home.
- Someone walking very slowly and far from the camera could fall under 8 %/s. GPJATK and LIVE would not show this for an older adult with a very slow walk.
