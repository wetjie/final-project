# Milestone 8: alerts, personal baseline and notifications (fixed 23 Oct 2026, before implementation)

Goal: FYP objective 3 and use cases UC4 (Receive Stroke Risk Alert) and UC6 (View Historical Gait Records & Trends): tell the family when the gait looks abnormal or has changed, without claiming a diagnosis.

Every number below is a **design choice**, set by configuration, not a clinically validated threshold. No alert rule here has been validated on older adults or people before a stroke. Alerts are awareness only: they never diagnose, predict or rule out a stroke, and no alert never means "normal".

## Alert types

| Type | When | Why this rule |
| --- | --- | --- |
| `gait_pattern_flag` | The Random Forest (M4 v2) flags a walk that passed the quality checks. At most one per person per local day. | UC4. The model's external specificity is 0.92 on pooled lab walks, so a single flag is a prompt to look, not a conclusion. |
| `gait_pattern_flag_repeated` | Flags on at least `ALERT_REPEAT_DAYS` (2) different local days within `ALERT_REPEAT_WINDOW_DAYS` (7). Once per window. | The model card asks for a check-in if flags persist over several days. Repeated flags across days are less likely to come from one bad recording. |
| `gait_change` | Today's pooled **cadence** is lower than the person's own baseline by more than 3 baseline SDs **and** by more than the engine's measurement error. At most one per person per local day. | Change from one's own baseline (UC6, and the research gap in FYP1 §2.4.6: trends over time rather than single classifications). |
| `device_offline` | A camera that had been in contact stops (no heartbeat for `DEVICE_OFFLINE_AFTER_S`). Once per offline episode. | A person living alone is not monitored while the camera is down; the family should know. |

### Personal baseline (`gait_change`)

- **Daily values** use the same pooling as the trends endpoint (walks of one local day, weighted by cycles); a day counts only when it is `reliable` (≥ 10 cycles, Commandeur et al. 2024).
- Only `measured` values. Front and side views are kept apart, because front cadence has a bias of up to +4.5 steps/min against mocap (accuracy protocol).
- Real and simulated recordings are kept apart: a simulated day is never compared with a real baseline.
- **Baseline** = reliable days in the `BASELINE_DAYS` (28) days before today. At least `BASELINE_MIN_DAYS` (7) days are needed; until then the status is `building_baseline` and no change alert is possible.
- **Change** = today < mean − max(3 × SD, floor). The 3-SD limit is the usual control-chart limit (Shewhart), not a medical threshold. The floor is the engine's mean absolute cadence error on the GPJATK test set (2.6 steps/min side, 5.5 front-towards; the larger front value is used for front), so a change smaller than the engine's own error never alerts.
- **Only cadence alerts.** It is the only metric in the baseline whose accuracy against mocap was tested and passed (stride and step time are the same information). Stance %, symmetry ratios and stride-time CV are shown in the baseline view as information, but never alert: stance % is coarse, and symmetry and CV were "not evaluable" against the reference. The Random Forest already looks at asymmetry.

## Delivery and recovery

- Every alert is stored as a notification for **each family member linked to the person** (in-app inbox: UC4's alternative flow keeps it in the history even if delivery fails).
- **Deduplication**: each notification has a `dedup_key` (type, person, day or episode), unique per family member, so re-running the checks never sends twice.
- **Push** is a separate channel (`PUSH_PROVIDER`): `none` (default, `push_status` `not_configured`), `log`, or `fcm` (Firebase Cloud Messaging HTTP v1, `app/push_fcm.py`, added 15 Nov 2026). With `fcm` the app registers each phone's token (`POST /api/v1/me/push-token`, removed on sign-out with `DELETE`); a member with no phone registered gets `no_device`, one who switched notifications off gets `muted` (the inbox still has both). Tokens Firebase reports as `UNREGISTERED` are deleted. Failed pushes are retried up to 3 times. The phone shows a short text per alert type that always says "This is not a diagnosis." and never mentions stroke; the full message stays in the app, because cutting it could drop that sentence. Not yet tested on a real phone until that run is recorded here.
- **Failure recovery**: each recording records when its alerts were checked. A sweep (every 5 minutes in the worker, and at start-up) re-checks finished recordings from the last 24 hours that were never checked, checks device status, and retries failed pushes.
- Alerts from simulated recordings or simulated devices are marked `[Simulated]`.

## Message wording

- No "normal", "diagnosis", "risk score" or "stroke detected".
- Flag and change messages end with the public FAST advice: sudden face drooping, arm weakness or speech difficulty means calling 999 at once. The system does not detect these signs.

## Known limits

- No alert rule has been tested on real older adults or on anyone before a stroke.
- The 3-SD rule assumes the baseline days are typical for the person. A slow decline over weeks moves the baseline with it and may never alert.
- A local day is computed in `LOCAL_TIMEZONE` (Asia/Kuala_Lumpur by default).

## Changes to this protocol

- 25 Oct 2026: `gait_pattern_flag` and `gait_pattern_flag_repeated` now come from the **final daily pooled assessment** (one per person, view and day), not from single walks. Single corridor walks are too short for the model, and scoring every walk would flag about a third of healthy people on a given day. Rules and evidence: `docs/m4-daily-protocol.md`.

## Walks left out of the baseline (6 Nov 2026)

The owner's test profile mixes normal walks with the acted walks of the sway tests (`docs/sway-anomaly-protocol.md`): on 4 and 5 Nov the front cadence day values were 114.7 and 118.2 against 96.0-101.9 on normal days, so the acted walks would have entered the cadence baseline. A walk can now carry `excluded_reason` (`monitoring_sessions`, migration `e5c1b7a93d20`): it stays stored and listed, but is left out of day values, day results, the cadence and sway baselines and their alerts. Marked from `sway_home_log.json`: the 20 acted weaving / lurch walks and the 6 same-second duplicate recordings. The profile's recordings were then analysed again with engine 0.3.10 (`training/evaluation/reanalyse_home.py`, no alerts sent; database backup `papa_go.before-baseline-exclude.db`).
- Result (6 Nov 2026): all 91 passing-or-done recordings of the profile analysed with engine 0.3.10 (log `_reanalyse_0310.log`, `results/home_reanalysis.json`): 3 recordings gained strides, none lost. Front cadence day values without the excluded walks: 29 Oct 96.5, 31 Oct 102.2, 1 Nov 98.3, 2 Nov 96.6, 5 Nov 96.9 (4 Nov had only acted walks and drops out). The cadence baseline now has **5 usable days of 7**: 2 more days of normal walking are needed before it judges. Day results of the gait model: 29 Oct flagged (score 0.305, was no flag 0.18), 31 Oct no flag (0.28, was flagged 0.44), 1 Nov and 2 Nov no flag, 5 Nov not assessed (49 strides); the stored 4 Nov result, made only from acted walks, was removed (`reanalyse_home.py` now does this itself). Model flags still send no alerts (`MODEL_FLAG_ALERTS=off`). Backend tests: 126 passed.
