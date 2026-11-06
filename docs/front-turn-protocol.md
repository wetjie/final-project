# Front view: turns counted as walking (fixed 1 Nov 2026, before any change was tested)

## Why

- Sway-test day 3 (1 Nov 2026): each walk holds about 3 passes. In most walks the shoulder-width test (`views.turning_mask`) leaves a gap at each turn. In 3 of 12 (c998cb3a, 3a4dc872, 6ecb6ae8) one stretch runs across a place where a turn is expected, with stride times of 0.94–1.46 s around a mean of about 1.2 s.
- The two highest sway values of the day (0.49, 0.40) lie in such a stretch; 0.35 and 0.32 lie at the start of a pass. A sudden-sway alert could fire on a turn.
- That the merged stretches contain turns is an inference from the timing so far. Frames are checked below.
- A mechanism already exists, off: `GaitSettings.front_reversal_margin_s` leaves out frames near a towards/away reversal of body size. Tried at ±1.5 s on 26 Oct (`docs/accuracy-protocol.md`); 2 of the owner's 10 short walks lost their result, so it stayed off.

## Change to test

`front_reversal_margin_s` above 0, with a smaller margin than 1.5 s. Candidates, chosen on the development data only: 0.5, 0.75, 1.0 s. The value is frozen before any test set is used. If a change to how reversals are found turns out to be needed, it is written here before the test sets run.

Only `front_stretches` changes, so the view decision and the quality checks stay as they are.

## Data

- **Owner's home walks**: all sway-test recordings to 1 Nov, from the uploaded frames (`training/evaluation/home_turns.py`). No sway walks exist yet, so `docs/sway-alert-protocol.md` is not broken.
- **GPJATK** (`docs/accuracy-protocol.md`): development split while building; test split once at the end (7th use).
- **LIVE-GaitNeuroKids** front videos (`docs/front-coverage-protocol.md`): development half while building; test half once at the end.

## Pass rule

1. Home walks: no stride crosses a reversal in the 3 walks above, and the frames show a turn at each reversal used. **Limit**: the value is chosen on these walks, so this mainly shows that the code works; the frames are the independent check.
2. Home walks: no recording with at least 2 strides loses them all; at most 15 % of the strides outside the turns are lost. Fewer strides are expected near a turn, so only strides at least the margin + 1 stride from a reversal count as outside.
3. GPJATK test: every pass criterion of `docs/accuracy-protocol.md` still passes; front cadence and stride-time accuracy are at most 0.01 lower per direction.
4. LIVE test half: coverage falls by at most 5 points per direction.

If all four pass, the value becomes the default and the engine version rises. Otherwise it stays off and the result is reported. Front values keep `FRONT_NOTE` either way.

## Steps run

- 1 Nov 2026, **frames looked at** (c998cb3a, 3a4dc872, 6ecb6ae8, 7534692c, around each reversal): the turns are real, near the camera at about 6.5 s and at the far end at about 12.7 s. So the merged stretches do hold turns. But 7534692c's reversals at 4.9 and 8.0 s are not turns: the owner is walking straight there, and only the 6.5 s one is. Near the camera the torso is cut off during the turn, so one turn gave peak, dip, peak.
- 1 Nov 2026, home walks, the mechanism as it stood: strides crossing a reversal 15 → 0 at every margin; recordings that lose all strides: 0.5 s one, 0.75 s none, 1.0 s two. Rule 1's frames check fails, so reversals must change.
- **Change to how reversals are found, before any test set**: extrema less than `front_reversal_min_pass_s` = 3.0 s apart are one turn, at their middle. 3.0 s comes from these home walks: their passes last about 6 s. Written here before it was run.
- 1 Nov 2026, home walks with that change: strides crossing a reversal 10 → 0 at every margin (the "10" is counted with the merged turns); recordings that lose all strides: 0.5 s one (4e982b5e), 0.75 s none, 1.0 s one (3aacefd6). Strides outside the turns: 0.75 s 291 → 293. Total strides 385 → 342.
- Development, 0.75 s: GPJATK front cadence 0.9713 → 0.9707, stride time unchanged, coverage unchanged. LIVE towards 66 → 64 of 85.
- **Settings frozen: 0.75 s, the only margin that loses no recording.** Chosen on the same home walks as rules 1 and 2, so those two do not test it independently. Frames were looked at for 4 of the walks only, not for every reversal.
- 1 Nov 2026, results:
  - Rule 1, home walks: no stride crosses a reversal; frames of the 4 walks show a turn at each reversal kept. **Holds** (not independent).
  - Rule 2, home walks: no recording lost its strides; strides outside the turns 291 → 293. **Holds** (not independent).
  - Rule 3, GPJATK test (7th use): every front metric identical to the current engine. **Holds**, but these are straight walks, so it shows little about turns.
  - Rule 4, LIVE test half: towards 45 → 42 of 59 (76.3 % → 71.2 %, 5.1 points down), away 45 → 45 of 58. **Fails**: the limit is 5 points.
  - Result: **`front_reversal_margin_s` stays 0 (off)**; engine version stays 0.3.2. The limit is not changed after seeing this result. Stored results were not re-analysed.

## Known limits

- All home walks come from one healthy young adult, in one room.
- The model's day flag does not depend on this alone: stance data is sparse and flags were seen on short walks without merged turns. This fix is not expected to remove it, and no result here shows that it will.
