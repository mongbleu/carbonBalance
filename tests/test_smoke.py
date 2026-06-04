"""Smoke tests: package imports and config paths resolve to real files."""
from carbon_budget import config


def test_processed_files_exist():
    assert config.METRO_BUDGET.exists()
    assert config.MUNICIPAL_BUDGET.exists()


def test_boundaries_exist():
    assert config.METRO_SHP.exists()
    assert config.MUNICIPAL_SHP.exists()


def test_crs_is_utmk():
    assert config.CRS == "EPSG:5179"
