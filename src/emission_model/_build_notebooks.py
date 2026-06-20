"""Generate the three clean training notebooks (nbformat v4). Run once; safe to delete after."""
import json, os

def nb(cells):
    out = []
    for kind, src in cells:
        if isinstance(src, str):
            src = src.splitlines(keepends=True)
        if kind == "md":
            out.append({"cell_type": "markdown", "metadata": {}, "source": src})
        else:
            out.append({"cell_type": "code", "metadata": {}, "execution_count": None,
                        "outputs": [], "source": src})
    return {"cells": out, "metadata": {
        "kernelspec": {"display_name": "Python 3 (myenv)", "language": "python", "name": "python3"},
        "language_info": {"name": "python", "version": "3.11"}},
        "nbformat": 4, "nbformat_minor": 5}

HERE = os.path.dirname(os.path.abspath(__file__))

# ---------------------------------------------------------------- 01 data prep
nb01 = nb([
("md", "# 01 · Data preparation\n\n"
 "Build the model **training table** from the province-level input by spatial-combination "
 "augmentation.\n\n"
 "**Input:** `data/emission_model/ctprvn_input_before.csv` (17 시도 × 2 years)\n\n"
 "**Output:** `output/emission_model/training_table.csv` "
 "(per-area unit features + `label_unit`, ~262k rows)\n\n"
 "Run order: **01 → 02 → 03**."),
("code",
 "from pathlib import Path\n"
 "import sys\n"
 "sys.path.insert(0, str(Path.cwd()))   # so `import utils` works\n"
 "import utils\n\n"
 "# ---- CONFIG -------------------------------------------------------------\n"
 "DATA_DIR = Path('../../data/emission_model')\n"
 "OUT_DIR  = Path('../../output/emission_model')\n"
 "YEARS    = (2018, 2019)\n"
 "OUT_DIR.mkdir(parents=True, exist_ok=True)\n"
 "print('features:', utils.FEATURES)"),
("code",
 "# load province input, standardize columns, derive VALUE_urban, keep real provinces\n"
 "ctp = utils.engineer_features(utils.load_csv(DATA_DIR / 'ctprvn_input_before.csv'))\n"
 "ctp = ctp[ctp['Code'] != 0]\n"
 "ctp.shape, sorted(ctp['year'].dropna().unique())"),
("code",
 "# augment: sum every non-empty combination of the 17 provinces, per year\n"
 "aug = utils.build_augmented(ctp, years=YEARS)\n"
 "training = utils.make_training_table(aug)\n"
 "print('training rows:', len(training))\n"
 "training.head()"),
("code",
 "# quick look at the per-area target distribution\n"
 "training['label_unit'].describe()"),
("code",
 "# save for notebook 02\n"
 "out = OUT_DIR / 'training_table.csv'\n"
 "training.to_csv(out, index=False, encoding='utf-8')\n"
 "print('saved', out, training.shape)"),
])

