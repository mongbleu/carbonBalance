"""Smoke tests for the emission-downscaling model utils."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "emission_model"))
import utils  # noqa: E402


def test_feature_list():
    assert len(utils.FEATURES) == 10
    assert "energy" in utils.FEATURES and "VALUE_urban" in utils.FEATURES


def test_calibration_scenarios():
    assert set(utils.CALIBRATION_SCENARIOS) == {"685Mt", "778Mt", "898Mt"}


def test_seed_fixed():
    assert utils.RANDOM_STATE == 42
