"""Smoke tests for the emission-downscaling model utils."""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "emission_model"))
import utils  # noqa: E402


def test_feature_list():
    assert len(utils.FEATURES) == 10
    assert "energy" in utils.FEATURES and "VALUE_urban" in utils.FEATURES


def test_calibration_scenarios():
    assert set(utils.CALIBRATION_SCENARIOS) == {"685Mt", "778Mt", "898Mt"}


def test_seed_fixed():
    assert utils.RANDOM_STATE == 42


def test_province_folds_partition():
    """Folds must be an exact, disjoint, deterministic partition of the provinces (C1)."""
    folds = utils.province_folds(range(17), k=5)
    assert len(folds) == 5
    assert sorted(int(c) for f in folds for c in f) == list(range(17))  # no loss / no dup
    seen = set()
    for f in folds:                                                     # disjoint
        s = {int(c) for c in f}
        assert not (s & seen)
        seen |= s
    f2 = utils.province_folds(range(17), k=5)                           # deterministic (seeded)
    assert all((a == b).all() for a, b in zip(folds, f2))


def test_fine_partition_dedup():
    """fine_partition drops 리-parent 읍/면 from emd so emd+li does not double-count (C2)."""
    # 10000001 = urban 동 (no 리); 10000002 = rural 면 with two 리 children
    emd = pd.DataFrame({"Code": [10000001, 10000002], "area_ha": [100.0, 500.0],
                        "pred_total": [10.0, 50.0], "Code_sig": [10000, 10000]})
    li = pd.DataFrame({"Code": [1000000201, 1000000202], "area_ha": [200.0, 300.0],
                       "pred_total": [20.0, 30.0], "Code_sig": [10000, 10000]})
    fine = utils.fine_partition(emd, li)
    codes = set(fine["Code"].tolist())
    assert 10000002 not in codes                       # 리-parent 면 removed
    assert 10000001 in codes                           # urban 동 kept
    assert {1000000201, 1000000202} <= codes           # 리 kept
    # area = 동(100) + 리(200+300) = 600, NOT 동+면+리 = 1100 (the double-count)
    assert fine["area_ha"].sum() == 600.0
    assert fine["pred_total"].sum() == 60.0
