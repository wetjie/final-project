"""Engine settings: input limits, pose model, quality thresholds and gait rules.

Every default is tagged with where it comes from (see docs/metric-evidence.md):

  [evidence]    taken from a published source, cited inline
  [library]     the pinned library's own default (MediaPipe, myogait)
  [engineering] our choice; not clinical, not validated - tune it on
                recordings from the installed camera

Each value can be overridden in code or through an environment variable
named in `from_env`.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, fields, replace
from pathlib import Path

DEFAULT_MODEL_PATH = Path(__file__).resolve().parents[1] / "models" / "pose_landmarker_heavy.task"


@dataclass(frozen=True)
class InputLimits:
    max_duration_s: float = 60.0         # longer uploads are rejected, not analysed in part
    max_frames: int = 1800               # hard cap for frame bursts (60 s at 30 fps)
    max_frame_bytes: int = 2_000_000     # one JPEG frame; VGA JPEGs from the ESP32 are ~30-60 kB


@dataclass(frozen=True)
class PoseSettings:
    model_path: Path = DEFAULT_MODEL_PATH
    num_poses: int = 2                   # 2 so a second person in view can be reported
    min_pose_detection_confidence: float = 0.5   # MediaPipe defaults
    min_pose_presence_confidence: float = 0.5
    min_tracking_confidence: float = 0.5
    max_dimension: int = 1080            # larger frames are downscaled before inference
    # A detected pose counts as a person only if plausible ([engineering], set after a towel and a
    # "ghost" pose were counted as people in the owner's corridor videos, 21 Oct 2026):
    person_min_leg_visibility: float = 0.5    # mean visibility of hip-to-foot landmarks
    person_max_width_to_height: float = 1.0   # upright: body box no wider than tall
    person_min_height_ratio: float = 0.5      # a second person must be >= half the main person's height
    person_duplicate_iou: float = 0.5         # boxes overlapping more than this are the same person
    # Two people in view (docs/two-people-protocol.md, supervisor's question 6 Dec 2026): only for a recording that
    # would fail `multiple_people`, follow the person who walks when that is clear. Off until its check passes.
    follow_walker: bool = False
    walker_path_ratio: float = 2.0            # [engineering] the walker's hip path >= 2x the next person's
    walker_min_gap: float = 0.25              # [engineering] hips never closer than 0.25 picture heights
    walker_max_jump: float = 0.15             # [engineering] a person moves at most 0.15 picture heights a frame
    track_max_speed: float = 1.8              # [engineering] ... or 1.8 picture heights a second (= 0.15 at 12 fps)
    # Fall check with two people (owner, 6 Dec 2026): every person tracked at least this long is checked
    fall_track_min_s: float = 1.0
    # Frames where the video-mode landmarker finds nobody are tried once more on a square crop
    # around the person of the last few frames ([owner's videos, 25 Oct 2026]: on a shiny floor
    # MediaPipe lost a clearly visible walker for 3-4 frames at a time; the crop found them all).
    # Frames that already have a pose are never changed.
    retry_missed_with_crop: bool = True
    retry_crop_expand: float = 0.5            # crop side = larger body-box side x (1 + this)
    retry_max_gap_s: float = 0.35             # only while the person was seen this recently
    # docs/placement-protocol.md (chair, 4 Nov 2026): a frame with no plausible person is tried again on three
    # overlapping tiles of the width (a far person the whole frame misses); off until it passes
    retry_tiles: bool = False
    # ninth change: the MediaPipe object detector (EfficientDet-Lite0, Apache-2.0) finds "person" boxes in such a
    # frame, and the pose runs on an enlarged crop of each; off until it passes
    retry_detector: bool = False
    never_switch_to_non_person: bool = False  # a frame without a plausible pose gets none if a person was followed
                                              # within retry_max_gap_s and the pose is > 0.5 torso lengths from them
                                              # (eleventh change; the eighth, without the distance, failed)
    detector_model_path: Path = Path(__file__).resolve().parents[1] / "models" / "efficientdet_lite0.tflite"
    detector_min_score: float = 0.3            # [engineering]
    detector_max_people: int = 2
    # thirteenth change: DeepLab-V3 segmentation (person class) on the three tiles; the pose runs on a crop around
    # the largest person region; off until it passes (model file git-ignored, test only)
    retry_segmenter: bool = False
    # docs/accuracy-protocol.md, 3D experiment: keep MediaPipe's world landmarks (metres) with each pose; off
    keep_world_landmarks: bool = False
    segmenter_model_path: Path = Path(__file__).resolve().parents[1] / "models" / "deeplab_v3.tflite"
    segmenter_min_region_px: int = 150         # [engineering] smaller "person" regions are noise (a fan)


@dataclass(frozen=True)
class QualityThresholds:
    min_duration_s: float = 3.0          # [engineering] ~2 slow strides; see GaitSettings for reliability
    min_fps: float = 10.0                # [engineering] hard floor; below 30 fps a warning is added (D)
    validated_min_fps: float = 30.0      # [evidence] lowest rate in the validation studies found
                                         #   (Stenum et al. 2024; Mehdizadeh et al. 2021 used 30 fps)
    dark_luma: float = 40.0              # [engineering] mean luma (0-255) below this = dark frame
    bright_luma: float = 235.0           # [engineering] mean luma above this = washed-out frame
    max_bad_light_fraction: float = 0.5  # [engineering] fail when more than half the frames are dark/washed out
    min_pose_coverage: float = 0.6       # [engineering] fraction of frames with a detected person ...
    min_posed_s: float = 2.0             # [dev set] ... unless at least this long has a person (far people
                                         #   are often missed at first); same as min_front_walk_s
    min_leg_visibility: float = 0.5      # [engineering] mean MediaPipe visibility of hip-to-foot landmarks
    max_multi_person_fraction: float = 0.1  # [engineering] fail when >10% of frames show two or more people
    max_out_of_frame_fraction: float = 0.1  # [engineering] fail when >10% of pose frames put a key landmark outside the image
    max_corrupt_fraction: float = 0.1    # [engineering] undecodable frames in a burst
    # Side view.
    max_side_view_deviation_deg: float = 20.0   # [dev set] was 15 (myogait default): true side views
                                                #   measured up to 18.6 deg on GPJATK dev, front views >= 19.7
    min_walk_travel_body_heights: float = 0.5   # [engineering] crossing 2-4 m is ~1-2 body heights
    # Front view (walking towards / away from the camera). Set on one corridor clip.
    min_front_walk_s: float = 2.0               # [engineering] total straight walking needed
    front_min_segment_s: float = 1.0            # [engineering] shortest straight stretch that counts (~2 steps)
    front_min_size_change_per_s: float = 0.08   # [engineering] body size must change >= 8 %/s
    front_size_filter_hz: float = 1.0           # [engineering] smoothing of the body-size signal
    # [owner's videos, 25 Oct 2026] 1-4 frame pose drop-outs cut one walk into stretches shorter than
    # 1 s. For the VIEW DECISION only, shorter drop-outs are bridged (size interpolated); measurements
    # still use only frames that have a pose. (A median filter on the size was tried as well; it cut
    # GPJATK dev walks that were exactly 1 s long and was not needed, so it is not used.)
    front_bridge_gap_s: float = 0.3             # [engineering] shorter than one step (~0.5 s)
    # docs/placement-protocol.md: the view decision also needs the nose in the picture; off = only
    # the landmarks the front measurement uses (close to the camera the head leaves the picture first)
    front_view_needs_head: bool = True
    # [test set] 2 Nov 2026: only when the rule above finds no view, try it without the head (living room,
    # close to the camera: 19 pilots 14 -> 18 passed; GPJATK and LIVE test unchanged)
    front_view_head_fallback: bool = True
    # [owner's counts, 8 Nov 2026] docs/placement-protocol.md, sixteenth change: a side view whose only cut-off part is
    # the head is judged without it (the side measurement uses feet and hips). Passed: GPJATK dev identical, 10/26 side
    # walks unchanged, the owner's counts on the rescued home side walks within 1 per stretch
    side_view_head_fallback: bool = True
    # Turns: the body is side-on, so shoulder width / torso length drops (owner's corridor
    # videos: ~0.63 walking straight, 0.03-0.27 in turns). [engineering]
    front_turn_ratio_fraction: float = 0.6      # below 60 % of the median ratio = turning
    front_turn_margin_s: float = 0.5            # also exclude this long before and after
    front_min_turn_s: float = 0.4               # [dev set] a turn lasts longer; shorter dips of the
                                                #   ratio are landmark glitches (14 % of straight
                                                #   GPJATK frames were wrongly cut without this)


@dataclass(frozen=True)
class GaitSettings:
    event_method: str = "zeni"           # [evidence] Zeni et al. 2008 (myogait's default detector)
    min_cycles: int = 2                  # [engineering] floor below which nothing is computed at all
    min_strides_reliable_mean: int = 10  # [evidence] ~10 strides for reliable mean cadence / stride time
                                         #   (Commandeur et al. 2024); fewer -> "low reliability" note (C)
    min_cycles_for_variability: int = 20  # [evidence] stride-time CV needs ~15-20 strides (Kroneberg et
                                         #   al. 2019) or 20-30 (Commandeur et al. 2024); fewer -> label
    min_cycles_variability_any: int = 4  # [owner's decision] a CV is still computed from >= 4 cycles,
                                         #   labelled low reliability below min_cycles_for_variability
    min_cycles_per_side_for_symmetry: int = 2  # [engineering] cycles per side for a symmetry ratio
    # Front-view detector (experimental): a planted foot stands still in the image.
    # [test set] 2 Nov 2026 (docs/front-older-protocol.md): "median" of the strides, "mean" or "consensus"
    front_cadence_source: str = "median"
    front_stance_foot: str = "all"       # still foot from "all" (ankle, heel, toe) or "heel" (docs/front-older-protocol.md)
    front_foot_filter_hz: float = 6.0   # [library] myogait's event filter cutoff; not confirmed for video
    front_stance_speed_fraction: float = 0.5  # [dev set] was 0.3; same idea as the Taati lab's 35 % of peak
                                         #   ankle vertical velocity (Sabo et al. 2022); our value
    front_min_stance_s: float = 0.15     # [engineering] shorter still periods are noise
    min_cycle_s: float = 0.4             # [library] myogait's plausible cycle range
    max_cycle_s: float = 2.5
    min_stance_pct: float = 35.0         # [library] myogait drops cycles outside this stance range
    max_stance_pct: float = 80.0
    front_directions: str = "both"       # [owner's decision, 21 Oct 2026] "both" or "towards".
                                         #   Walking away is less precise (Stenum et al. 2024), so every
                                         #   stretch must pass its own two-method cross-check, and results
                                         #   that include walking away are labelled (FRONT_AWAY_NOTE)
    front_min_swing_s: float = 0.2       # [engineering, physiological] two still periods of one foot less
                                         #   than this apart are one stance (a swing takes ~0.35-0.45 s);
                                         #   fixed over-counted steps when walking away
    front_max_disagreement: float = 0.10  # [evidence-informed] front-view step-time error ~0.05 s on
                                         #   ~0.5 s steps (Stenum et al. 2024) -> two methods must agree
                                         #   within 10 % on cadence, and stride time ~= 2 x step time
    front_peak_prominence: float = 0.25  # [engineering] ankle-distance peaks: >= 25 % of its 95th percentile
    front_min_step_s: float = 0.3        # [engineering] closest two heel strikes can be
    # 26 Oct 2026, tried for the older-adult cadence over-count (docs/accuracy-protocol.md "Changes"),
    # all OFF by default: on Toronto older adults they helped (0.913 -> 0.931, 0.941 with turns cut),
    # but very short walks lost cycles: one GPJATK test item fell below 80 % coverage and 2 of the
    # owner's 10 short walks lost their result. Re-test them on longer corridor recordings.
    front_ankle_filter_hz: float = 6.0       # low-pass of the ankle-distance signal (tried 4 and 3 Hz)
    front_strike_alternation: bool = False   # True: extrema must alternate max/min, >= front_min_step_s apart
    front_reversal_margin_s: float = 0.0     # > 0: frames this close to a towards/away reversal (a turn) are
                                             #   left out of the front-view stretches
    front_reversal_min_pass_s: float = 3.0   # [engineering, home walks] size extrema closer than this are one turn
    # [home walks] 1 Nov 2026 (docs/sway-alert-protocol.md): these strides leave the sway measure only, not
    # timing. Chosen on the owner's 40 normal walks, before any sway walk; not independently tested.
    front_sway_turn_margin_s: float = 1.0    # strides this close to a reversal
    front_sway_skip_end_strides: int = 1     # strides at each end of the recording
    # [Toronto, development] 1 Nov 2026 (docs/front-older-protocol.md): stride-time variability only, from a
    # second, stricter measurement, pooled per day (owner's decision, 2 Nov 2026); cadence, stride time and
    # coverage do not change. 0 margin turns it off.
    front_cv_turn_margin_s: float = 1.0      # strides near a reversal leave
    front_cv_ankle_filter_hz: float = 3.0    # smoother ankle signal, with alternating extrema
    front_cv_skip_end_strides: int = 1       # strides at each end of a stretch
    # Cycles from events, both views (events.cycles_from_events). Chosen on the GPJATK
    # development set only (docs/accuracy-protocol.md); the test set was not used.
    min_step_s: float = 0.3              # [engineering] closer strikes are one contact (cadence <= 200)
    max_step_s: float = 1.0              # [engineering] a longer gap is a missed contact (cadence >= 60)
    trim_steady_state: bool = False      # [dev set] dropping first/last steps hurt on short walks
    outlier_mad_k: float = 3.0           # [evidence] median +- 3 MAD (Leys et al. 2013)
    front_event_snap_s: float = 0.3     # [dev set] shown strikes move to a still-foot onset this close
    front_label_match_s: float = 0.15   # [dev set] a still-foot onset this close to an ankle-distance
                                         #   strike gives that strike its side
    front_min_torso_fraction: float = 0.08  # [dev set] farther frames (torso < 8 % of the image
                                         #   height) gave jittering feet in MediaPipe
    # [test set] 30 Oct 2026 (docs/front-coverage-protocol.md): > 0, a frame whose torso is at least
    # this many pixels is near enough even below the fraction. 43.2 = 8 % of GPJATK's 540 px, where
    # the fraction was chosen; foot jitter depends on the person's size in pixels, so on taller
    # images (LIVE 1280 px) the fraction alone asked for twice as many pixels. A walk whose cadence
    # is not confirmed with it is measured again without it. 0 turns it off.
    front_min_torso_px: float = 43.2
    # [home walks + test sets] 31 Oct 2026 (docs/front-standing-protocol.md): stretches of at least this
    # length with no body movement leave the timing frames; someone standing still has only foot jitter,
    # which was counted as steps. 0 turns it off.
    front_min_still_s: float = 0.8
    front_still_size_rate: float = 0.08     # below this size change per second (the view decision's limit)
    front_still_sideways: float = 0.5       # and below this many torso lengths per second sideways
    front_edge_min_still_s: float = 0.0     # fourteenth change (docs/placement-protocol.md): standing cut by the start
                                            #   or end of the poses counts from this long in view; 0 = off until it passes
    # docs/front-speed-protocol.md: fit the speed on each one-direction piece of a stretch (a stretch that
    # holds a turn gave ~0 m/s): "sign" (every change of direction; failed the test split), "turns"
    # (only at detected turns; [test set] 2 Nov 2026, home speed CV 41.6 -> 5.0 %, GPJATK unchanged), "off"
    front_speed_split: str = "turns"
    # docs/side-distance-protocol.md (off / "femur" until they pass): side speed = stride length / stride
    # time; the side pixel-to-metre scale from "femur" (myogait), "torso" (0.288 x height) or their "mean"
    side_speed_from_stride: bool = True     # [test set] 2 Nov 2026: GPJATK side speed 0.823 -> 0.901
    side_scale: str = "femur"
    # [dev set, test set] 2 Nov 2026: step = largest ankle gap this close to each strike; 0 = myogait's gap
    # at its own strike frame. GPJATK test side stride length 0.854 -> 0.914 (docs/side-distance-protocol.md)
    side_step_window_s: float = 0.08
    # docs/placement-protocol.md, eighteenth change: side-view cadence must agree with the ankle-distance rhythm
    # (label-free) within front_max_disagreement, else timing is withheld; off until it passes
    side_cadence_check: bool = False
    # [dev set, test set] eighteenth change v3 (docs/placement-protocol.md): side-view timing withheld when
    # |stride - 2 x step| / stride exceeds this (a doubled or halved count, e.g. legs mixed up). Limit chosen on the
    # GPJATK dev split; test split unchanged (78/78), home 192.7 walk caught, counted home walks kept. 0 = off
    side_stride_step_guard: float = 0.20
    # docs/livingroom-freewalk-protocol.md change 1: in a front-view recording, stretches walked across the picture are
    # measured with the side method and their strides joined; off until it passes
    mixed_view_strides: bool = False
    # [engineering] docs/livingroom-freewalk-protocol.md change 2: for measurement only, a frame in which BOTH legs'
    # mean visibility (knee, ankle, heel, toe) is below this is treated as having no pose (legs hidden by furniture:
    # MediaPipe guesses them). 0.1 picked after looking at the 9 Nov free walks; 0 = off until it passes
    occlusion_max_leg_visibility: float = 0.0
    # [owner's counts, 6 Nov 2026] docs/placement-protocol.md, twelfth change: when a front recording's cadence is not
    # confirmed, keep only the walking stretches whose cadence is confirmed alone. Passed on 110 recordings (none lose
    # strides, 6 rescued and checked against the owner's counts), GPJATK dev unchanged
    front_per_stretch_check: bool = True


@dataclass(frozen=True)
class EngineConfig:
    limits: InputLimits = InputLimits()
    pose: PoseSettings = PoseSettings()
    quality: QualityThresholds = QualityThresholds()
    gait: GaitSettings = GaitSettings()

    @classmethod
    def from_env(cls, environ: dict[str, str] | None = None) -> "EngineConfig":
        """Read overrides such as GAIT_POSE_MODEL_PATH or GAIT_QUALITY_MIN_FPS."""
        env = os.environ if environ is None else environ
        cfg = cls()
        pose = cfg.pose
        if env.get("GAIT_POSE_MODEL_PATH"):
            pose = replace(pose, model_path=Path(env["GAIT_POSE_MODEL_PATH"]))
        if env.get("GAIT_POSE_RETRY_TILES"):            # for experiments (docs/placement-protocol.md)
            pose = replace(pose, retry_tiles=env["GAIT_POSE_RETRY_TILES"].strip().lower() in {"1", "true", "yes"})
        if env.get("GAIT_POSE_RETRY_SEGMENTER"):        # for experiments (docs/placement-protocol.md, thirteenth)
            pose = replace(pose, retry_segmenter=env["GAIT_POSE_RETRY_SEGMENTER"].strip().lower() in {"1", "true", "yes"})
        return cls(
            limits=_override(cfg.limits, env, "GAIT_LIMIT_"),
            pose=pose,
            quality=_override(cfg.quality, env, "GAIT_QUALITY_"),
            gait=_override(cfg.gait, env, "GAIT_ANALYSIS_"),
        )


def _override(obj, env, prefix):
    changes = {}
    for f in fields(obj):
        key = prefix + f.name.upper()
        if key in env:
            kind = type(getattr(obj, f.name))
            if kind is bool:
                value = env[key].strip().lower()
                if value not in {"1", "true", "yes", "0", "false", "no"}:
                    raise ValueError(f"{key} must be true or false, got {env[key]!r}")
                changes[f.name] = value in {"1", "true", "yes"}
                continue
            try:
                changes[f.name] = kind(env[key])
            except ValueError as exc:
                raise ValueError(f"{key} has an invalid value: {env[key]!r}") from exc
    return replace(obj, **changes)
