"""Carbon-budget accounting: net = gross − removals, and identity/reconciliation checks.

Procedure: .claude/skills/carbon-budget-accounting.md
Rules: .claude/rules/methodology.md (§2.1 definition, §2.2 check), validation-signals.md
Agent: carbon-accounting-designer
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def net_budget(gross: pd.Series, removals_abs: pd.Series) -> pd.Series:
    """Net carbon budget = gross − |removals|. Removals are passed as positive magnitudes.

    Negative result ⇒ removals dominate (a net sink).
    """
    return gross - removals_abs.abs()


def check_identity(
    gross: pd.Series, removals_abs: pd.Series, net: pd.Series, rtol: float = 1e-6
) -> pd.Series:
    """Cell-wise check that gross − |removals| == net (methodology §2.2).

    Returns a boolean Series flagging rows that FAIL the identity (use before mapping).
    """
    expected = gross - removals_abs.abs()
    ok = np.isclose(expected, net, rtol=rtol, equal_nan=True)
    return ~pd.Series(ok, index=net.index)


def reconcile_metro_vs_municipal(*args, **kwargs):
    """Check Σ(municipal) ≈ metro per (CTPRVN_CD, year, indicator).

    See carbon-budget-accounting.md §5. TODO: implement once code mapping is fixed.
    """
    raise NotImplementedError("metro↔municipal reconciliation — see accounting skill §5")
