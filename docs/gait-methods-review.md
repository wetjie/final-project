# Gait method review: GitHub and literature (19 Oct 2026)

**Recommendation:** keep the current design. MediaPipe gives the pose; myogait (Zeni) handles the side view; our still-foot detector handles the front (corridor) view. Change three things that the evidence supports:

1. **Front view: publish only cadence, step time and stride time.** Leave stance %, step-time asymmetry and stride-time variability `unavailable`. Published front-view studies support temporal measures averaged over a walk, but not step-to-step values, variability or asymmetry.
2. **Add Stenum et al.'s front-view method as an independent second detector.** It finds peaks in the vertical distance between the two ankles. Publish only when both detectors agree, the way the frequency check confirmed myogait's cadence in the side view.
3. **Prefer walking *towards* the camera, with the camera at eye level.** Accuracy is better walking towards than away, and better at eye level than from a high mount.

Nothing found justifies switching pose estimator or copying another project's code. Every directly relevant code base is GPL or non-commercial.

## What the evidence says about front-view (corridor) video

| Study | Setup | Reference | Result for the front view |
| --- | --- | --- | --- |
| [Stenum et al. 2024, PLOS Digital Health](https://journals.plos.org/digitalhealth/article?id=10.1371/journal.pdig.0000467) | 44 people post-stroke, 19 with PD, 32 unimpaired; tablet in front of the walkway, walking towards and away; OpenPose | Motion capture | Step-time error **0.05 s** in stroke (limits of agreement −0.09 to 0.10 s), 0.03 s in PD; side view 0.01 s. Step-length asymmetry r = 0.23 (side view 0.89). Walking **towards the camera** is more precise than walking away. Front view recommended only when space rules out a side view, for temporal and speed measures. |
| [Mehdizadeh et al. 2021, JNER](https://pmc.ncbi.nlm.nih.gov/articles/PMC8443117/) | 11 older adults (mean age 85), walking towards and away; cameras at eye level (111 cm) and high (205 cm); AlphaPose, OpenPose, Detectron | Xsens IMUs | Cadence R ≈ 0.97–1.00 for every tracker, height and direction. Step time R ≈ 0.71 at eye level but 0.31–0.48 from the high camera. Step width moderate; **variability (CV) weak and inconsistent**. Advice: temporal measures, averaged over all steps, not step-to-step. |
| [Sabo et al. 2022, IEEE JTEHM](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC9252334/) | 25 adults with PD, 67 walks towards and away; 2D trackers and a 3D one (ROMP) | Zeno walkway | Moderate to strong correlations for step count, cadence, and step-width mean and CV. The automatic heel-strike method **missed short steps**. 2D trackers beat 3D. |
| [Sato et al. 2019, PLOS ONE](https://pmc.ncbi.nlm.nih.gov/articles/PMC6855634/) | Front-view home videos, OpenPose | Side-view cadence of the same walks | Cadence from short-time autocorrelation of a left/right leg-length signal: MAE 6.05 steps/min, R² 0.75. |
| [Malin-Mayor et al. 2023 (Pose2Gait)](https://arxiv.org/abs/2308.11484) | Older adults with dementia walking down a hallway towards a wall-mounted camera | Depth camera | A learned model predicts speed (ρ = .83) and step length (ρ = .60). Step time and step width named as future work. It notes heuristic heel-strike detection is sensitive to pose noise. |

For stroke specifically: in the [Lonini et al. 2022 study](https://karger.com/dib/article/6/1/9/823089/Video-Based-Pose-Estimation-for-Gait-Analysis-in) (8 people post-stroke, side view, against GAITRite), cadence was very good (r = 0.97), stance and double support good (r = 0.93–0.95), and swing time weak (r = 0.4–0.66).

## Front-view event methods found

| Method | Signal | Source | Use for us |
| --- | --- | --- | --- |
| Still foot (ours) | Foot image speed, scaled by torso size; stance when below 30% of its 90th-percentile speed | `frontal.py` | Current method; matches the Taati lab's approach |
| Ankle vertical velocity | Heel strike at 35% of the ankle's peak vertical velocity | Taati lab, [`gait_features_from_pose`](https://github.com/TaatiTeam/gait_features_from_pose) (UHN academic non-commercial licence, so **code not usable**) | Confirms our design choice |
| Inter-ankle vertical distance | Heel strikes at peaks of the left−right ankle vertical difference; which sign means which foot depends on walking direction | Stenum et al. 2024, [`GaitAnalysis-PoseEstimation`](https://github.com/janstenum/GaitAnalysis-PoseEstimation/tree/Multiple-Perspectives) (**GPL-3.0, code not usable**) | **Re-implement from the paper** as an independent cross-check |
| Detrended vertical ankle extrema | Local extrema of the detrended vertical ankle position | Mehdizadeh et al. 2021 | Alternative; similar to the above |
| Leg-length-ratio autocorrelation | Cadence only, no individual events | Sato et al. 2019 | Possible cadence cross-check |
| Learned models (LSTM / CNN on 2D keypoints) | Multi-view training data | Mundt et al. 2024 (ISBS); Pose2Gait | No usable released model and licence found; would need labelled training data |

## Repositories checked

| Repository | Licence | Verdict |
| --- | --- | --- |
| [IDMDataHub/myogait](https://github.com/IDMDataHub/myogait) | MIT | Keep (side view) |
| [janstenum/GaitAnalysis-PoseEstimation](https://github.com/janstenum/GaitAnalysis-PoseEstimation) | GPL-3.0 | Don't copy; re-implement the published front-view method |
| [TaatiTeam/gait_features_from_pose](https://github.com/TaatiTeam/gait_features_from_pose) | Academic, non-commercial | Don't use; read the method only |
| [TaatiTeam/pose2gait_public](https://github.com/TaatiTeam/pose2gait_public) | Non-commercial | Don't use |
| [TaatiTeam/CARE-PD](https://github.com/TaatiTeam/CARE-PD) | MIT (code) | Parkinson's 3D gait dataset and benchmark; possibly relevant to M4 (check the dataset's own licence first) |
| [stanfordnmbl/mobile-gaitlab](https://github.com/stanfordnmbl/mobile-gaitlab) | Apache-2.0, patent pending | Side view; needs OpenPose (non-commercial) and a GPU. Not suitable. |
| [USTP-Biomechanics/IntellEvent](https://github.com/USTP-Biomechanics/IntellEvent) | CC BY 4.0 | Event detection from 3D marker data, not video. Not applicable. |
| [Rahmyyy/GAVD](https://github.com/Rahmyyy/GAVD) | MIT | Already planned for M4 (links to annotated gait videos) |

## Pose estimator

No study found a clear winner among OpenPose, AlphaPose, Detectron and MediaPipe for temporal gait measures. Mehdizadeh et al. 2021: "no tracker was clearly more accurate". MediaPipe stays: Apache-2.0, runs on CPU, and is already validated in this project. OpenPose is non-commercial, so it's excluded anyway.

## Proposed changes (not yet implemented)

| # | Change | Why |
| --- | --- | --- |
| 1 | Front view: stance %, asymmetry and variability → `unavailable` ("not supported for front view") | Evidence supports only averaged temporal measures (Stenum 2024, Mehdizadeh 2021) |
| 2 | Second front-view detector (inter-ankle vertical distance) and an agreement check on step count and cadence before publishing | Independent confirmation; guards against missed short steps (Sabo 2022) |
| 3 | Use walking-towards stretches by default; walking-away only as a fallback, flagged | Walking towards is more precise (Stenum 2024) |
| 4 | Recording guide: camera at eye level, about 1.1–1.5 m, at the end of the corridor | Step time correlates much better at eye level (Mehdizadeh 2021) |
| 5 | Manual heel-strike labelling in the gait viewer (press a key at each heel strike), to validate on the owner's clips | The validation approach used by the Taati lab (manual labels) |

## Gait analysis code on GitHub (video → events → parameters)

The search covered GitHub topic and repository searches, code search for heel-strike detection, and the code linked from the papers above. Only the gait analysis part was compared, not whole systems.

| Repository | Licence | Input | How it finds gait events | Validation | Can we use it? |
| --- | --- | --- | --- | --- | --- |
| [IDMDataHub/myogait](https://github.com/IDMDataHub/myogait) (**in use**) | MIT | 2D video pose (MediaPipe and others) | Zeni (heel/toe relative to pelvis), plus 14 other methods and a consensus | Published; cadence matched our independent check (75.5 vs 74.3) | Yes, already used for the side view |
| [IDMDataHub/gaitkit](https://github.com/IDMDataHub/gaitkit) | MIT | 3D motion-capture markers | 10 methods (BIKE, Zeni, O'Connor, Hreljac, …) | Validated on mocap | Already reachable through myogait as `gk_*`; built for 3D markers |
| [janstenum/GaitAnalysis-PoseEstimation](https://github.com/janstenum/GaitAnalysis-PoseEstimation) | **GPL-3.0** | 2D OpenPose, side **and front** view | Side: ankle vs mid-hip peaks. Front: peaks of the left−right ankle vertical distance | Motion capture, includes 44 people post-stroke (Stenum 2024) | **No copying**; re-implement the published method |
| [TaatiTeam/gait_features_from_pose](https://github.com/TaatiTeam/gait_features_from_pose) | **Academic non-commercial** | 2D pose, hallway **front view** | Heel strike at 35% of peak ankle vertical velocity, or DBSCAN, or manual labels | Zeno walkway (Sabo 2022) | **No**; method only |
| [TaatiTeam/pose2gait_public](https://github.com/TaatiTeam/pose2gait_public) | **Non-commercial** | 2D pose, hallway front view | Learned model predicts speed and step length | Depth camera | **No** |
| [Kaminyou/Movement-Anywhere](https://github.com/Kaminyou/Movement-Anywhere) | **AGPL-3.0** | 2D video | 2D → 3D lifting (VideoPose3D, itself CC BY-NC) + learned models; GPU, Docker | IEEE JBHI 2026 | **No** |
| [Kaminyou/PathoOpenGait](https://github.com/Kaminyou/PathoOpenGait) | MIT | Stereo / depth (ZED) camera | 3D lifting + learned turn detection | IEEE JBHI 2024 | Needs a depth camera; VideoPose3D weights are CC BY-NC |
| [opencap-org/opencap-processing](https://github.com/opencap-org/opencap-processing) `gait_analysis.py` | Apache-2.0 | 3D markers from **2+ cameras** | Heel relative to pelvis in a gait-aligned frame | OpenCap validation papers | Clean code, but needs 3D; not for one camera |
| [stanfordnmbl/mobile-gaitlab](https://github.com/stanfordnmbl/mobile-gaitlab) | Apache-2.0, patent pending | 2D OpenPose, side view | CNN predicts gait parameters directly | Nature Comms 2020 (cerebral palsy) | Needs OpenPose (non-commercial) and a GPU |
| [sarweshshah/gait_analysis](https://github.com/sarweshshah/gait_analysis) | MIT | MediaPipe | Minima of ankle image *y* + velocity percentile | None found | Weaker heuristic; nothing to gain |
| [Manisharan28/Physiosis](https://github.com/Manisharan28/Physiosis) | Apache-2.0 | MediaPipe, live | Frame-to-frame heel *y* threshold | None | No; naive |
| [freemocap/freemocap](https://github.com/freemocap/freemocap) | AGPL-3.0 | Multi-camera 3D | (Analysis in separate repos) | — | No (AGPL, multi-camera) |
| Small MediaPipe repos without a licence (e.g. martaglezgarcia/mediapipe-gait-analysis, igait-niu/igait-gait-cycle-detection, hasnaafathy00/AI-Clinical-Gait-Analysis-Pro) | **none = all rights reserved** | MediaPipe | Ad-hoc | None | No |

### Test: myogait's event methods on our real-person fixture (19 Oct 2026)

These are the stored landmarks of the beach clip (`tests/fixtures/beach_walk_pose.npz`). The independent cadence reference is the frequency of the ankle-separation signal: **74.3 ± 3.4 steps/min**.

| Method | Cadence (steps/min) | Cycles | Passes myogait's plausibility check |
| --- | --- | --- | --- |
| **zeni (our choice)** | **75.5** | 20 | **yes (0 issues)** |
| crossing | 73.7 | 8 | no (4) |
| gk_bike | 68.7 | 14 | no (6) |
| gk_ensemble | 62.5 | 5 | no (3) |
| gk_zeni | 93.3 | 26 | no (4) |
| oconnor | 94.8 | 26 | no (7) |
| velocity | 162.5 | 44 | no (19) |
| gk_oconnor | 208.0 | 46 | no (48) |
| gk_hreljac | 230.8 | 42 | no (57) |
| event_consensus (zeni + oconnor + crossing) | 75.5 | 20 | yes |

On this one clip, only Zeni matches the reference and passes the check. The consensus gives the same events as Zeni.

### Conclusion

- **Side view:** no permissively licensed code beats what we use (MediaPipe + myogait Zeni).
- **Front view:** the published, validated code (Stenum, Taati lab) is GPL or non-commercial. The best permitted route is the one already taken: our own implementation, plus re-implementing Stenum's published front-view method as a cross-check (proposed change 2).
- The five proposed changes above are unaffected by this survey.

## Reviewed on request: [Cxdostoyevsky/papa_go](https://github.com/Cxdostoyevsky/papa_go) (19 Oct 2026)

A Timed Up and Go (TUG) gait module in Chinese, built on MediaPipe: stand up, walk 3 m, turn, walk back, sit down. Python, last pushed 2025-07-23, **no licence**, so all rights are reserved. Read only; nothing was copied.

| Part | How it works | Assessment |
| --- | --- | --- |
| Step count (`_count_steps`) | Peaks of −ankle *y* (foot highest in the image) per foot, threshold 0.5 × std, at least 5 frames apart, over the **whole** recording | Includes sitting, standing and turning; a 5-frame minimum spacing (0.17 s) lets noise count as steps. No validation. |
| Cadence (`_calculate_step_frequency`) | `steps / total_time * 30` | **Bug**: steps per minute should be × 60. The time base also includes the non-walking phases. |
| Stride length (`_calculate_stride_length`) | `12 m / step count` (the comment says 6 m) | **Assumes a fixed distance**, and the code and comment disagree. Under our rules this would be an invented value, not a measurement. |
| Sit / stand / walk state | Hand-set score thresholds on knee angle (<120° sitting, >160° standing), hip–knee distance and speed | Plausible idea; thresholds not validated; depends on view. |
| TUG phases | Stand-up / sit-down transitions from nose and hip vertical trajectories | **The one useful idea**: TUG time is a clinical mobility test. It doesn't fit passive PIR monitoring, though, because the person must perform the test. |
| Health / risk score | Combined score → low / medium / high risk | Not compatible with our medical-safety rules (no validated thresholds). |
| `TUG-pose/boxmot/` | Vendored copy of BoxMOT | BoxMOT is **AGPL-3.0**. |
| `data_simulator.py` | Generates synthetic landmarks for demos | Results from it must be labelled simulated. |

**Verdict:** don't reuse it. It has no licence, contains an AGPL dependency, and has a cadence bug and an assumed stride length. Papa Go v2 already covers its gait parameters with validated methods (myogait Zeni for the side view) and honest `unavailable` labels. A possible future feature is an optional, user-initiated TUG mode (time to stand, walk, turn, sit), designed and validated separately.
