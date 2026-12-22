# Sway alert before the personal baseline exists: a default floor, adjustable in the app (written 29 Nov 2026, before any run)

## Why

Owner (29 Nov 2026): until the personal sway baseline exists (algorithm 2, `sway_anomaly`: at least 40 walks from at
least 5 earlier days), nothing can alert on sway. Use a **default value** first: a walk above it raises the alert;
once the personal baseline exists, follow the personal baseline. The family can **change the default value** and
**choose whether to be notified** in the app (option A4 of the 29 Nov discussion).

Already known, so the rule is written knowing it: a population baseline for algorithm 2 failed on 6 Nov
(`docs/starting-rules-protocol.md` rule 2: GPJATK threshold 12.98, 0 of 20 acted walks flagged). A4 instead uses
algorithm 1's existing **healthy floor**.

## The default value

- Measure: `peak_sway` of a walk (algorithm 1, `gait_engine/stability.py` `trunk_sway` per stride, the walk's highest
  stride after the turn margin; front view only; torso lengths), as already stored for every analysed front walk.
- Default floor: **0.2177 torso lengths**, the 99th percentile of `peak_sway` over the GPJATK development front walks
  (healthy adults), frozen 28 Oct 2026 (`training/evaluation/sway_peak_reference.py`,
  `docs/sway-alert-protocol.md`). Limitation stated there: only 17 GPJATK walks had enough strides, so it is close to
  the highest of 17 values, a rough reference. It is not re-chosen here.

## Rule

- A real front walk with a `peak_sway` above the person's floor raises `sway_change` (with `details.rule =
  "default_floor"`) **only while the personal baseline does not exist yet** (fewer than 40 baseline walks or fewer than
  5 days for that camera placement). From the first walk that has a personal baseline, only algorithm 2 decides, as now.
- Floor per person: the default 0.2177 unless the family has set another value in the app. The value the alert used
  is stored with the alert.
- Notification per family member: a switch "notify me about sway before the personal baseline is ready" (default
  **on**). Off = the alert is still recorded in the inbox but not pushed.
- `SWAY_ALERT` still gates both (off until the real test passes and the owner and supervisor agree).
- Alert text: says the comparison is with a general healthy value because no personal baseline exists yet, so it is
  less certain; not a diagnosis.

## App settings (UI, to be designed with the owner before it is built)

- Per person: "Sway alert level before the baseline" with the default shown, reset to default, and the measure's unit
  explained. Accepted input range only to catch typing errors (0.05-1.00 torso lengths); not a clinical range.
- Per family member: the notify switch above.
- Backend: the floor is stored on the person (`elderly_users`), the switch in the member's settings; both need a
  database migration.

## Check, written before it is run (all must hold before the rule may be switched on)

Data: the sway-test profile's stored front walks (engine 0.3.20), `peak_sway` as stored; acted walks from
`backend/instance/sway_home_log.json`.

1. **False alarms**: among the owner's normal front walks with a `peak_sway` (all days, not excluded), at most
   **1 in 64** (about 1.6 %, the same rate as the personal detector's rule 1) above 0.2177.
2. **Detection** (all acted walks have been seen, so reference only): how many of the 20 acted walks have a `peak_sway`
   above 0.2177; reported per kind (weaving, lurch).
3. Reported: the distribution of normal `peak_sway` (median, 95th percentile, highest), so the family's choice of a
   value can be explained.

If check 1 fails, the default floor is **not** used as an alert; the settings are not built for it, and the owner
decides between A1 (an earlier personal baseline) and A3 (showing the baseline's progress only). Nothing is tuned after
seeing the result.

## Result (29 Nov 2026, run once on the local database, sway-test profile, engine 0.3.20)

1. False alarms: **6 of 87** normal front walks have a `peak_sway` above 0.2177 (**6.9 %**; the limit 1 in 64 allows
   1.4 walks). **Fails.**
2. Detection (reference, all seen): weaving **8 of 8** above (0.272-0.672), lurch **0 of 10** (0.083-0.165).
3. Normal `peak_sway`: median 0.141, 95th percentile 0.222, highest 0.783.

**Reading: the default floor is not used as an alert**; the app settings are not built for it. The floor sits at
about the 95th percentile of this healthy adult's own walks, so about 1 walk in 15 would alert, and a single-stride
lurch does not raise the per-stride peak at all. The owner chooses between A1 (an earlier personal baseline) and A3
(show the baseline's progress only). Nothing was tuned.
