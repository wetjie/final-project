# Field check in the owner's corridor (fixed 22 Oct 2026, before any field data)

The motion-capture check (`docs/accuracy-protocol.md`) used healthy adults in a lab at 25 fps. This check asks a different question: **does the corridor camera (ESP32, or a phone in its place) still reach 80 % in the real corridor?** As before, the rules are fixed here before any recording is made.

## What you need

- The corridor camera (the ESP32 once flashed; until then, a phone placed where the ESP32 will be).
- A second phone on a stand or a shelf, **side-on to the corridor**, filming the whole walk. It must be about level with the hips and far enough back that head and feet stay in the picture; keep the corridor running across its frame.
- Optional: someone counting heel strikes per pass.

## Recording (5–10 passes, more is better)

1. Start the side phone recording. Film **each pass as its own clip**, or note the start and end time of each pass.
2. Walk the corridor normally, straight towards or away from the corridor camera, **6–8 steps per pass**. Turn at the end as usual; turns are cut out automatically.
3. One person in view. Normal lighting. Normal shoes.
4. For the ESP32: each PIR burst is one recording on the backend. After it is analysed, save its result:

   ```
   curl.exe -s -H "Authorization: Bearer <token>" http://<PC-IP>:5000/api/v1/recordings/<id> -o rec_01.json
   ```

   The frames themselves are deleted after analysis (privacy); the saved result is enough.
5. Optional manual count: count the heel strikes in the pass and time from the first counted strike to the last (stopwatch, or from the side video).

Then write `passes.csv` next to the files:

```
pass,camera,reference,steps,seconds
1,rec_01.json,side_01.mp4,,
2,rec_02.json,side_02.mp4,8,5.1
```

and run:

```
cd training/evaluation
python field_compare.py <folder>/passes.csv --height-cm <height>
```

## How it is scored (fixed)

- **Reference A, main**: the side-phone video, analysed by the side-view method. That method passed the motion-capture check: cadence, stride and step time 97–98 %, stance 94 %. A reference that is itself about 2–3 % off adds that error, so this check is slightly **stricter** than reality, not looser.
- **Reference B, optional**: the manual count, for cadence and step time only. A stopwatch over 5 s is about ±0.2 s, so it is a sanity check, not the main score.
- Same formulas as the lab check: accuracy = 1 − |camera − reference| / reference; coverage = the passes where the camera published a value.
- **Pass**: for cadence, stride time and step time, mean accuracy ≥ 80 % and coverage ≥ 80 % against reference A, over at least 5 passes. Stance % is reported but does not decide pass/fail, because side-view stance itself runs about 4 points low.
- Results are reported whatever they are. Per-pass files describe a person, so they stay local; only the summary goes into the report.

## What it shows and what it does not

- If it passes: the corridor camera agrees with a validated method in the real corridor, with the real camera, for one person.
- It does **not** show accuracy for older adults or for stroke, and it is one person and one corridor. Say so wherever the result is quoted.

## Changes to this procedure

(none yet)
