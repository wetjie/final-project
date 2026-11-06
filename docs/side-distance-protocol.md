# Side view: stride length and walking speed (written 2 Nov 2026, before any change was run)

## Why

The owner asked to strengthen the side view. Side timing is already good on GPJATK (cadence and stride time accuracy 0.97–0.98, development and test). The weak part is distance, both from myogait 0.9.1 (`analysis.step_length`, `analysis.walking_speed`):

| GPJATK side | development (94) | test (78) |
| --- | --- | --- |
| stride length | 0.843, bias -0.138 m | 0.854, bias -0.165 m |
| walking speed | 0.823, bias +0.157 m/s | 0.823, bias +0.158 m/s |

Stride length = the two inter-ankle steps at heel strike x a pixel-to-metre scale from the thigh (hip-knee pixels = 0.245 x height). Speed = mean step x myogait's own step frequency, from myogait's cycles, not from the engine's cycles. So speed and stride length disagree in sign: they cannot both be right.

## Changes (each off until it passes)

1. `side_speed_from_stride`: walking speed = the engine's stride length / the engine's stride time (the identity speed = stride length x stride frequency, with the validated timing).
2. `side_scale`: the pixel-to-metre scale from `"femur"` (myogait, today), `"torso"` (shoulder-midpoint to hip-midpoint = 0.288 x height, Winter 2009, as the front view uses) or `"mean"` of the two.

No fixed correction factor is allowed (it would be fitted to GPJATK's actors and cameras).

## Pass rule

- Chosen on the GPJATK **development** split only: side stride length and speed accuracy must rise, coverage must not fall; the side timing items must not change (these changes do not touch timing).
- Then the GPJATK test split (11th use) once: the chosen setting must not lower side stride length or speed accuracy by more than 0.005, all criteria of `docs/accuracy-protocol.md` that pass today must still pass, and front results must be identical.
- The 3 stored side-view home recordings have no reference; they are only reported.

## Results

- 2 Nov 2026, GPJATK development (side, 94 walks): today stride length 0.843 (bias -0.138 m), speed 0.823 (+0.157 m/s). Speed from stride with the thigh scale: speed 0.877 (-0.075). Torso scale: stride length 0.744, speed 0.765. Mean scale: 0.805, 0.835. Timing and front results unchanged in all four. Chosen: `side_speed_from_stride` with `side_scale = "femur"`; the torso and mean scales make both values worse and are not used.
- GPJATK test split (11th use): side speed 0.823 -> **0.901** (bias +0.158 -> -0.072 m/s); stride length, timing and stance identical; front rows identical; every criterion that passed still passes. **Passes; on by default, engine 0.3.8.**
- Not solved: side stride length stays about 0.14–0.17 m short (accuracy 0.84–0.85). The thigh scale is the best of the three tried; no correction factor is allowed.

## Second change (written 2 Nov 2026, before it was run)

Side stride length stays ~0.15 m short. myogait measures each step as the ankle gap at its own heel-strike frame; a strike found a little early catches the front foot before it is fully forward. Step length is the largest front-back gap between the feet at foot contact, so `side_step_window_s` (0 = myogait, today): each step = the largest ankle gap within this many seconds of each of the engine's own (label-free) foot strikes, times myogait's thigh scale; stride length = 2 x the mean step; speed = stride length / stride time as before. Windows tried on the GPJATK development split only: 0.04, 0.08, 0.12, 0.16 s. Same pass rule as above (12th use of the test split for the best window only). No correction factor.

- 2 Nov 2026, second change, GPJATK development (side): stride length 0.843 (bias -0.138 m) -> 0.862 (0.04 s), **0.870 (+0.022, 0.08 s)**, 0.866 (0.12 s), 0.865 (0.16 s); speed 0.877 -> 0.889, 0.886, 0.871, 0.865. Timing and front unchanged in all. Chosen: 0.08 s (best stride length; both values rise).
- GPJATK test split (12th use): side stride length 0.854 -> **0.914** (bias -0.165 -> -0.018 m), speed 0.901 -> 0.909 (bias -0.072 -> +0.058 m/s); timing, stance and front identical. **Passes; `side_step_window_s = 0.08`, engine 0.3.9.**

- 4 Nov 2026, side right-stance coverage (development 0.80 at 25 fps, 0.76 at 12 fps) looked at: 7 walks have timing but no right stance, 3 no left; all have 3–5 cycles, and the missing side is the leg farther from the camera, hidden behind the near one, so its toe-off is not seen and the value falls outside 35–80 % and is not published. Filling it from the near leg would assume symmetry (made-up data, and it would hide asymmetry), so nothing is changed.
