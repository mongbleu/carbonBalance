# 2026-06-19 · Emission-downscaling model review fixes (C1 validation leakage, C2 읍면동+리 double-count, I1–I3)

> Scope: `src/emission_model/` (utils.py + the three generated notebooks). Triggered by a code
> review of the training/predicting scripts. Procedure per CLAUDE.md §3.3 (baseline-vs-new parallel
> report below). Approach for C1 chosen by the researcher: **group K-fold + averaging**.

## What changed

| ID | Area | Before | After |
|---|---|---|---|
| **C1** | Validation | single `train_test_split(0.30, seed=42)` over the *fully augmented* table | `utils.grouped_cv` — province-grouped K-fold; held-out provinces removed **before** augmentation; report **mean ± sd** R² + per-fold; `province_folds` helper |
| **C2** | Aggregation | `pd.concat([emd, li])` → sum to 시군구/시도 | `utils.fine_partition` — drop 리-parent 읍/면 from emd, keep their 리 (non-overlapping tiling) |
| **I1** | Calibration | silent global rescale to scenario total | print pre-calibration Σ + factor (validation-signals §3.4); docstring notes mass-preserving rationale |
| **I2** | Prediction | `predict_units` did not fill NaN (train path did) | `fillna=True` parity (feature NaN→0) before normalization |
| **I3** | Net budget | `emd_li` (double-counted) − sink, **uncalibrated** | `fine` − sink on **calibrated** emission |

Final model unchanged in spec: `Ridge(alpha=0.25, positive=True)` on the full 262,142-row
augmentation. CV is for the estimate only; the deliverable model is refit on all data.

## Baseline vs new (parallel report, §3.3 step 2)

**C1 — validation R² (the leaky split was an illusion):**

| method | R² |
|---|---|
| baseline random split of augmented table (leaks) | **0.702** |
| archive habit: "best fold" | 0.861 |
| **new grouped K-fold, mean ± sd (k=5)** | **−2.47 ± 5.19** |

Per-fold (k=5): `−1.09, −11.61, −1.10, +0.61, +0.86`. The model barely generalizes across
*unseen* provinces; the random-split number only looked good because train/val shared base
provinces. Estimate is **k-sensitive** (k=3 → +0.52 ± 0.17): report a couple of k for robustness
(outputs.md §5.2). Negative/volatile folds are honest extrapolation difficulty, not a bug.

**C2 — 읍면동+리 double-count (year 2019, model-independent area + with-model emission):**

| quantity | naive emd+li | fine (fixed) | national ref |
|---|---|---|---|
| area_ha | 18,948,468 | 10,014,003 | ~10,041,000 |
| pred_total (t) | 1,108,807,109 | 692,722,663 | — |
| inflation | **1.60×** | 1.00× | — |

Evidence the bug exists: all 1,411 li-parent 읍면동 codes are present in the emd file (0 missing),
and emd alone already sums to ≈ national area. After calibration to 685 Mt the national *total*
matches either way, but the **시도 share** shifts up to **2.84 pp** (충남 44 −2.84, 서울 11 +1.54,
경기 41 +1.22) — i.e. the choropleth was biased toward rural 시군구. Calibration hid it.

**C2 face-validity bonus (validation-signals §3.1):** post-fix bottom-up Σ = **693 Mt** vs the
685 Mt scenario = **+1.1%** (within ±5%). Pre-fix bottom-up Σ = 1,109 Mt = **+62%**, masked by a
0.618 calibration factor. The fix turns calibration into a near-no-op (factor 0.9889), which is
itself a consistency signal.

## Verification

- `utils.py` smoke + full `01→02→03` executed end-to-end into `output/_revision_smoke/` (clean).
- `tests/test_emission_model.py`: 5/5 pass (added `test_province_folds_partition`,
  `test_fine_partition_dedup`).
- Notebooks regenerated from `_build_notebooks.py`; valid nbformat v4.

## Environment / of-record note

Run in base Python 3.14 + pip `scikit-learn 1.9.0` (the conda `carbonBalance` env was not
materialized on this machine). Numbers above are from that env and may differ slightly from the
researcher's conda env. **TODO (researcher):** re-run `01→02→03` in `carbonBalance`, then snapshot
canonical outputs to `results/<tag>/` per outputs.md §5.3 (note: `versioning.py` referenced by the
rules is not present in the repo). Existing pre-fix outputs in `output/emission_model/` (dated
Jun 5) were left untouched.

## Out of scope (flagged, not changed)

- M4 — Ridge on un-standardized features + the `÷10⁴` `to_unit` quirk → `alpha=0.25` regularizes
  the 10 features on incoherent scales. Doesn't break predictions; revisit if coefficients are
  interpreted.
- Research question raised by C1: if cross-province generalization is this weak, the downscaling
  assumption needs explicit caveating in the paper's §한계.
