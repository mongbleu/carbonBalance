# Emission downscaling model (clean rebuild)

Ridge-regression model that predicts GHG **emission intensity per area** from land-use /
population / energy drivers, applies it to fine admin units (시군구 / 읍면동 / 리), converts to
totals, aggregates upward, and calibrates to a national total. Rebuilt and tidied from the
archived research notebooks (`archive/jupyter/model_try5`, `modelTry5_SigEmdLi`,
`df_augment_all`, `archive/result/makeSiodSum`).

## Run order (in your Anaconda env)

```bash
conda env create -f ../../env.yaml   # one-time; provides scikit-learn, pandas, openpyxl…
conda activate carbonBalance
jupyter lab        # then run, in order:
#   01_data_prep.ipynb          → output/emission_model/training_table.csv
#   02_train.ipynb              → ridge_unit_V6.pickle  (+ coef_V6.csv, cv_scores_V6.csv)
#   03_predict_aggregate.ipynb  → {sig,emd,li}_pred.csv, pred_by_{sig,sido}.csv, pred_by_sido_*Mt.csv
```

All shared logic lives in **`utils.py`**; the notebooks are thin (CONFIG cell + calls). Each
notebook has a `# ---- CONFIG ----` block at the top — change paths, `ALPHA`, `RANDOM_STATE`,
`SCENARIO`, etc. there.

## The model

| | |
|---|---|
| Estimator | `Ridge(alpha=0.25, positive=True)` |
| Target | emission per hectare (`label / area_ha`) |
| Features | `Population, VALUE_121, VALUE_151, VALUE_152, VALUE_153, VALUE_154, VALUE_161, VALUE_251, energy, VALUE_urban` (10) |
| Normalization | features ÷ (area_ha · 10⁴); target ÷ area_ha *(quirk kept from original — see `utils.to_unit`)* |
| Augmentation | sum of every non-empty combination of the 17 시도, per year → 262,142 training rows |
| Validation | **province-grouped K-fold** (`utils.grouped_cv`, k=5): augment *within* folds so train/val never share a province → report **mean ± sd** R² (not a random split of the augmented table, which leaks; not the best fold) |
| Seed | `RANDOM_STATE = 42` (fold assignment) |
| Calibration | `685Mt / 778Mt / 898Mt`, selectable in `03`'s CONFIG (mass-preserving; pre-cal Σ + factor are reported, not hidden) |

## Data

`data/emission_model/` (copied from the archive, English names):
`ctprvn_input_before.csv` (training source), `sig/emd/li_input_before.csv` (prediction units),
`emd_li_codes.xlsx` (admin codes), `balance_{emd,li}.xlsx` (carbon **sink** for the optional
net-budget step).

## What changed vs. the original

- Removed every hardcoded absolute / UNC path (`D:\CarbonEmission\...`, `\\163.152.49.85\...`) → relative CONFIG paths.
- Added a fixed seed; deduplicated augmentation / normalization / eval into `utils.py`.
- Explicit feature list (the original carried degenerate columns); fill land-use NaN→0 before augmenting.
- Negative predictions clipped to 0 (intensity ≥ 0) instead of the original's ad-hoc recompute.
- Dropped dead/experimental notebooks (`model_try2-4`, `Copy1`, `Untitled`, …).

### Review fixes (2026-06-19)

- **Validation (C1)** — replaced the single `train_test_split` of the *augmented* table (leaks: every row is a combination of the same 17 provinces, so train/val share base units) with **province-grouped K-fold** (`grouped_cv`). The leaky split read R²≈0.70; the old archive habit of quoting the *best* fold read 0.86; honest grouped CV reads **−2.5 ± 5.2** (k=5, volatile because only 17 provinces). The estimate is k-sensitive — report a couple of `k` for robustness.
- **Aggregation (C2)** — `03` summed 읍면동 **+** 리, but 읍면동 already tiles the whole country, so rural 읍/면 were double-counted (≈1.9× area, 1.6× emission). `utils.fine_partition` drops 리-parent 읍/면 from emd and keeps their 리. After the fix the bottom-up national total is **693 Mt vs the 685 Mt scenario (+1.1%, within face-validity)**; before, it was 1,109 Mt and calibration silently absorbed the **+62%**.
- **Calibration transparency (I1)** — pre-calibration Σ and the scale factor are now printed (`validation-signals §3.4`).
- **NaN parity (I2)** — `predict_units` fills feature NaN→0 like the training path, so predict can't silently diverge from train.

⚠ The retrained model is **methodologically identical** but **not bit-identical** to the archived
`ridge_unit_V6.pickle` (the original had no seed). Compare `coef_V6.csv` + val R² to confirm
agreement. The net-budget step depends on the externally (ArcGIS) produced sink rasters.
