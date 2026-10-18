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
