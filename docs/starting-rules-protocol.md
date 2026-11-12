# Starting rules: alerts before the personal baseline exists (written 6 Nov 2026, before the code)

## Why

The personal rules need history: the cadence baseline 7 reliable days, the sway baseline 5 days and 40 walks (`docs/m8-protocol.md`, `docs/sway-anomaly-protocol.md`). Until then nothing alerts. The owner's idea (6 Nov 2026): for the first days, compare with **healthy people in general**, then hand over to the personal rules. Only the measures the camera gets right are used: cadence (front-view accuracy about 0.97) and the sway score (passed its real test). Stance %, stride-time variability and asymmetry are not used: they made the gait model flag a healthy adult at home (`docs/home-baseline-protocol.md`).

## Rule 1: cadence

- Active for a person and view only while their cadence baseline is `building_baseline`; it stops for good once the personal baseline judges.
- A day's pooled cadence (reliable: at least 10 cycles, as the personal rule) alerts when it is below the **5th percentile of healthy people of about the same age** minus the engine's own cadence error (`CADENCE_ERROR`: 5.5 steps/min front, 2.6 side). The percentiles are the gait model card's norms (`training/models/gait_rf_v2.card.json`: Van Criekinge 2023 able-bodied adults and Schreiber & Moissenet 2019 healthy adults at five speeds; per age band). Without an age, the middle band is used, as the model's explanations do.
- **Known limit, stated before testing**: up to age 70 the 5th percentile is about 70 steps/min (the healthy slow walkers are in those bands), so the rule fires only on very slow walking; for 75-85 it is about 98-102 (few people, no slow walkers), so an older person who walks slowly at home could be alerted although healthy. Neither band was built from home walking.

## Rule 2: sway (after rule 1)

- Active while the personal sway baseline is not ready. The walk's sway score is computed against a **population baseline**: the frozen detector's windows on the GPJATK development front-view walks (healthy adults, lab), threshold = the highest score among those walks, as the personal rule.
- Known limit: lab walks (straight, longer, other cameras) are not home walks; the check below decides.

## Check (before either rule may be switched on)

- **False alarms**, on the owner's real home walks (healthy adult): rule 1 on the 5 normal days (no age, and again as if aged 80 to show the limit above); rule 2 on the 64 normal front walks. Allowed: no day for rule 1; at most 1 walk in 64 for rule 2 (as the personal test, 1 in 55).
- **Detection**: rule 2 on the 20 acted sway walks, at least 8 of 10 per round as the personal test. Rule 1 cannot be tested for detection with the walks we have (none is slow); it needs a recorded slow-walking day.
- A rule that passes stays **off** by default (`STARTING_RULES`) until the owner and supervisor agree, like the other alerts. Alert text: compared with healthy people in general because no personal baseline exists yet, so less certain; not a diagnosis; the FAST advice.

## Results
- 6 Nov 2026, **rule 1 (cadence)**, false alarms on the owner's 5 normal front days (96.5, 102.2, 98.3, 96.6, 96.9 steps/min): without an age the middle band (55) gives 70.2 - 5.5 = 64.7, **no day flagged**. As if aged 80: 101.9 - 5.5 = 96.4, still no day flagged, but the three slowest days clear it by only 0.1-0.5 steps/min, so an older person walking a little slower at home would be alerted (the limit stated above). Detection: not testable with the walks we have (none slow); needs a recorded slow-walking day.
- 6 Nov 2026, **rule 2 (sway)** (`sway_population.py`, log `_sway_population.log`): population baseline from 93 GPJATK development front walks (963 windows), threshold **12.98**. Owner's 64 normal walks: **0 flagged**. Acted sway walks: **0 of 20 flagged** (weaving 4.6-10.5, lurch 2.1-11.0). Lab walks of 16 different people spread the features much more than one person's home walks, so a population threshold is far above what an unsteady walk reaches against it. **Rule 2 fails detection** and is not built. Only the personal sway baseline can see these walks.
