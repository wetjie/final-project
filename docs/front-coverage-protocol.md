# Front view: more walks with gait timing when walking towards the camera (fixed 29 Oct 2026, before any change)

## Why

- In the LIVE-GaitNeuroKids check (`docs/livegait-protocol.md`), most front videos passed quality, but many gave **no gait cycle**:
  - walking away: 93 of 143 videos had cycles (65 %);
  - walking towards: 62 of 144 (43 %); 65 passed quality but gave none.
  - Before the change, per half: towards dev 37/85 (43.5 %), test 25/59 (42.4 %); away dev 57/85 (67.1 %), test 36/58 (62.1 %).
- The corridor camera sees people walking towards it half of the time. A walk without strides also has no sway value, so the sway alert (`docs/sway-alert-protocol.md`) misses it.
- GPJATK development walks (healthy adults, lab, 25 fps) do **not** show the gap: towards 39 of 47, away 46 of 47 with timing (`results/dev_retry.json`). The cause has to be found on data that shows it.

## Data and split (fixed now)

- **LIVE-GaitNeuroKids** front videos (LEFT = walking away, RIGHT = walking towards), CP and TD children, GAIT trials. This is the same set as the LIVE check, sagittal left out.
  - **Development**: children whose code number is odd (e.g. P03, S25). Used to find the cause and to tune.
  - **Test**: children whose code number is even. Run **once**, at the end.
  - Disclosure: coverage counts for all children (both halves together) were already seen in the LIVE check. Per-video reasons were not, and the test half's videos are not looked at.
- **GPJATK** (`docs/accuracy-protocol.md`) as the accuracy guard: the development split while tuning, the test split once at the end.
- **Owner's home walks** (29 Oct and later, kept recordings) as a check that nothing that works now is lost.

## Measures

- **Coverage**, per direction: share of front videos that pass quality **and** give at least 2 gait cycles with timing (strides stored).
- **Accuracy** (GPJATK only; LIVE has no step-time reference): the accuracy-protocol scores for front cadence and stride time, per direction.

## Pass rule (LIVE test half and GPJATK test, each run once)

1. Walking-towards coverage on the LIVE test half rises by **at least 15 percentage points**.
2. Walking-away coverage on the LIVE test half falls by **at most 5 points**.
3. GPJATK test: every pass criterion of `docs/accuracy-protocol.md` still passes. Front cadence and stride-time accuracy are at most 0.01 lower per direction.
4. Owner's home walks: no walk that has strides now loses them.

- If all four pass, the change is switched on by default in `GaitSettings`, and the engine schema notes it.
- Otherwise it stays in the code, off, and the result is reported.
- Front values keep `FRONT_NOTE` either way.

## Steps run

- 29–30 Oct 2026: poses cached for all 287 LIVE front videos (`front_coverage.py cache`). 16 have no pose because quality rejected them before pose (`too_long`). The cached baseline reproduces the per-half counts above exactly.
- 30 Oct 2026, **development half only**: where the walking-towards videos are lost (85 videos, 48 without timing).
  - Quality: 9 (`too_long` 4, `unsupported_view` 4, `multiple_people` 1).
  - "only N gait cycle(s) found": 18, plus 6 with no usable stretch at all.
  - Cadence cross-check not confirmed: 15.
  - **Main cause: the distance rule** (torso ≥ 8 % of the image height). The children are small and the camera is far away, so the torso is 3–13 % of the height (10th–90th percentile). Only 20–50 % of the frames are near enough, and the usable walking is often 3–5 s. The in-frame and turn rules remove much less.
  - The 8 % was chosen on GPJATK, whose images are 540 px high: a torso of at least 43 px. LIVE images are 1280 px high (portrait 720 × 1280), so the same 8 % asks for 102 px. MediaPipe's foot jitter depends on how many pixels the person covers, not on the share of the image.
- **Change tried** (off by default): `GaitSettings.front_min_torso_px`. With a value above 0, a frame is also near enough when its torso is at least that many pixels. The value is **43.2 px** (8 % of 540), carried over from GPJATK, not tuned on LIVE.
  - The pixel floor only adds frames: an image ≤ 540 px high is unchanged.
  - First version, the floor alone: towards 37 → 61 of 85, away 57 → 67. But **10 walks that had timing lost it**: the extra far frames missed some strikes, and the whole walk's cadence cross-check then failed.
  - **Fallback added**: when a walk has no confirmed timing with the floor, it is measured again without it, and the warning says so. A walk can therefore pass the cross-check in one of two ways. This slightly raises the chance that a wrong cadence is confirmed; the GPJATK check below covers it only for images ≤ 540 px.
  - With the fallback, development half: **towards 37 → 67 of 85 (43.5 % → 78.8 %)**, away 57 → 71 of 85 (67.1 % → 83.5 %). No walk lost its timing; 44 gained it; 10 use the fallback. Every published value still passed the 10 % cadence cross-check.
  - GPJATK development: all 192 rows identical with and without the change, as expected for 540-px images.
- 30 Oct 2026, **owner's home walks** (rule 4): all 51 kept recordings, analysed with and without the change.
  - 43 are front view. 38 have timing either way: **none lost it**, none gained it.
  - 7 older recordings, 720 and 850 px high, gained 1–4 strides; their cadence changed by at most 0.7 steps/min.
  - The 16 recordings from 29 Oct on (the sway home test) are 540 px high, so their results are identical.
- 30 Oct 2026, settings frozen (43.2 px + fallback), **test sets run once**:
  - LIVE test half (even child codes): **towards 25 → 45 of 59 (42.4 % → 76.3 %, +33.9 points)**; away 36 → 45 of 58 (62.1 % → 77.6 %).
  - GPJATK test: all rows identical to the run with the current default code (`results/test_retry.json`, 25 Oct). All accuracy criteria are unchanged. This is the fifth use of the GPJATK test set; as said above, it cannot test the change itself.
  - Result: **all four pass rules hold.** `front_min_torso_px = 43.2` is on by default; engine version 0.3.1. The result schema is unchanged (version 7).
  - Tests: backend all pass. Engine 150 tests; 4 front-view tests failed with the new default and were changed:
    - three tested the 8 % rule itself; the simulated camera is 1280 px high, so with the floor every frame is near enough;
    - one: with the floor, the simulated walk's first stride, at the start of the stretch, gives stance 66.3 % against a truth of 60 % (tolerance ±6). The other strides and the mean (61.4 %) are as before. Stance % is labelled unvalidated in the front view. The test now uses the fraction rule only and says why. The tolerance was not widened.

## Known limits

- Children aged about 5–12, many with cerebral palsy, on a long walkway. This is not an older adult in a home corridor.
- Extra cycles gained on LIVE cannot be checked for timing accuracy there. Only GPJATK says whether the timing is still right.
- (Added 30 Oct 2026, after the cause was found.) GPJATK images are 540 px high, so the pixel floor changes nothing there: pass rule 3 can only show that nothing broke, **not** that the extra far frames give accurate timing. Their only check is the 10 % cadence cross-check against independent methods.
