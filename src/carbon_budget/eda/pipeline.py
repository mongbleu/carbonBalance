"""EDA pipeline — time-series trends, regional distributions, normalization, correlation.

Procedure: .claude/skills/emissions-eda.md
Agent: eda-statistical-analyzer
"""
from __future__ import annotations

import pandas as pd


def to_wide(long: pd.DataFrame, index: list[str], value: str = "값",
            indicator: str = "지표") -> pd.DataFrame:
    """Pivot the canonical long-format table to wide (indicator columns)."""
    return long.pivot_table(index=index, columns=indicator, values=value, aggfunc="sum")


def describe(long: pd.DataFrame) -> pd.DataFrame:
    """Descriptive stats per indicator (null, skew, min/max/mean/median)."""
    raise NotImplementedError("descriptive stats — see emissions-eda §8")


def normalize(*args, **kwargs):
    """Absolute / per-capita / per-area normalization. See emissions-eda §4."""
    raise NotImplementedError("normalization — see emissions-eda §4")