# ---------------------------------------------------------------- 02 train
nb02 = nb([
("md", "# 02 · Train the emission model (V6)\n\n"
 "Estimator: **`Ridge(alpha=0.25, positive=True)`** on per-area unit features → per-ha unit "
 "emission.\n\n"
 "**Validation = province-grouped K-fold** (`utils.grouped_cv`): each fold holds out whole "
 "provinces *before* augmentation, so train and validation never share a base province. Quote "
 "the **mean ± sd** R² across folds — not a single random split of the augmented table (which "
 "leaks, because every combination is built from the same 17 provinces) and not the best fold "
 "(the original notebook's bug).\n\n"
 "The **final model** is then refit on the full augmentation and saved (CV is only for the "
 "estimate).\n\n"
 "**Inputs:** `ctprvn_input_before.csv` (for CV) + `training_table.csv` (from 01, final fit)\n\n"
 "**Outputs:** `ridge_unit_V6.pickle`, `coef_V6.csv`, `cv_scores_V6.csv`"),
("code",
 "from pathlib import Path\n"
 "import sys, pickle\n"
 "import pandas as pd\n"
 "sys.path.insert(0, str(Path.cwd())); import utils\n\n"
 "# ---- CONFIG -------------------------------------------------------------\n"
 "DATA_DIR     = Path('../../data/emission_model')\n"
 "OUT_DIR      = Path('../../output/emission_model')\n"
 "ALPHA        = 0.25\n"
 "POSITIVE     = True\n"
 "K_FOLDS      = 5            # 17 provinces → ~3-4 held out per fold; small folds are volatile\n"
 "YEARS        = (2018, 2019)\n"
 "RANDOM_STATE = utils.RANDOM_STATE   # 42\n"
 "MODEL_PATH   = OUT_DIR / 'ridge_unit_V6.pickle'"),
("code",
 "# ---- Honest validation: province-grouped K-fold (report mean ± sd, NOT the best fold) ----\n"
 "ctp = utils.engineer_features(utils.load_csv(DATA_DIR / 'ctprvn_input_before.csv'))\n"
 "ctp = ctp[ctp['Code'] != 0]\n"
 "cv, summary = utils.grouped_cv(ctp, k=K_FOLDS, years=YEARS, alpha=ALPHA,\n"
 "                               positive=POSITIVE, random_state=RANDOM_STATE)\n"
 "print(cv.to_string(index=False))\n"
 "print(f\"\\nval R2  = {summary['r2_mean']:.3f} ± {summary['r2_std']:.3f}   (k={summary['k']})\")\n"
 "print(f\"val MAE = {summary['mae_mean']:.4g} ± {summary['mae_std']:.4g}\")\n"
 "print(f\"(for reference only — the old 'best fold' bug would report R2 = {summary['r2_max']:.3f})\")\n"
 "cv.to_csv(OUT_DIR / 'cv_scores_V6.csv', index=False, encoding='utf-8-sig')"),
("code",
 "# ---- Final model: refit on the FULL augmentation (all 17 provinces) ----\n"
 "training = pd.read_csv(OUT_DIR / 'training_table.csv')\n"
 "X = training[utils.FEATURES]\n"
 "y = training['label_unit']\n"
 "model = utils.train_ridge(X, y, alpha=ALPHA, positive=POSITIVE)\n"
 "print('final model fit on', X.shape[0], 'rows')"),
("code",
 "# coefficients (with Korean labels)\n"
 "coef = utils.feature_coef(model)\n"
 "coef.to_csv(OUT_DIR / 'coef_V6.csv', index=False, encoding='utf-8-sig')\n"
 "coef"),
("code",
 "# save the trained model\n"
 "with open(MODEL_PATH, 'wb') as f:\n"
 "    pickle.dump(model, f)\n"
 "print('saved', MODEL_PATH)"),
("md", "> **Reading the CV.** Folds are small (each holds out 3-4 of the 17 provinces, then "
 "augments *within* them), so per-fold R² is volatile and can be **negative** — that is the "
 "genuine difficulty of generalizing across provinces / down to fine units, not a code bug. "
 "Report the mean ± sd and the spread, and note that the estimate is **sensitive to `K_FOLDS`** "
 "(fewer folds → larger, more stable validation sets); consider reporting a couple of `k` values "
 "for robustness (outputs.md §5.2). A random split of the augmented table reports a much higher "
 "number only because train and validation share base provinces (leakage).\n\n"
 "> The final model is methodologically the same V6 (Ridge, `positive=True`); with the fixed seed "
 "it is reproducible but not bit-identical to the archived `ridge_unit_V6` — compare `coef_V6.csv`."),
])

