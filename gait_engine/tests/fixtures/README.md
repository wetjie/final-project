# Test fixtures

## `beach_walk_pose.npz`

Pose landmarks (not video) that MediaPipe `pose_landmarker_heavy` (VIDEO mode, `num_poses=2`) extracted from the video below. They lock myogait's gait outputs in `test_gait.py`.

- Source: "Walking in the sands" by sgu18ify, from Wikimedia Commons: <https://commons.wikimedia.org/wiki/File:Walking_in_the_sands.webm>
- Licence: CC BY 3.0 (<https://creativecommons.org/licenses/by/3.0>). Changes: only pose landmarks were derived; no image data is included.
- Content: one adult walking in shallow water outdoors, filmed hand-held from behind / three-quarter. 1280×720, 30 fps, 533 frames.

The clip is **not** a side view: it fails `not_side_view` (about 26°). It serves only as a regression reference for the measurement code, not as an example of a good recording. Its cadence (75.5 steps/min from myogait) agrees with an independent frequency estimate (74.3 ± 3.4 steps/min), which `test_gait.py` also checks.

Arrays: `landmarks` (frames × 33 × [x, y, z, visibility], NaN = no pose), `timestamps_ms`, `people`, `fps`, `width`, `height`, `model`.
