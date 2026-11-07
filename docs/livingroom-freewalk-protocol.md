# Living room: detect however the person walks (written 5 Nov 2026, before any recording)

## Goal

The supervisor's requirement, as the owner reports it (5 Nov 2026): in a living room the system must detect the person's walking however they walk. Agreed meaning (owner, 5 Nov 2026): **detected** = the recording passes the quality check and the system publishes gait timing (at least cadence). It does not require every metric to be accurate; accuracy is covered by `docs/accuracy-protocol.md`.

## Recordings

- Profile "Living-room free-walk test (owner, from 5 Nov)" with its own camera key (viewer launch entry `gait-viewer-freewalk`), so these walks never enter the sway test or its baselines. Same height (173 cm) and camera angle (40°) as the sway profile.
- Computer camera first (the ESP32 is on hold); the same test with the ESP32 later.
- 30 recordings, 20–30 s each, walking naturally, logged by order, 5 per kind:
  1. straight towards / away from the camera (reference);
  2. diagonal, about 45° to the camera;
  3. across the room, side-on to the camera;
  4. curved, or around furniture;
  5. stop and go (walk, stand 2–3 s, walk on);
  6. chair in view, starting far from the camera (at the door).
- A recording that goes wrong (fall, wrong kind, double recording) is logged as excluded with the reason and recorded again.

## Pass

At least **24 of 30 (80 %)** detected with the engine as it is when the recordings are made. Each kind is reported on its own; a kind with fewer than 3 of 5 detected is a named weakness even if the total passes. Changes made afterwards to reach the target are written here first and then checked on **new** recordings of the failing kinds, never only on these.

## Results
- 5 Nov 2026 19:26, first free walk (`4e40b206`, 36.5 s, 20.5 fps, small room): **detected** (front view, 12 cycles, cadence 87.5 confirmed by still-foot 91.1). Measured: four front stretches (6.7–10.3, 14.4–17.6, 23.7–29.6, 31.1–35.4 s). Not measured: two stretches walked across the picture (around 2.4 and 12.2 s), because the view is decided once per recording and these were side-on; too close to the camera (19.5–21.9 s); standing and turning (rightly).

## Change 1, mixed views (written 5 Nov 2026, before it was run)

`mixed_view_strides` (off until it passes): in a recording decided as front view, stretches walked **across** the picture are found and measured with the side method, and their strides join the front strides. A side stretch: whole body in the picture, the hip midpoint moving sideways at at least 0.25 body heights per second (1 Hz low-pass), the hips side-on (hip width / femur at most sin(20°), the side view's own limit), lasting until the hip has travelled at least 0.5 body heights (the side view's own minimum). Each stretch is measured alone with the side method (myogait Zeni); cadence, stride time and step time are then taken from the median of all strides, front and side, as the front view already does. Other metrics stay from the front method. A warning names the number of side strides.

