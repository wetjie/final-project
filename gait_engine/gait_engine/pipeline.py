"""Recording check: input -> pose -> quality (Milestone 2).

`check_recording()` is the first half of `analyse()`. Milestone 3 adds the
gait measurements on top of the `PoseSequence` it returns, only when
`quality.passed` is true.
"""
from __future__ import annotations

from dataclasses import dataclass

from . import quality
from .config import EngineConfig
from .pose import PoseEstimator, PoseSequence
from .schemas import QualityReport
from .video_input import FrameSource, InputError


@dataclass(frozen=True)
class RecordingCheck:
    quality: QualityReport
    pose: PoseSequence | None   # None when the recording could not be read


def check_recording(open_source, config: EngineConfig | None = None) -> RecordingCheck:
    """Run pose estimation and quality checks on one recording.

    `open_source` is a FrameSource, or a zero-argument callable returning one
    (so an InputError raised while opening is reported the same way as one
    raised while reading). Unreadable input becomes a failed QualityReport,
    never an exception; a missing pose model still raises, because that is a
    deployment fault, not a property of the recording.
    """
    config = config or EngineConfig.from_env()
    try:
        source: FrameSource = open_source() if callable(open_source) else open_source
        with PoseEstimator(config.pose) as estimator:
            seq = estimator.run(source)
    except InputError as err:
        return RecordingCheck(quality.from_input_error(err), None)
    return RecordingCheck(quality.assess(seq, config.quality), seq)
