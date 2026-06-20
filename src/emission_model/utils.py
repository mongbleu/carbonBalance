"""Shared utilities for the carbon-emission downscaling model (clean rebuild).

Pipeline (see the three notebooks 01/02/03):
    01_data_prep        ctprvn_input_before.csv --augment--> training table (per-area unit)
    02_train            training table --Ridge(positive)--> ridge_unit_V6 model
    03_predict_aggregate model + sig/emd/li inputs --> pred_total --> aggregate / calibrate / net-budget

Rebuilt from the original archive notebooks (model_try5 / modelTry5_SigEmdLi / df_augment_all /
makeSiodSum). Behaviour-preserving where it matters, but with: explicit feature list, fixed random
seed, no hardcoded absolute/UNC paths, deduplicated logic, and documented quirks.
"""
from __future__ import annotations

from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd

# --------------------------------------------------------------------------------------
# Canonical configuration (import or override from a notebook CONFIG cell)
# --------------------------------------------------------------------------------------

# Model input features (after engineering). These are the meaningful predictors used by the
# original V6 model. `area_ha` is intentionally NOT a feature — it is used for per-area
# normalization and to convert the per-area prediction back to a total.
FEATURES: list[str] = [
    "Population",   # 인구
    "VALUE_121",    # 공업지역 industrial
    "VALUE_151",    # 공항 airport
    "VALUE_152",    # 항만 port
    "VALUE_153",    # 철도 railway
    "VALUE_154",    # 도로 road
    "VALUE_161",    # 환경기초시설 environmental-infrastructure
    "VALUE_251",    # 목장/양식장 livestock/aquaculture
    "energy",       # 에너지 generation
    "VALUE_urban",  # 시가지 = VALUE_living + VALUE_work + VALUE_public
]

# Korean ↔ English label map (for readable coefficient tables / figures)
FEATURE_KOR = {
    "Population": "인구", "VALUE_121": "공업지역", "VALUE_151": "공항", "VALUE_152": "항만",
    "VALUE_153": "철도", "VALUE_154": "도로", "VALUE_161": "환경기초시설",
    "VALUE_251": "목장양식장", "energy": "에너지", "VALUE_urban": "시가지",
}

TARGET = "label"          # raw emission column in ctprvn_input_before.csv
AREA = "area_ha"          # area in hectares
M2_PER_HA = 10_000        # 1 ha = 10,000 m^2
RANDOM_STATE = 42

# National-total calibration scenarios (Mt CO2eq -> t)
CALIBRATION_SCENARIOS = {"685Mt": 685e6, "778Mt": 778e6, "898Mt": 898e6}


# --------------------------------------------------------------------------------------
# I/O
# --------------------------------------------------------------------------------------

def load_csv(path: str | Path) -> pd.DataFrame:
    """Read a CarbonEmission CSV (all of them are cp949-encoded)."""
    return pd.read_csv(path, encoding="cp949")


# --------------------------------------------------------------------------------------
# Feature engineering
# --------------------------------------------------------------------------------------

def engineer_features(df: pd.DataFrame) -> pd.DataFrame:
    """Standardize column names and derive VALUE_urban.

    Handles all schemas safely:
      - ctprvn: has Population/Building/area_ha already.
      - emd/li: have only lowercase pop/building (the real values) + area_ha_y → rename.
      - sig: carries BOTH an empty lowercase `pop`/`building` AND the populated capitalized
        `Population`/`Building`; keep the capitalized one and drop the empty duplicate.
    """
    df = df.copy()
    if "area_ha_y" in df.columns and AREA not in df.columns:
        df = df.rename(columns={"area_ha_y": AREA})
    for low, cap in [("pop", "Population"), ("building", "Building")]:
        if cap in df.columns:
            if low in df.columns:
                df = df.drop(columns=[low])          # capitalized col is the populated one
        elif low in df.columns:
            df = df.rename(columns={low: cap})       # only lowercase exists → it's the real one
    df["VALUE_urban"] = df[["VALUE_living", "VALUE_work", "VALUE_public"]].sum(axis=1)
    df = df.loc[:, ~df.columns.duplicated()]         # safety: never emit duplicate columns
    return df