# ---------------------------------------------------------------- 03 predict + aggregate
nb03 = nb([
("md", "# 03 · Predict, aggregate & calibrate\n\n"
 "Apply the trained model to 시군구 / 읍면동 / 리, build totals "
 "(`pred_total = pred_unit × area_ha`), aggregate the **non-overlapping fine layer** → 시군구 → "
 "시도, and calibrate to the national-total scenarios.\n\n"
 "⚠ 읍면동(emd) already tiles the whole country, so naively summing emd **and** 리(li) "
 "double-counts rural areas — `utils.fine_partition` removes the 리-parent 읍/면 from emd first "
 "(C2).\n\n"
 "**Inputs:** `ridge_unit_V6.pickle`, `{sig,emd,li}_input_before.csv`, `emd_li_codes.xlsx`\n\n"
 "**Outputs:** `output/emission_model/{sig,emd,li}_pred.csv`, aggregated & calibrated CSVs"),
("code",
 "from pathlib import Path\n"
 "import sys, pickle\n"
 "import pandas as pd\n"
 "sys.path.insert(0, str(Path.cwd())); import utils\n\n"
 "# ---- CONFIG -------------------------------------------------------------\n"
 "DATA_DIR   = Path('../../data/emission_model')\n"
 "OUT_DIR    = Path('../../output/emission_model')\n"
 "PRED_YEAR  = 2019\n"
 "SCENARIO   = '685Mt'          # one of utils.CALIBRATION_SCENARIOS: 685Mt / 778Mt / 898Mt\n"
 "MODEL_PATH = OUT_DIR / 'ridge_unit_V6.pickle'\n"
 "model = pickle.load(open(MODEL_PATH, 'rb'))"),
("code",
 "# predict at each spatial level\n"
 "preds = {}\n"
 "for scope in ['sig', 'emd', 'li']:\n"
 "    df = utils.engineer_features(utils.load_csv(DATA_DIR / f'{scope}_input_before.csv'))\n"
 "    df = df[df['year'] == PRED_YEAR]\n"
 "    df = utils.predict_units(model, df)\n"
 "    df.to_csv(OUT_DIR / f'{scope}_pred.csv', index=False, encoding='cp949')\n"
 "    preds[scope] = df\n"
 "    print(f'{scope}: {len(df)} units, total pred = {df.pred_total.sum():,.0f}')"),
("code",
 "# ---- finest NON-OVERLAPPING tiling (C2): 읍면동(emd) already covers the whole country, so\n"
 "#      adding 리(li) on top double-counts rural 읍/면. fine_partition drops the 리-parent\n"
 "#      읍/면 from emd and keeps their 리 instead. ----\n"
 "fine  = utils.fine_partition(preds['emd'], preds['li'])\n"
 "naive = pd.concat([preds['emd'], preds['li']], ignore_index=True)   # buggy version, for the report\n"
 "print(f\"area_ha    naive(emd+li) = {naive['area_ha'].sum():,.0f}  ->  fine = {fine['area_ha'].sum():,.0f}  (national ~10,041,000)\")\n"
 "print(f\"pred_total naive         = {naive['pred_total'].sum():,.0f}  ->  fine = {fine['pred_total'].sum():,.0f}  ({naive['pred_total'].sum()/fine['pred_total'].sum():.2f}x)\")\n"
 "by_sig  = utils.aggregate_to(fine, 'Code_sig')\n"
 "by_sido = utils.aggregate_to(fine, 'Code_sido')\n"
 "by_sig.to_csv(OUT_DIR / 'pred_by_sig.csv', index=False, encoding='cp949')\n"
 "by_sido.to_csv(OUT_DIR / 'pred_by_sido.csv', index=False, encoding='cp949')\n"
 "by_sido.head()"),
("code",
 "# calibrate the 시도 totals to a national scenario (685 / 778 / 898 Mt).\n"
 "# TRANSPARENCY (validation-signals §3.4): report the pre-calibration Σ and the factor — never hide it.\n"
 "pre = by_sido['pred_total'].sum()\n"
 "cal, factor = utils.calibrate(by_sido, SCENARIO)\n"
 "print(f'pre-calibration Σ = {pre:,.0f} t  ->  {SCENARIO} target = "
 "{utils.CALIBRATION_SCENARIOS[SCENARIO]:,.0f} t')\n"
 "print(f'scale factor = {factor:.4f}  ({abs(1 - factor) * 100:.1f}% adjustment); "
 "calibrated Σ = {cal.pred_total_cal.sum():,.0f} t')\n"
 "cal.to_csv(OUT_DIR / f'pred_by_sido_{SCENARIO}.csv', index=False, encoding='cp949')\n"
 "cal.head()"),
("code",
 "# (optional) run all three scenarios at once\n"
 "for sc in utils.CALIBRATION_SCENARIOS:\n"
 "    c, f = utils.calibrate(by_sido, sc)\n"
 "    c.to_csv(OUT_DIR / f'pred_by_sido_{sc}.csv', index=False, encoding='cp949')\n"
 "    print(f'{sc}: factor={f:.4f}')"),
("md", "## (optional) Net carbon budget = emission − sink\n\n"
 "`balance_{emd,li}.xlsx` carry an ArcGIS-derived carbon **sink** (column `SUM`). Net budget = "
 "**calibrated** emission − sink, computed on the **non-overlapping `fine` layer** (not emd+li, "
 "which would double-count) and on the calibrated emission so it stays consistent with the "
 "headline totals (I3). Sink rasters are produced externally — confirm their unit matches "
 "emission (t)."),
("code",
 "# net budget at 시군구 level: calibrated emission − sink, on the non-overlapping fine layer.\n"
 "def load_sink(path, code_col):\n"
 "    return pd.read_excel(path)[[code_col, 'SUM']].rename(columns={code_col: 'Code', 'SUM': 'sink'})\n"
 "try:\n"
 "    em = fine.copy()\n"
 "    em['pred_total_cal'] = em['pred_total'] * factor      # reuse the SCENARIO factor (I3: calibrated)\n"
 "    sink = pd.concat([load_sink(DATA_DIR / 'balance_emd.xlsx', 'EMD_CD'),\n"
 "                      load_sink(DATA_DIR / 'balance_li.xlsx',  'LI_CD')], ignore_index=True)\n"
 "    em = em.merge(sink, on='Code', how='left')\n"
 "    em['balance'] = em['pred_total_cal'] - em['sink'].fillna(0)\n"
 "    budget_sig = em.groupby('Code_sig')[['pred_total_cal', 'sink', 'balance']].sum().reset_index()\n"
 "    budget_sig.to_csv(OUT_DIR / 'net_budget_by_sig.csv', index=False, encoding='cp949')\n"
 "    print('net budget saved:', budget_sig.shape, '| verify sink unit == emission unit (t)')\n"
 "except Exception as e:\n"
 "    print('sink step skipped:', type(e).__name__, e)"),
])

for name, data in [("01_data_prep.ipynb", nb01), ("02_train.ipynb", nb02),
                   ("03_predict_aggregate.ipynb", nb03)]:
    p = os.path.join(HERE, name)
    json.dump(data, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("wrote", name)