Pass rule: GPJATK development front and side timing accuracy not lower by more than 0.005 and coverage not lower; the owner's home front recordings: no recording loses strides and no cadence moves by more than 1 step/min; the free walk `4e40b206` gains strides and its side-stretch cadence is within 10 % of its front-stretch cadence (they are the same person walking the same way); the 19 pilots: no recording that passes loses its pass or strides.
- 5 Nov 2026, change 1 on `4e40b206`: three side stretches found (1.3–2.7, 5.1–6.3, 10.5–12.7 s); only the 2.2 s one gave strides (2: 1.02 and 1.27 s), the others are too short for the side method's two cycles. Strides 12 -> 14, cadence 87.5 -> 91.3. Side-stretch cadence ~105 vs front ~88 steps/min, 19 % apart: **fails** the 10 % rule. In a small room a crossing lasts 1–2 s, enough for 1–2 strides only; one recording cannot tell a method error from noise. Stays off.
- 5 Nov 2026: chair change (placement-protocol.md, eleventh change) also failed; the free-walk engine stays at 0.3.9 with mixed_view_strides off.
- 6 Nov 2026, a second mixed recording (owner pointed to it): `viewer_2026-10-26_6uj94c07/7babad51` (24 Oct living room, 18.9 s, 15 fps), found with `training/evaluation/mixed_scan.py`: front walking 4.5 s and one stretch across the picture 3.8-6.5 s. Today (mixed view off) it is measured as front: 4 strides, cadence 84.7 (confirmed by autocorrelation 86.5). With change 1 on: 6 strides; the 2 side strides are 1.22 and 1.32 s (about 94 steps/min) against front strides 1.35-1.53 s (about 84): **12 % apart**, over the 10 % rule again, in the same direction as `4e40b206` (side faster, 19 %). Two recordings agreeing in direction may be a real habit (walking across the room faster than towards the camera, which ends each stretch close to it) or a bias of one method; the owner's count on the video decides. Change 1 stays off.
- 6 Nov 2026, owner's count on `7babad51`: across the picture 3.8-6.5 s **4** foot contacts; front 7.0-10.5 s **6**. Engine: side stretch (myogait) contacts 4.35, 4.88, 5.57, 6.19 s = **4, the same**; front contacts in the window 7.46, 8.05, 8.81, 9.46, 10.20 s = **5** (one missed; no step gap near 2 steps, so the miss is at an end of the window). So both methods find the contacts the owner sees, and their steps differ in the walking itself: about 0.61 s across the room against about 0.68 s towards the camera. The 12 % difference here is the owner's walking, not a method error. Change 1's rule (side cadence within 10 % of front cadence) assumed one speed in both parts, which this recording contradicts. That rule is not changed now (it was fixed before the run); a future version must be checked against the owner's counts on each part instead, written before it runs, on new free-walk recordings.

## Change 1, version 2: checked against the owner's counts (written 6 Nov 2026, before it is run)

Why: version 1's rule compared the side-stretch cadence with the front-stretch cadence of the same recording (within 10 %), assuming one walking speed. On `7babad51` the owner's counts showed both methods find the contacts and the owner walks faster across the room than towards the camera (steps about 0.61 vs 0.68 s), so that comparison cannot tell a method error from real walking. The method stays exactly as in version 1 (`mixed_view_strides`); only the check changes. It stays off until this check passes.

Pass rule:

1. **Existing recordings, no counts needed** (can run now): with `mixed_view_strides` on, against off, on the same engine (0.3.11) and cached poses: no recording of the 110 (91 home front recordings, 19 pilots) loses strides or its pass; GPJATK development front and side timing accuracy not lower by more than 0.005 and coverage not lower. Cadence changes are reported (they may be real, as above).
2. **New recordings, owner's counts**: the living-room free-walk recordings of this protocol (30 walks, 6 kinds), recorded after this rule. For every side stretch that gives strides, and for one front stretch of the same recording, the owner counts foot contacts on a clip whose window is taken from the engine's stretch times before counting; the owner is not told the engine's count. A stretch agrees when the engine's contacts are within 1 of the count. Pass: at least **80 %** of the side stretches agree, and the front stretches agree at least as often with the change as without it.
3. The two recordings already seen (`4e40b206`, `7babad51`) are reported but do not count toward rule 2.

If rule 1 or 2 fails, `mixed_view_strides` stays off and the reason is recorded here.
- 6 Nov 2026, version 2 **rule 1 passes**: with `mixed_view_strides` on, the 110 cached recordings (91 home front recordings and 19 pilots, without and with the tiles) are unchanged (strides 1266 -> 1266 and 1396 -> 1396, none fewer; none has a side stretch long enough for strides), and GPJATK development is identical in every view and metric (`_mixbase.log` vs `_mixon.log`; front cadence 0.970, side 0.969). Rule 2 waits for the new free-walk recordings; the change stays off until then.