def to_unit(df: pd.DataFrame, features: list[str] = FEATURES) -> pd.DataFrame:
    """Per-area normalization used by the original V6 model (kept for parity).

    NOTE (documented quirk): features are normalized per m^2 (÷ area_ha·10⁴) while the
    target is normalized per ha (÷ area_ha). The scale difference is absorbed into the
    fitted coefficients; train and predict must use the *same* transform, which they do.
    Returns a copy with `features` divided by (area_ha · 10⁴).
    """
    out = df.copy()
    denom = out[AREA].to_numpy() * M2_PER_HA
    for col in features:
        out[col] = out[col].to_numpy() / denom
    return out


# --------------------------------------------------------------------------------------
# Data augmentation (spatial-combination upsampling)
# --------------------------------------------------------------------------------------

def build_augmented(ctprvn: pd.DataFrame, years=(2018, 2019),
                    features: list[str] = FEATURES, target: str = TARGET) -> pd.DataFrame:
    """Augment the 17 시도 by summing every non-empty combination of provinces, per year.

    For each year, generates all C(17, k) combinations (k = 1..17 → 2¹⁷−1 = 131,071 rows) and
    sums the features, the target, and area over each combination. This teaches the model the
    emission↔driver relationship across many spatial scales so it generalizes to 시군구/읍면동/리.

    Returns a tidy table with columns: features + [target, AREA, 'year', 'n_units'].
    """
    cols = features + [target, AREA]
    frames = []
    for year in years:
        block = ctprvn[ctprvn["year"] == year]
        # land-use / count features: absence means 0, not missing. Filling here prevents a
        # single NaN province from nullifying every combination that contains it.
        mat = block[cols].fillna(0).to_numpy(dtype=float)  # (17, F+2)
        n = mat.shape[0]
        rows, nunits = [], []
        for k in range(1, n + 1):
            for combo in combinations(range(n), k):
                rows.append(mat[list(combo)].sum(axis=0))
                nunits.append(k)
        aug = pd.DataFrame(rows, columns=cols)
        aug["year"] = year
        aug["n_units"] = nunits
        frames.append(aug)
    return pd.concat(frames, ignore_index=True)


def make_training_table(aug: pd.DataFrame, features: list[str] = FEATURES,
                        target: str = TARGET) -> pd.DataFrame:
    """From augmented totals → per-area unit features + per-ha unit target (the model's Xy)."""
    unit = to_unit(aug, features)
    unit["label_unit"] = aug[target].to_numpy() / aug[AREA].to_numpy()
    keep = features + ["label_unit", AREA, "year", "n_units"]
    return unit[keep].replace([np.inf, -np.inf], np.nan).dropna(subset=features + ["label_unit"])


# --------------------------------------------------------------------------------------
# Model
# --------------------------------------------------------------------------------------

def train_ridge(X: pd.DataFrame, y: pd.Series, alpha: float = 0.25,
                positive: bool = True):
    """Fit the canonical V6 estimator: Ridge(alpha=0.25, positive=True).

    (Ridge has no random_state; determinism comes from the seeded train/val split upstream.)
    """
    from sklearn.linear_model import Ridge
    model = Ridge(alpha=alpha, positive=positive)
    model.fit(X, y)
    return model


def evaluate(model, X: pd.DataFrame, y: pd.Series) -> dict:
    from sklearn.metrics import mean_squared_error, mean_absolute_error, r2_score
    pred = model.predict(X)
    return {"r2": r2_score(y, pred), "mse": mean_squared_error(y, pred),
            "mae": mean_absolute_error(y, pred)}


