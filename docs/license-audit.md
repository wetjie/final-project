# GitHub reuse and licence audit

Inspected 18 Oct 2026 by shallow-cloning each repository and reading its LICENSE, README, source and dependency files. Full comparison and reasoning: the "GaitSafe AI — GitHub Research & Architecture Proposal" document.

| Repository | Licence (from LICENSE file) | Decision |
| --- | --- | --- |
| IDMDataHub/myogait | MIT | Reuse as pinned dependency |
| IDMDataHub/gaitkit | MIT (bundled ML weights: CC BY 4.0 / upstream terms — not used) | Transitive dependency |
| google-ai-edge/mediapipe | Apache-2.0 | Reuse |
| casiez/OneEuroFilter (python/) | BSD-3-Clause | Optional |
| Rahmyyy/GAVD | MIT (annotations only) | Dataset for M4 transfer test |
| miguelgrinberg/microblog-api | MIT | Adapt patterns |
| Azure-Samples/msdocs-flask-postgresql-sample-app | MIT | Adapt patterns |
| espressif/esp32-camera | Apache-2.0 | Reuse (via board core) |
| espressif/arduino-esp32 | LGPL-2.1 core; examples Apache-2.0 | Board core; pin map not copied (yours matches ESP32S3_EYE) |
| flutter/samples | BSD-3-Clause | Adapt layering |
| imaNNeo/fl_chart | MIT | Reuse |
| MaikuB/flutter_local_notifications | BSD-3-Clause | Reuse |
| firebase/flutterfire | BSD-3-Clause | Optional |
| davidpagnon/Sports2D | BSD-3-Clause | Reference only |
| stanfordnmbl/opencap-processing | Apache-2.0 | Reference only |
| sarweshshah/gait_analysis | MIT | Rejected (stack) |
| karec/cookiecutter-flask-restful | MIT | Rejected (outdated) |
| app-generator/api-server-flask | MIT | Rejected (weak secret fallback, old pins) |
| Azure-Samples/flask-postgresql-app | MIT | Rejected (2018) |
| Tiny-Prism-Labs/XIAO-ESP32S3-Sense | Apache-2.0 | Rejected (tutorials) |
| Mi-Bee-Studio/seeed-esp32s3-cam | GPL-3.0 | Ideas only — no code |
| RafsanzzZ69/GaitSense | none | No code used |
| AbdulRehman-developer1/Foot-Step-Counter | none | No code used |
| MrMuhammadFahad/pose-based-gait-analysis | none | No code used |
| TaatiTeam/gait_features_from_pose | Academic non-commercial only | No code used |

No third-party source code has been copied into the repository as of Milestone 1.
