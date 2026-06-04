"""Load and parse GHG inventory / regional-statistics workbooks into long format.

Procedure: .claude/skills/ghg-inventory-data.md
Agent: inventory-data-curator
"""
from __future__ import annotations

import pandas as pd

from carbon_budget import config


def load_metro_budget() -> pd.DataFrame:
    """Long-format metro table: 시도 | 지표 | 연도 | 연료 구분 | 값."""
    return pd.read_excel(config.METRO_BUDGET)


def load_municipal_budget() -> pd.DataFrame:
    """Long-format municipal table: 시도 | 시군구 | 지표 | 연도 | 연료 구분 | 값."""
    return pd.read_excel(config.MUNICIPAL_BUDGET)


def load_national_inventory(guideline: str = "ipcc2006") -> pd.DataFrame:
    """National inventory 1990–2023 for a single guideline vintage.

    Args:
        guideline: "ipcc2006" or "ipcc1996". Vintages must not be mixed
            (see .claude/rules/methodology.md §2.4).
    """
    path = config.NATIONAL_RAW / f"national_ghg_inventory_1990_2023_{guideline}.xlsx"
    if not path.exists():
        raise FileNotFoundError(path)
    # TODO: sheet/header layout differs by file — parse to a tidy frame.
    raise NotImplementedError("national inventory parsing — see ghg-inventory-data §3")