def feature_coef(model, features: list[str] = FEATURES) -> pd.DataFrame:
    """Coefficient table (descending), with Korean labels and the intercept."""
    df = pd.DataFrame({"feature": list(model.feature_names_in_), "coef": model.coef_})
    df["kor"] = df["feature"].map(FEATURE_KOR)
    df = pd.concat([df, pd.DataFrame([{"feature": "intercept", "coef": float(model.intercept_),
                                       "kor": "절편"}])], ignore_index=True)
    return df.sort_values("coef", ascending=False).reset_index(drop=True)


# --------------------------------------------------------------------------------------
# Validation — province-grouped K-fold (honest generalization estimate)
# --------------------------------------------------------------------------------------

def province_folds(codes, k: int = 5, random_state: int = RANDOM_STATE) -> list[np.ndarray]:
    """Partition the base province codes into k near-equal, disjoint groups (seeded).

    Round-robin over a seeded permutation, so fold sizes differ by at most 1. Used by
    `grouped_cv` so train and validation combinations never share a base province.
    """
    codes = np.sort(np.asarray(codes))
    perm = np.random.default_rng(random_state).permutation(len(codes))
    return [codes[perm[i::k]] for i in range(k)]


def grouped_cv(ctprvn: pd.DataFrame, k: int = 5, years=(2018, 2019), alpha: float = 0.25,
               positive: bool = True, features: list[str] = FEATURES, target: str = TARGET,
               random_state: int = RANDOM_STATE):
    """Province-grouped K-fold CV — the honest generalization estimate.

    Held-out provinces are removed *before* augmentation, so a base province never appears in
    both train and validation::

        for each fold f:
            train = augment(provinces NOT in f);  val = augment(provinces in f)
            fit Ridge(alpha, positive) on train;  score on val

    Why not a random split of the fully-augmented table? Every augmented row is an
    area-weighted average of the same 17 provinces, so a random split puts near-duplicate
    combinations (e.g. {A,B} and {A,B,C}) on both sides — the val R² becomes an interpolation
    score, not generalization (leakage). And why average? Reporting the single best fold (the
    original notebook's habit) is optimistic by construction.

    Returns ``(per_fold_df, summary)``. Quote ``summary['r2_mean'] ± summary['r2_std']``.
    ``summary['r2_max']`` is included only to show what the old "best fold" choice would have
    reported — do not headline it. Folds are small (each holds out a few provinces), so
    per-fold R² is volatile and can be negative; that is the real difficulty of extrapolating
    across provinces, not a bug.
    """
    codes = np.sort(ctprvn["Code"].unique())
    if not 2 <= k <= len(codes):
        raise ValueError(f"k must be in [2, {len(codes)}] (got {k})")
    rows = []
    for f, val_codes in enumerate(province_folds(codes, k, random_state)):
        train_codes = np.setdiff1d(codes, val_codes)
        tr = make_training_table(build_augmented(ctprvn[ctprvn["Code"].isin(train_codes)],
                                                 years=years, features=features, target=target),
                                 features=features, target=target)
        va = make_training_table(build_augmented(ctprvn[ctprvn["Code"].isin(val_codes)],
                                                 years=years, features=features, target=target),
                                 features=features, target=target)
        model = train_ridge(tr[features], tr["label_unit"], alpha=alpha, positive=positive)
        sc = evaluate(model, va[features], va["label_unit"])
        rows.append({"fold": f, "n_val_prov": len(val_codes),
                     "n_train_rows": len(tr), "n_val_rows": len(va), **sc})
    cv = pd.DataFrame(rows)
    summary = {"k": k,
               "r2_mean": cv["r2"].mean(), "r2_std": cv["r2"].std(),
               "mae_mean": cv["mae"].mean(), "mae_std": cv["mae"].std(),
               "mse_mean": cv["mse"].mean(),
               "r2_max": cv["r2"].max()}   # what the old "best fold" bug would report
    return cv, summary


