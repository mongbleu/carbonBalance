# -*- coding: utf-8 -*-
"""Shared parser for GIR regional GHG inventory workbooks (지역온실가스인벤토리).

Raw layout (verified against data/raw/regional_ghg_2025/regional_ghg_2025_NN_*.xlsx):
  - One workbook per 시도. Sheets: '바로가기' (index) + '{시도}_{지역}(vkt)' / '(연료)' pairs.
    지역 = '광역' (the 시도 total) or each 기초(시군구) name or '기타'.
  - Each data sheet has TWO side-by-side blocks separated by a blank column:
      LEFT  = 직접 (Direct),  RIGHT = 간접 (Indirect).
    Header rows ~0..4 (바로가기 / 직접·간접 / CO2eq / '단위 : Gg CO2eq.' / '06 KRF'...),
    then a row  구분 | 광역 | 기초 | 2010 | 2011 | ... | 2023   (years 2010..2023).
    Data rows below: col0 = 구분(category: 총배출량/순배출량/에너지/A.연료연소/1.에너지산업/...),
    col1 = 시도명, col2 = 지역명(광역 or 시군구), then 14 year columns.

Unit is **Gg CO2eq** (read from the '단위' cell) -> converted to **tCO2eq** (× 1000).
The spec's "Gt to ton" is a Gg/Gt typo; we verify the actual unit cell (methodology §2.5).
"""
from __future__ import annotations
import os
import re
import glob

import pandas as pd

YEARS = list(range(2010, 2024))           # 2010..2023 (14 years)
RAW_DIR = "data/raw/regional_ghg_2025"

# Canonical 시도 short-name -> CTPRVN_CD (2-digit, GIR). Validated against the GIR
# metro boundary at runtime (see assert_codes_match_gir) — GIR is the reference.
SIDO2CODE = {
    "서울": "11", "부산": "26", "대구": "27", "인천": "28", "광주": "29",
    "대전": "30", "울산": "31", "세종": "36", "경기": "41", "강원": "42",
    "충북": "43", "충남": "44", "전북": "45", "전남": "46", "경북": "47",
    "경남": "48", "제주": "50",
}


def find_files() -> list[str]:
    fs = sorted(glob.glob(os.path.join(RAW_DIR, "regional_ghg_2025_*_*.xlsx")))
    if not fs:
        raise FileNotFoundError(f"no regional GHG workbooks under {RAW_DIR}")
    return fs


def _to_year(v):
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return None


def _locate_header(raw: pd.DataFrame) -> int:
    """Row index whose first three cells == 구분 / 광역 / 기초."""
    for i in range(min(14, len(raw))):
        c = [str(raw.iat[i, j]).strip() for j in range(3)]
        if c == ["구분", "광역", "기초"]:
            return i
    raise ValueError("header row (구분|광역|기초) not found")


def _unit_factor(raw: pd.DataFrame) -> tuple[str, float]:
    """Locate the '단위' cell and return (unit_text, factor_to_tonnes). MUST find Gg."""
    for v in raw.values.ravel():
        if isinstance(v, str) and "단위" in v:
            if "Gg" in v:
                return v.strip(), 1000.0           # 1 Gg CO2eq = 1000 t
            raise ValueError(f"unexpected unit cell (not Gg): {v!r}")
    raise ValueError("unit cell ('단위 : Gg CO2eq.') not found")


def parse_sheet(raw: pd.DataFrame, standard: str) -> pd.DataFrame:
    """Parse one (vkt|연료) sheet -> tidy long-form (value already in tCO2eq)."""
    hr = _locate_header(raw)
    unit, factor = _unit_factor(raw)

    # left (Direct) year columns at 3..3+13; verify
    left_years = [_to_year(raw.iat[hr, 3 + k]) for k in range(len(YEARS))]
    assert left_years == YEARS, f"left year header mismatch: {left_years}"

    # right (Indirect) block starts at the 2nd '구분' in the header row
    hdr = [str(x).strip() for x in raw.iloc[hr].tolist()]
    gubun = [j for j, x in enumerate(hdr) if x == "구분"]
    assert len(gubun) >= 2, f"expected 2 '구분' header cols, got {gubun}"
    rc = gubun[1]
    right_years = [_to_year(raw.iat[hr, rc + 3 + k]) for k in range(len(YEARS))]
    assert right_years == YEARS, f"right year header mismatch: {right_years}"

    recs = []
    for i in range(hr + 1, len(raw)):
        for base, flow in ((0, "Direct"), (rc, "Indirect")):
            cat = raw.iat[i, base]
            if not isinstance(cat, str) or not cat.strip():
                continue
            sido = str(raw.iat[i, base + 1]).strip()
            region = str(raw.iat[i, base + 2]).strip()
            for k, yr in enumerate(YEARS):
                val = raw.iat[i, base + 3 + k]
                if pd.notna(val):
                    try:
                        v = float(val)
                    except (TypeError, ValueError):
                        continue
                    recs.append((re.sub(r"\s+", " ", cat.strip()), sido, region,
                                 yr, flow, v * factor))
    df = pd.DataFrame(recs, columns=["category", "sido", "region", "year", "flow", "value_tco2eq"])
    df["standard"] = standard
    df["unit_src"] = unit
    return df


def _classify_sheet(sheet: str):
    """Return (level, standard) or None. level in {'metro','basic'}."""
    m = re.match(r"^(.*)\((vkt|연료)\)$", sheet)
    if not m:
        return None
    base, std = m.group(1), ("vkt" if m.group(2) == "vkt" else "fuel")
    region = base.split("_", 1)[1] if "_" in base else base
    level = "metro" if region == "광역" else "basic"
    return level, std


def parse_files(level: str, files: list[str] | None = None) -> pd.DataFrame:
    """Parse all workbooks, keeping sheets of the requested level ('metro'|'basic')."""
    files = files or find_files()
    out = []
    for f in files:
        xl = pd.ExcelFile(f)
        for sh in xl.sheet_names:
            if sh == "바로가기":
                continue
            cls = _classify_sheet(sh)
            if cls is None or cls[0] != level:
                continue
            raw = pd.read_excel(xl, sheet_name=sh, header=None)
            d = parse_sheet(raw, cls[1])
            d["src_file"] = os.path.basename(f)
            d["src_sheet"] = sh
            out.append(d)
    if not out:
        raise RuntimeError(f"no '{level}' sheets parsed")
    return pd.concat(out, ignore_index=True)


def gir_metro_names(shp="data/raw/boundaries/metro_gir_2024.shp") -> pd.DataFrame:
    """CTPRVN_CD -> Korean/English names from the GIR metro boundary (reference)."""
    import geopandas as gpd
    g = gpd.read_file(shp)
    return (g[["CTPRVN_CD", "CTP_KOR_NM", "CTP_ENG_NM"]]
            .astype({"CTPRVN_CD": str}).drop_duplicates().reset_index(drop=True))


def assert_codes_match_gir():
    """GIR-reference check: every SIDO2CODE value must exist in the GIR metro boundary."""
    gir = set(gir_metro_names()["CTPRVN_CD"])
    ours = set(SIDO2CODE.values())
    missing = ours - gir
    assert not missing, f"SIDO2CODE codes absent from GIR metro: {missing}"
    return gir == ours
