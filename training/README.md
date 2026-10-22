# Model training and evaluation (Milestone 4)

The Random Forest is trained **only on real, labelled data**. No synthetic or invented labels are used, and no result here is clinical validation.

## Planned data

| Dataset | Use | Status |
| --- | --- | --- |
| Van Criekinge et al. 2023, *Scientific Data* — 138 able-bodied adults, 50 stroke survivors, marker motion capture with gait events ([article](https://doi.org/10.1038/s41597-023-02767-y), data DOI 10.6084/m9.figshare.c.6503791.v1) | Train/evaluate a stroke vs able-bodied RF on camera-transferable timing features | Licence of the data files still to be confirmed before download |
| GAVD (Ranjan et al. 2025) — annotations for YouTube gait videos ([repo](https://github.com/Rahmyyy/GAVD)) | Optional transfer test on side-view video sequences | Videos must be obtained by you under YouTube ToS; only 76 stroke sequences from 19 videos |

## Rules

- Split by **subject** (or by video ID for GAVD) so no person appears in both training and test sets.
- Report accuracy, sensitivity, specificity with confidence intervals and a confusion matrix.
- Save every trained model with a model card (`reports/`) stating data, features, metrics and the domain gap between motion capture and a single webcam.
- The backend refuses to load a model that has no model card.

`data/` is git-ignored: raw datasets are never committed.

## Accuracy evaluation against motion capture (`evaluation/`)

Protocol and results: `docs/accuracy-protocol.md`. To reproduce:

1. Get the GPJATK dataset from Zenodo (record 15130800). Accept its release agreement (scientific use, no redistribution) and extract it into `data/gpjatk/` (without `Edges/` and `Silhouettes/`).
2. Run these commands:

```
cd training/evaluation
python cache_poses.py --workers 3     # MediaPipe once per video, about 2 h on a CPU
python evaluate.py --split dev        # iterate here
python evaluate.py --split test       # once, with frozen code
python evaluate.py --split test --fps 20
```

`results/` (per-walk values) is git-ignored; only aggregate numbers are published.

## Field check in the corridor (`evaluation/field_compare.py`)

Procedure and pass rule: `docs/field-validation.md`. The corridor camera (ESP32 result JSON, or a video) is compared, pass by pass, with a side-phone video of the same walk (the side view passed the motion-capture check) and, optionally, a manual step count. Tests: `python -m pytest training/evaluation/test_field_compare.py`.
