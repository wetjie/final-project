# Third-party notices

This repository is published as open access. Only components whose licences allow redistribution are used. Full licence texts ship with each package.

## Used as dependencies (no code copied)

| Component | Licence | Used for | Milestone |
| --- | --- | --- | --- |
| [Flask](https://github.com/pallets/flask), Werkzeug | BSD-3-Clause | Web API | 1 |
| [Flask-SQLAlchemy](https://github.com/pallets-eco/flask-sqlalchemy), SQLAlchemy | BSD-3 / MIT | Database | 1 |
| [Flask-Migrate](https://github.com/miguelgrinberg/Flask-Migrate) | MIT | Migrations | 1 |
| [MediaPipe](https://github.com/google-ai-edge/mediapipe) + `pose_landmarker` model | Apache-2.0 (model card: Apache-2.0) | Pose estimation | 2 |
| MediaPipe object detector model `efficientdet_lite0.tflite` (float32), downloaded 4 Nov 2026 from `storage.googleapis.com/mediapipe-models/object_detector/efficientdet_lite0/float32/latest/`, sha256 `40338edf…6dbf58` | Apache-2.0 ([litert-community/efficientdet](https://huggingface.co/litert-community/efficientdet), same model as TF Hub `efficientdet/lite0`; COCO 2017) | Trial only (`docs/placement-protocol.md`): finding a far person / telling a chair from a person; not committed (git-ignored) | trial |
| MediaPipe image segmenter model `deeplab_v3.tflite` (float32), downloaded 6 Nov 2026 from `storage.googleapis.com/mediapipe-models/image_segmenter/deeplab_v3/float32/1/`, sha256 `ff36e24d…d561b3` | **Not yet verified**: listed by MediaPipe among its image segmenter models; its licence must be confirmed before any product use | Trial only (`docs/placement-protocol.md`, thirteenth change, off): finding a far person; not committed (git-ignored) | trial |
| [myogait](https://github.com/IDMDataHub/myogait), [gaitkit](https://github.com/IDMDataHub/gaitkit) | MIT (gaitkit's optional ONNX/DeepEvent models have their own terms and are not used) | Gait events and cycles | 3 |
| [OpenCV](https://github.com/opencv/opencv) | Apache-2.0 | Image decoding | 2 |
| [MediaPipe Tasks for the web](https://www.npmjs.com/package/@mediapipe/tasks-vision) 0.10.14 + `pose_landmarker_lite` | Apache-2.0 | Live skeleton in the gait viewer's computer-camera mode (loaded from the jsDelivr CDN at run time, not copied) | viewer |
| [pypdf](https://github.com/py-pdf/pypdf) | BSD-3-Clause | Reading the M4 dataset's supplementary tables (training only) | 4 |
| [c3d](https://github.com/EmbodiedCognition/py-c3d) | MIT | Reading motion-capture files (evaluation only, `training/evaluation`) | accuracy check |
| [scikit-learn](https://github.com/scikit-learn/scikit-learn) | BSD-3-Clause | Random Forest | 4 |
| [espressif/esp32-camera](https://github.com/espressif/esp32-camera), arduino-esp32 core | Apache-2.0 / LGPL-2.1 | Camera driver, board core | 7 |
| [fl_chart](https://github.com/imaNNeo/fl_chart) 1.2.0 | MIT | App trend chart | 6 |
| [http](https://pub.dev/packages/http) 1.6.0, [intl](https://pub.dev/packages/intl) 0.20.3 | BSD-3-Clause (Dart project authors) | App REST client, dates | 6 |
| [flutter_secure_storage](https://github.com/juliansteenbakker/flutter_secure_storage) 11.2.0 | BSD-3-Clause | App refresh-token storage | 6 |
| [flutter_reactive_ble](https://github.com/PhilipsHue/flutter_reactive_ble) 5.6.0 (with reactive_ble_mobile, reactive_ble_platform_interface; pulls in [protobuf](https://pub.dev/packages/protobuf) 6.1.0, [fixnum](https://pub.dev/packages/fixnum) 1.1.1, [functional_data](https://pub.dev/packages/functional_data) 1.2.0) | BSD-3-Clause (Signify; protobuf and fixnum: Dart project authors), functional_data MIT | App: binding a camera over Bluetooth (docs/camera-control.md); owner's approval 21 Nov 2026. flutter_blue_plus was not used: its licence charges for-profit use | camera control |
| [permission_handler](https://github.com/Baseflow/flutter-permission-handler) 13.0.2 (and its platform packages) | MIT | App: asks for the Bluetooth "nearby devices" permission | camera control |
| arduino-esp32 core libraries BLE and Preferences (part of the core above, not copied) | Apache-2.0 / LGPL-2.1 (core) | Firmware: Bluetooth binding mode and saved settings (NVS) | camera control |
| [flutter_local_notifications](https://github.com/MaikuB/flutter_local_notifications) | BSD-3-Clause | Planned for push (not used yet) | 8+ |
| [google-auth](https://github.com/googleapis/google-auth-library-python) | Apache-2.0 | Backend sign-in to Firebase Cloud Messaging with a service account (`PUSH_PROVIDER=fcm`) | push |
| [PyMySQL](https://github.com/PyMySQL/PyMySQL) | MIT | Driver for Azure Database for MySQL | 10 |
| [gunicorn](https://github.com/benoitc/gunicorn) | MIT | WSGI server on Azure App Service | 10 |
| [Figtree](https://github.com/erikdkennedy/figtree) (Regular to ExtraBold) and [Noto Sans](https://github.com/notofonts/latin-greek-cyrillic) (Regular to Bold), the files google_fonts 8.2.1 downloads, fetched once on 28 Nov 2026 from fonts.gstatic.com and checked against the package's sha256 | SIL Open Font License 1.1 (texts in `mobile/google_fonts/*-OFL.txt`, shown in the app's licence page) | Bundled in the app (`mobile/google_fonts/`) so text never waits for a font download (docs/mobile-performance.md) | speed |

## Patterns adapted (rewritten, with attribution)

| Source | Licence | What was adapted |
| --- | --- | --- |
| [miguelgrinberg/microblog-api](https://github.com/miguelgrinberg/microblog-api) | MIT, © Miguel Grinberg | Revocable access/refresh token design, test layout (Milestone 5) |
| [Azure-Samples/msdocs-flask-postgresql-sample-app](https://github.com/Azure-Samples/msdocs-flask-postgresql-sample-app) | MIT, © Microsoft | Bicep/azd layout, env-based config (Milestone 10) |
| [flutter/samples `compass_app`](https://github.com/flutter/samples) | BSD-3-Clause, © The Flutter Authors | Planned for Milestone 6 but not used: the app has its own small API client / session layering |

## Code and weights copied

| Source | Licence | What was copied |
| --- | --- | --- |
| [espressif/esp-dl](https://github.com/espressif/esp-dl) `examples/yolo11_pose` and the `espressif/coco_pose` 0.4.2 component (yolo11n-pose model, int8 for ESP32-S3) from the Espressif component registry | MIT, © Espressif Systems (Shanghai) Co., Ltd. | `firmware/fall_spike/`: the example's `app_main.cpp` (timing added), `bus.jpg`, partition table and sdkconfig defaults, for the speed spike in `docs/fall-edge-spike.md`. The model and ESP-DL are fetched at build time, not committed. |
| [taufeeque9/HumanFallDetection](https://github.com/taufeeque9/HumanFallDetection) commit `0f9fa00` | MIT, © 2020 Mohammad Taufeeque and Samad Koita (licence kept in `training/evaluation/hfd_port/LICENSE`) | Fall features, tracking and decision code and the trained LSTM weights (converted to NumPy), in `training/evaluation/hfd_port/`; evaluation only (`docs/stability-protocol.md` §3). Its OpenPifPaf pose stage (AGPL) is not used. The weights were trained on UP-Fall, whose terms for derived models are unclear. |

## Datasets (not redistributed)

GAVD annotations (MIT) and the Van Criekinge et al. 2023 gait dataset are downloaded by the user into `training/data/` and are git-ignored. Cite both papers in the report.

## Test data

| Data | Licence | Use |
| --- | --- | --- |
| `gait_engine/tests/fixtures/beach_walk_pose.npz`: pose landmarks derived from "Walking in the sands" by sgu18ify ([Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Walking_in_the_sands.webm)) | CC BY 3.0. Only landmarks were derived; no images are included | Regression test for gait measurements |

Other clips used in testing are downloaded into the git-ignored `gait_engine/tests/clips/` folder and are not redistributed. Their sources and licences are listed in `docs/milestones.md`.

## Datasets used for evaluation (not redistributed)

| Dataset | Licence | Used for |
| --- | --- | --- |
| Weiss A. et al., "Does the Evaluation of Gait Quality During Daily Life Provide Insight Into Fall Risk?", *Neurorehabil Neural Repair* 2013, doi:10.1177/1545968313491004 (data: PhysioNet Long Term Movement Monitoring Database 1.0.0) | Open Data Commons Attribution 1.0 | Exploratory look at day-to-day cadence of older adults at home (`training/evaluation/ltmm_check.py`). Data stays local. |
| Mehdizadeh S., Nabavi H., Sabo A., Arora T., Iaboni A., Taati B., "The Toronto older adults gait archive: video and 3D inertial motion capture data of older adults' walking", *Scientific Data* 9:398, 2022, doi:10.1038/s41597-022-01495-z (data doi:10.6084/m9.figshare.c.5515953) | data CC0 (figshare), article CC BY 4.0 | Front-view cadence check on older adults and the sideways-sway check against balance scores (`docs/stability-protocol.md`). Data stays local. |
| Eraso Guerrero J. C., Muñoz España E., Muñoz Añasco M., Pinto Lopera J. E., "Dataset for human fall recognition in an uncontrolled environment", *Data in Brief* 45:108610, 2022, doi:10.1016/j.dib.2022.108610 (data: Mendeley Data doi:10.17632/7w7fccy7ky.4) | CC BY 4.0 | Development and test of the experimental fall detector (`docs/stability-protocol.md`). Data stays local. |
| Fernández-González C., Saoudi H., Mazariegos-Iglesias C. et al., "LIVE-GaitNeuroKids: A multimodal and Longitudinal Gait dataset with Inertial, Video and surface Electromyography in Neuromotor conditions and typically developing children", *Scientific Data* 2026, doi:10.1038/s41597-026-08424-4 (data: Zenodo doi:10.5281/zenodo.21278362) | data CC BY 4.0, article CC BY-NC-ND 4.0 (cited only) | Whether the camera sees real gait asymmetry (`docs/livegait-protocol.md`). Data stays local. |
| Schreiber C., Moissenet F., "A multimodal dataset of human gait at different walking speeds established on injury-free adult participants", *Scientific Data* 6:111, 2019, doi:10.1038/s41597-019-0124-4 | CC BY 4.0 | Training the M4 v2 model (healthy slow walkers). Data stays local. |
| Fukuchi C. A., Fukuchi R. K., Duarte M., "A public dataset of overground and treadmill walking kinematics and kinetics in healthy individuals", *PeerJ* 6:e4640, 2018 (data: figshare doi:10.6084/m9.figshare.5722711) | CC BY 4.0 | M4 v4 trial (`docs/m4-v4-protocol.md`; v4 failed, not used). Data stays local. |
| Martínez-Zarzuela M. et al., "Multimodal video and IMU kinematic dataset on daily life activities using affordable devices (VIDIMU)", *Scientific Data* 10:648, 2023 (data: Zenodo 15075076) | CC BY 4.0 | Learned step-detection trial, version 5 (`docs/ml-events-protocol.md`; stopped at the label check, no model). Data stays local. |
| Caicedo P. E. et al., "Dataset for gait analysis and assessment of fall risk for older adults", *Data in Brief* 2020 (data: Mendeley Data, doi:10.17632/xgw6bg3g8h.1) | CC BY 4.0 | M4 v3 trial with more healthy older adults (`docs/m4-v3-protocol.md`; v3 failed, not used). Data stays local. |
| Voisard C. et al., "A Dataset of Clinical Gait Signals with Wearable Sensors from Healthy, Neurological, and Orthopedic Cohorts", *Scientific Data* 2025, doi:10.1038/s41597-025-05959-w (data doi:10.6084/m9.figshare.28806086) | data CC BY (figshare); article CC BY-NC-ND 4.0 (cited only) | External test of the M4 models. Data stays local. |
| Van Criekinge T. et al., "A full-body motion capture gait dataset of 138 able-bodied adults across the life span and 50 stroke survivors", *Scientific Data* 10:852, 2023, doi:10.1038/s41597-023-02767-y | data CC0 (figshare), article CC BY 4.0 | Training and testing the Milestone 4 Random Forest (`docs/m4-protocol.md`). The data stays local; the trained model is not committed. |
| GPJATK (B. Kwolek, A. Michalczuk, T. Krzeszowski, A. Switonski, H. Josinski, K. Wojciechowski, "Calibrated and synchronized multi-view video and motion capture dataset for evaluation of gait recognition", *Multimedia Tools and Applications* 78(22):32437–32465, 2019, doi:10.1007/s11042-019-07945-y) | CC BY-NC-ND 4.0 + GPJATK Release Agreement (scientific use, no redistribution) | Accuracy check against motion capture (`docs/accuracy-protocol.md`). The data and per-walk results stay in git-ignored folders; only aggregate results are published. |
