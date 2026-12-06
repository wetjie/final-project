# Two people in view

**Why** (6 Dec 2026): the supervisor asked which person is checked when two people are in view.

**Owner's priority, 6 Dec 2026**: gait for two people can wait. When two people are in view and one of them falls,
the fall must still be found.

## Part 1: the fall check with two people (built 6 Dec 2026, NOT USED)

**Owner, 6 Dec 2026 evening: "不用两个先".** The functions stay in the engine with their simulated tests
(`stability.detect_fall_people`, `pose.person_tracks`), but neither the recording check (`pipeline.possible_fall`)
nor the live check uses them: both check only the followed person, as before. Rule 1 of version 2 was not finished
(stopped with 169 of 238 recordings cached).

**Before**, there were two gaps:
- **Recordings**: the fall check (`stability.detect_fall`) looked only at the person followed. That is the tallest
  person at the start, then whoever is nearest from frame to frame. A person lying down is also not a "person" for
  the people count, because the box must be upright. So a second person who fell was never checked.
- **Live check**: MediaPipe looked for one person per frame (`num_poses=1`).

**Change**:
- `PoseFrame.others` now keeps every other pose in the frame that is not a duplicate of the followed one, whether it
  counts as a person or not.
- `stability.detect_fall_people` links all poses frame to frame by the nearest hips (`pose.person_tracks`). The jump
  limit is the larger of 0.15 picture heights and 1.8 picture heights a second.
- It then runs the shipped §6 detector (`detect_fall`, unchanged) on every person tracked for at least 1 s
  (`fall_track_min_s`). The earliest fall wins.
- If no second pose is ever seen, the result is exactly `detect_fall` (tested).
- The live check (`backend/app/live_fall.py`) now asks MediaPipe for 2 people and uses the same function.

**Rules, written before the results**:
1. **No new false alarms on stored recordings.** Run `training/evaluation/fall_two_people_check.py` on every real
   burst stored locally (238 recordings, the owner's home and test walks, no real falls among them except the staged
   ones). Fails if any recording gets a fall from the new check that the shipped check did not raise, unless that
   recording shows a real fall or sitting on the floor (checked on its pictures and reported). A recording that
   loses a fall is reported too.
2. **Simulated tests**: one standing person and one falling person, at 12 fps and at 1 fps (live). Both standing
   raises nothing. A pose seen for under 1 s is ignored. One person alone is unchanged.
3. **Real test, owed**: two people in the living room in front of the board. One stands or walks, the other falls
   (or sits down on the floor). Also a few rounds where both only walk or sit on a chair. Needs a second person.
   Not run yet.

**Limits**:
- Only 2 people per frame are looked for.
- The system cannot tell who a person is.
- If the two people overlap in the picture, MediaPipe may see only one of them.

## Part 2: gait with two people (built, off)

- **Today**: a recording with a second person in more than 10 % of frames fails `multiple_people`, so no gait
  values are published.
- **`PoseSettings.follow_walker`** (default **off**) looks only at such recordings. It follows the person with the
  longest hip path when:
  - that path is at least 2× the next person's;
  - the two never come within 0.25 picture heights of each other.

  Otherwise the recording still fails.
- The result then carries a warning: another person was in view, the person who walked was analysed, and the
  system cannot tell who a person is.
- **Simulated tests**: `gait_engine/tests/test_follow_walker.py`.
- **Real check, owed before it can be switched on**: about 10 recordings with a second person sitting or standing
  while the other walks, and 5 with both walking. Not recorded.

## Results

- **Version 1, rule 1 FAILS** (6 Dec 2026, about 17:30, run stopped after 5 recordings because it was too slow):
  recording `0412b506` (5 Nov, one person standing at the bedroom door, no fall) got a new fall at 14.69 s that the
  shipped check did not raise. 33 of its 306 frames had a second pose. The pictures show only the owner standing,
  next to a bed with clothes, a bag and pillows, so the second pose is most likely a "ghost" pose on the bed.
  Version 1 is not used.
- **Version 2** (written after seeing `0412b506`, so that recording is not a fair check of it; every other stored
  recording is): a person other than the followed one is checked only after they were an upright person
  (`is_plausible_person`) for at least `fall_track_min_s` (1 s) before the fall. A real second person who falls
  stood or walked first; a pose on furniture does not. The followed person is checked exactly as before
  (`detect_fall` on the original sequence), so nothing found today can be lost. Rule 1 is run on the full cache of
  all 238 recordings (`fall_two_people_check.py cache`, then `compare`).
- **Version 2, rule 1 run in full (6 Dec 2026, about 23:00)**: 238 recordings, 170 with a second pose at some point.
  The shipped check finds a fall in 29, version 2 in 41. **12 recordings get a new fall** (`0412b506`, `4d57d1f6`,
  `7d287cc8`, `b6d03791`, `cfec7603`, `e739d84d`, `e96aeed4`, `efb5318a`, `f16398f1`, `f33d141d`, `f5bac16a`,
  `f6866135`); none loses one; 7 get an earlier fall time. Not counting `0412b506` (seen before version 2 was
  written), 11 new falls remain. Their pictures are not checked yet: unless they show a real fall or sitting on the
  floor, **version 2 fails rule 1** and stays unused. Result file: `training/evaluation/results/fall_two_people_check.json`.
