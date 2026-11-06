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