# --------------------------------------------------------------------------------------
# Prediction & aggregation
# --------------------------------------------------------------------------------------

def predict_units(model, df: pd.DataFrame, features: list[str] = FEATURES,
                  clip_negative: bool = True, fillna: bool = True) -> pd.DataFrame:
    """Predict per-area unit emission, then total = unit × area_ha.

    `df` must already be engineered (engineer_features). Returns df + ['pred_unit','pred_total'].
    Original code force-recomputed negatives oddly; here we simply clip negatives to 0
    (emission intensity cannot be negative), which is cleaner and documented.

    `fillna` (default True) fills missing land-use / driver features with 0 *before*
    normalization — symmetric with the training path, where `build_augmented` fills NaN→0
    (absence of a land-use class means 0, not missing). Without it a single NaN feature makes
    sklearn raise at predict time; train/predict parity is the point (I2).
    """
    out = df.copy()
    if fillna:
        out[features] = out[features].fillna(0)
    unit = to_unit(out, features)
    pred_unit = model.predict(unit[features])
    if clip_negative:
        pred_unit = np.clip(pred_unit, 0, None)
    out["pred_unit"] = pred_unit
    out["pred_total"] = out["pred_unit"] * out[AREA]
    return out


def fine_partition(emd_pred: pd.DataFrame, li_pred: pd.DataFrame,
                   code_col: str = "Code") -> pd.DataFrame:
    """Non-overlapping finest tiling of the country for upward aggregation (C2 fix).

    The 읍면동 (emd) layer already tiles the whole country — its area sums to the national
    total. The 리 (li) layer further decomposes the *rural* 읍/면 into villages. So
    ``concat([emd, li])`` double-counts every 읍/면 that has 리 children (verified: emd∪li ≈
    1.9× the national area; predicted total ≈ 1.6× inflated). The correct finest partition
    keeps the 읍면동 rows that are *not* parents of any 리 (urban 동 + 읍/면 with no 리 detail)
    and replaces the rest with their 리::

        fine = {emd rows whose code is not a 리-parent}  ∪  {all 리 rows}

    `li` codes are 10-digit (시도2·시군구3·읍면동3·리2); the parent 읍면동 is ``li_code // 100``.
    Calibration would otherwise rescale the inflated national total back to the scenario,
    silently passing the double-count through as a distorted spatial distribution.
    """
    parents = set((li_pred[code_col].astype("int64") // 100).tolist())
    keep = emd_pred[~emd_pred[code_col].astype("int64").isin(parents)]
    return pd.concat([keep, li_pred], ignore_index=True)


def aggregate_to(df_pred: pd.DataFrame, by: str,
                 value_cols=("pred_total",)) -> pd.DataFrame:
    """Sum predictions up to a coarser admin level (by = 'Code_sig' or 'Code_sido')."""
    return df_pred.groupby(by)[list(value_cols)].sum().reset_index()


def calibrate(df: pd.DataFrame, scenario: str, total_col: str = "pred_total") -> pd.DataFrame:
    """Scale predictions so the national sum matches a scenario total (685/778/898 Mt).

    A single mass-preserving (pycnophylactic) factor that redistributes a *known* national
    total over the predicted spatial pattern — standard downscaling, distinct from the
    fudge-factor forbidden by `validation-signals §3.2` (tuning an estimate to hide a
    discrepancy). Per §3.4 the factor and the pre-calibration Σ must be REPORTED, not silently
    applied (see notebook 03). Returns ``(df + '{total_col}_cal', factor)``.
    """
    if scenario not in CALIBRATION_SCENARIOS:
        raise ValueError(f"scenario must be one of {list(CALIBRATION_SCENARIOS)}")
    target_t = CALIBRATION_SCENARIOS[scenario]
    factor = target_t / df[total_col].sum()
    out = df.copy()
    out[f"{total_col}_cal"] = out[total_col] * factor
    return out, factor
