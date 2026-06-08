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
#   02_train.ipynb              → output/emission_model/ridge_unit_V6.pickle  (+ coef_V6.csv)
#   03_predict_aggregate.ipynb  → {sig,emd,li}_pred.csv, pred_by_sido_*Mt.csv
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
| Seed | `RANDOM_STATE = 42` (seeds the train/val split) |
| Calibration | `685Mt / 778Mt / 898Mt` national totals, selectable in `03`'s CONFIG |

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

⚠ The retrained model is **methodologically identical** but **not bit-identical** to the archived
`ridge_unit_V6.pickle` (the original had no seed). Compare `coef_V6.csv` + val R² to confirm
agreement. The net-budget step depends on the externally (ArcGIS) produced sink rasters.
