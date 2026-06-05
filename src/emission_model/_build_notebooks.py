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
 "emission. Determinism comes from the **seeded train/val split** (`RANDOM_STATE`).\n\n"
 "**Input:** `output/emission_model/training_table.csv` (from 01)\n\n"
 "**Output:** `output/emission_model/ridge_unit_V6.pickle` + `coef_V6.csv`"),
("code",
 "from pathlib import Path\n"
 "import sys, pickle\n"
 "import pandas as pd\n"
 "from sklearn.model_selection import train_test_split\n"
 "sys.path.insert(0, str(Path.cwd())); import utils\n\n"
 "# ---- CONFIG -------------------------------------------------------------\n"
 "OUT_DIR      = Path('../../output/emission_model')\n"
 "ALPHA        = 0.25\n"
 "POSITIVE     = True\n"
 "TEST_SIZE    = 0.30\n"
 "RANDOM_STATE = utils.RANDOM_STATE   # 42\n"
 "MODEL_PATH   = OUT_DIR / 'ridge_unit_V6.pickle'"),
("code",
 "training = pd.read_csv(OUT_DIR / 'training_table.csv')\n"
 "X = training[utils.FEATURES]\n"
 "y = training['label_unit']\n"
 "X_tr, X_val, y_tr, y_val = train_test_split(X, y, test_size=TEST_SIZE,\n"
 "                                            random_state=RANDOM_STATE)\n"
 "X_tr.shape, X_val.shape"),
("code",
 "model = utils.train_ridge(X_tr, y_tr, alpha=ALPHA, positive=POSITIVE)\n"
 "metrics = utils.evaluate(model, X_val, y_val)\n"
 "print({k: round(v, 4) for k, v in metrics.items()})"),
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
("md", "> **Note:** the retrained model is methodologically identical to the original V6 but "
 "will not be bit-identical (the original had no fixed seed and carried some degenerate "
 "columns). Compare `coef_V6.csv` and the val R² against the archived `model_pkl/ridge_unit_V6` "
 "to confirm they agree."),
])

# ---------------------------------------------------------------- 03 predict + aggregate
nb03 = nb([
("md", "# 03 · Predict, aggregate & calibrate\n\n"
 "Apply the trained model to 시군구 / 읍면동 / 리, build totals "
 "(`pred_total = pred_unit × area_ha`), aggregate 읍면동+리 → 시군구 → 시도, and calibrate to the "
 "national-total scenarios.\n\n"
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
 "# aggregate 읍면동 + 리 -> 시군구 and -> 시도\n"
 "emd_li = pd.concat([preds['emd'], preds['li']], axis=0)\n"
 "by_sig  = utils.aggregate_to(emd_li, 'Code_sig')\n"
 "by_sido = utils.aggregate_to(emd_li, 'Code_sido')\n"
 "by_sig.to_csv(OUT_DIR / 'pred_by_sig.csv', index=False, encoding='cp949')\n"
 "by_sido.to_csv(OUT_DIR / 'pred_by_sido.csv', index=False, encoding='cp949')\n"
 "by_sido.head()"),
("code",
 "# calibrate the 시도 totals to a national scenario (685 / 778 / 898 Mt)\n"
 "cal, factor = utils.calibrate(by_sido, SCENARIO)\n"
 "print(f'{SCENARIO}: scale factor = {factor:.4f}, "
 "calibrated national sum = {cal.pred_total_cal.sum():,.0f} t')\n"
 "cal.to_csv(OUT_DIR / f'pred_by_sido_{SCENARIO}.csv', index=False, encoding='cp949')\n"
 "cal.head()"),
("code",
 "# (optional) run all three scenarios at once\n"
 "for sc in utils.CALIBRATION_SCENARIOS:\n"
 "    c, f = utils.calibrate(by_sido, sc)\n"
 "    c.to_csv(OUT_DIR / f'pred_by_sido_{sc}.csv', index=False, encoding='cp949')\n"
 "    print(f'{sc}: factor={f:.4f}')"),
("md", "## (optional) Net carbon budget = emission − sink\n\n"
 "The archived `balance_{emd,li}.xlsx` carry an ArcGIS-derived carbon **sink** (column `SUM`, "
 "grid carbon). Net budget = `pred_total − sink`. This depends on the externally-produced sink "
 "rasters, so it is kept separate from the model pipeline above."),
("code",
 "# join the sink and compute net budget at 시군구 level (requires the balance_*.xlsx sink data)\n"
 "def load_sink(path, code_col):\n"
 "    s = pd.read_excel(path)[[code_col, 'SUM']].rename(columns={code_col: 'Code', 'SUM': 'sink'})\n"
 "    return s\n"
 "try:\n"
 "    sink = pd.concat([load_sink(DATA_DIR / 'balance_emd.xlsx', 'EMD_CD'),\n"
 "                      load_sink(DATA_DIR / 'balance_li.xlsx',  'LI_CD')], axis=0)\n"
 "    em = emd_li.merge(sink, left_on='Code', right_on='Code', how='left')\n"
 "    em['balance'] = em['pred_total'] - em['sink'].fillna(0)\n"
 "    budget_sig = em.groupby('Code_sig')[['pred_total', 'sink', 'balance']].sum().reset_index()\n"
 "    budget_sig.to_csv(OUT_DIR / 'net_budget_by_sig.csv', index=False, encoding='cp949')\n"
 "    print('net budget saved:', budget_sig.shape)\n"
 "except Exception as e:\n"
 "    print('sink step skipped:', type(e).__name__, e)"),
])

for name, data in [("01_data_prep.ipynb", nb01), ("02_train.ipynb", nb02),
                   ("03_predict_aggregate.ipynb", nb03)]:
    p = os.path.join(HERE, name)
    json.dump(data, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("wrote", name)
