# -*- coding: utf-8 -*-
"""comen_kiea · Stage 1 — 집단에너지편람(KIEA) PDF → long-form production by energy source.

Spec (Prompt-Data-Preprocess.xlsx, row 3, preprocess_1):
  1_long-form of production statistics
  2_Extract production from the PDF by energy sources
  *energy source: 전기_지역냉난방부문, 전기_산업단지부문, 열_지역냉난방부문, 열_산업단지부문
  first_output: 6_comen_KIEA_<start>_<end>_production.csv

SOURCE (data/raw/CommunityEnergy/집단에너지사업편람{YYYY}_{YYYY}통계.pdf):
  The 2nd YYYY in each filename is the STATISTICS year. Editions present cover
  statistics years 2018..2024 only (spec asked 2012-2024 → 2012-2017 GAP, flagged).

LAYOUT (verified by inspecting 2018/2021/2024 editions):
  Section Ⅲ "운영실적" reports production PER 사업자(operator), grouped into
  3 sector blocks (지역냉난방 / 산업단지 / 병행), each with two metric tables:
    - 전기생산량(MWh):  columns 번호·사업자·[자체생산]·한전수전·계
    - 열생산량(Gcal):   columns 번호·사업자·[자체생산 CHP/보일러/기타/소계]·외부수열·계
  We extract 자체생산 (the operator's OWN output):
    전기 자체생산 (MWh)   /  열 자체생산 소계 (Gcal)
  (한전수전 = electricity bought from KEPCO and 외부수열 = heat received from others
   are NOT the operator's production → excluded.)

  ⚠ The 편람 has NO per-사업장(site) production breakdown — production is reported
    per 사업자(operator). The finest production granularity is therefore the OPERATOR;
    we record operator as the unit. (Documented in the stage-2 join.)
  ⚠ 병행(parallel) operators run BOTH district-heating and industrial; the 편람 lists
    them in a 3rd block. We keep section literal: region / industrial / parallel.
  ⚠ "구역전기사업자(CES)" appended block (newer editions) is a distinct operator type
    reporting the same 열/전기 생산량 by 지역냉난방/산업단지 — we INCLUDE it (it is energy
    produced within the 편람 scope) and tag is_ces=True for transparency.
  ⚠ 2022_2021 edition is CID-font-encoded (operator names + numbers as (cid:NNNN)).
    Digits decode via a fixed CID map; operator names are unrecoverable from glyphs,
    so for that one edition operator names are recovered by 번호-position from the
    adjacent clean editions (2020 & 2022). Documented in the report.

Units (raw, as printed in the 편람 — confirmed in headers):
  전기 자체생산 → MWh ;  열 자체생산 → Gcal .  (NO conversion in stage 1; kept raw.)

Output: data/processed/first/6_comen_KIEA_2018_2024_production.csv
Columns: operator, energy_source, sector, metric, year, production, unit_src, is_ces, edition_file
"""
from __future__ import annotations
import glob
import os
import re
import sys
from pathlib import Path

import pandas as pd
import pdfplumber

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

RAW = "data/raw/CommunityEnergy"
OUT = Path("data/processed/first")

# CID glyph map for the 2022_2021 edition (digits/punct only; names handled separately)
CID_DIGIT = {17: "0", 18: "1", 19: "2", 20: "3", 21: "4", 22: "5",
             23: "6", 24: "7", 25: "8", 26: "9", 13: ",", 15: ".", 14: "-", 1: ""}

# Section markers in page text (order: parallel BEFORE region so '냉난방 및 산업단지 병행'
# isn't mis-caught as region). Each returns the section the page STARTS/continues.
SECTION_PATTERNS = [
    ("parallel",   re.compile(r"병행\s*부문|\(4\)[^\n]*병행|지역냉난방\s*및\s*산업단지\s*병행|^\s*ㅇ[^\n]*병행")),
    ("industrial", re.compile(r"산업단지\s*부문|\(3\)\s*산업단지|ㅇ\s*산업단지")),
    ("region",     re.compile(r"지역냉난방\s*부문|\(2\)\s*지역냉난방|ㅇ\s*지역냉난방")),
]
# the CES (구역전기) appendix block has its own header line:
CES_RE = re.compile(r"구역전기\s*사업자\s*현황|라\.\s*구역전기")

# the 4 spec energy sources keyed by (metric, sector)
ENERGY_SOURCE = {
    ("E", "region"):     "전기_지역냉난방부문",
    ("E", "industrial"): "전기_산업단지부문",
    ("H", "region"):     "열_지역냉난방부문",
    ("H", "industrial"): "열_산업단지부문",
    # 병행 operators do both; recorded as their own labels, resolved in stage 2
    ("E", "parallel"):   "전기_병행부문",
    ("H", "parallel"):   "열_병행부문",
}


def stat_year(path: str) -> int:
    return int(re.search(r"_(\d{4})통계", os.path.basename(path)).group(1))


def is_cid(text: str) -> bool:
    return text.count("(cid:") > 50


def cid_decode_num(cell) -> str:
    """Decode a CID-glyph numeric cell to a plain number string."""
    if cell is None:
        return ""
    out = []
    for m in re.findall(r"\(cid:(\d+)\)", str(cell)):
        out.append(CID_DIGIT.get(int(m), "?"))
    return "".join(out)


def to_num(s):
    if s is None:
        return None
    s = str(s).replace(",", "").replace('"', "").strip()
    if s in ("", "-", "--", "?"):
        return None
    try:
        return float(s)
    except ValueError:
        return None


def header_metric(tbl) -> str | None:
    """Identify per-operator production tables ONLY.
    Per-operator tables use units (MWh)/(Gcal); the Section-Ⅴ 연도별 추이 tables use
    (천MWh)/(천Gcal) and a 년도 first column → EXCLUDED here. Sales (판매량) excluded."""
    head = " ".join(" ".join(str(c) for c in (r or []) if c) for r in tbl[:3])
    if "판매량" in head:
        return None
    if "천MWh" in head or "천Gcal" in head:
        return None                      # 연도별 추이 trend table
    if "전기생산량" in head and "(MWh" in head:
        return "E"
    if "열생산량" in head and "(Gcal" in head:
        return "H"
    return None


SKIP_NAMES = {"사업자", "자체생산", "CHP", "PLB", "보일러", "기타", "소계", "계", "합계",
              "점유율(%)", "외부수열", "한전수전", "역송", "직판", "부문", "구분",
              "비중 (%)", "비중(%)", "타사업자 송열", "열전용보일러", "내부공정열",
              "자체생산 외부수열", "주택용", "상업업무용", "공공용", "산업용"}
SKIP_RE = re.compile(r"생산량|판매량|점유율|^소\s*계$|^계$|^합\s*계$|^부문$|^구분$|"
                     r"자체생산.*외부수열|^CHP|열전용|내부공정")


def self_col_index(tbl, metric):
    """Column index of 자체생산(전기) / 자체생산-소계(열), header-driven & layout-robust.

    전기: the cell labelled '자체생산' (default index 2).
    열:   the self-production subtotal column. Header may label it '소계' or just '계'.
          Robust rule: it is the column IMMEDIATELY BEFORE the '외부수열' column.
          (Self block = CHP, 보일러/PLB, 기타, [소계] | 외부수열 | 합계.)
    """
    hdr_cells = {}  # col_idx -> joined header text across the first 3 rows
    for r in tbl[:3]:
        for j, c in enumerate(r or []):
            if c:
                hdr_cells[j] = (hdr_cells.get(j, "") + " " + str(c)).strip()
    if metric == "E":
        for j, h in hdr_cells.items():
            if "자체생산" in h:
                return j
        return 2
    # heat self-production subtotal column. Priority:
    #  1) a column whose header is exactly '소계'
    #  2) the column right before a clean '외부수열' header column
    #  3) a column whose header is exactly '계' that is NOT the last column (the 소계 vs 합계)
    cols = sorted(hdr_cells)
    last = cols[-1] if cols else 0
    for j in cols:
        if hdr_cells[j].strip() == "소계":
            return j
    for j in cols:
        if hdr_cells[j].strip() == "외부수열" and j >= 1:
            return j - 1
    for j in cols:
        h = hdr_cells[j].strip()
        if h in ("계", "소 계") and j != last and j >= 3:
            return j
    return 5


def operator_name(row):
    """The operator name = first non-empty, non-numeric, non-skip text cell (cols 0-2)."""
    for j in range(min(3, len(row))):
        c = row[j]
        if c is None:
            continue
        s = re.sub(r"\s+", " ", str(c)).strip()
        if not s or s == "-":
            continue
        # numeric-only or number-with-commas/decimals/percent → not a name (year/value cell)
        if re.fullmatch(r"[\d,\.%]+", s):
            continue
        if s in SKIP_NAMES or SKIP_RE.search(s):
            return None  # subtotal/header row → skip whole row
        # require at least one Korean or Latin letter to qualify as an operator name
        if not re.search(r"[가-힣A-Za-z]", s):
            continue
        return s
    return None


def parse_clean(pdf, year, fname):
    """Parse a non-CID edition → list of records (per-operator 자체생산)."""
    recs = []
    metric = None
    section = None
    in_ces = False
    for i, pg in enumerate(pdf.pages):
        txt = pg.extract_text() or ""
        if "생산량" not in txt:
            continue
        # Enter CES appendix block on its header; CES restarts at region.
        if CES_RE.search(txt):
            if not in_ces:
                section = "region"
            in_ces = True
        # page section marker (priority parallel>industrial>region; carry-forward if none)
        page_section = None
        for sec, pat in SECTION_PATTERNS:
            if pat.search(txt):
                page_section = sec
                break
        for tbl in pg.extract_tables() or []:
            m = header_metric(tbl)
            if m is None:
                continue
            fc = str(tbl[0][0]).strip() if tbl and tbl[0] and tbl[0][0] else ""
            if fc in ("부문", "구분"):     # 부문 summary → reset section, don't emit rows
                metric, section = m, "region"
                continue
            metric = m
            section = page_section or section or "region"
            sidx = self_col_index(tbl, m)
            for row in tbl:
                name = operator_name(row)
                if name is None:
                    continue
                val = to_num(row[sidx]) if sidx < len(row) else None
                if val is None:
                    # fallback: first numeric after the name (handles shifted columns)
                    nm_idx = next((j for j in range(len(row))
                                   if row[j] and str(row[j]).strip() == name), 1)
                    after = [to_num(c) for c in row[nm_idx + 1:]]
                    after = [v for v in after if v is not None]
                    val = after[0] if (m == "E" and after) else 0.0
                key = (m, section)
                es = ENERGY_SOURCE.get(key)
                if es is None:
                    continue
                recs.append({
                    "operator": clean_name(name), "energy_source": es,
                    "sector": section, "metric": "electricity" if m == "E" else "heat",
                    "year": year, "production": val,
                    "unit_src": "MWh" if m == "E" else "Gcal",
                    "is_ces": in_ces, "edition_file": fname,
                })
    return recs


def parse_cid(pdf, year, fname, name_lookup):
    """Parse the CID-font edition (2021). Numbers decode via CID map (digits only);
       operator names are unrecoverable from glyphs → recovered by (metric, section, 번호)
       from name_lookup built from adjacent clean editions. Section logic mirrors parse_clean.
       Column layout (번호,사업자,자체생산...,...) is identical; for heat 소계 = the numeric
       cell at header-'소계' position (cols index 5 in the 8-col heat table)."""
    recs = []
    metric = None
    section = None
    in_ces = False
    for i, pg in enumerate(pdf.pages):
        txt = pg.extract_text() or ""
        if "생산량" not in txt:
            continue
        if CES_RE.search(txt):
            if not in_ces:
                section = "region"
            in_ces = True
        page_section = None
        for sec, pat in SECTION_PATTERNS:
            if pat.search(txt):
                page_section = sec
                break
        for tbl in pg.extract_tables() or []:
            m = header_metric(tbl)   # header is real text even in CID edition
            if m is None:
                continue
            fc = str(tbl[0][0]).strip() if tbl and tbl[0] and tbl[0][0] else ""
            if fc in ("부문", "구분"):
                metric, section = m, "region"
                continue
            metric = m
            section = page_section or section or "region"
            sidx = self_col_index(tbl, m)
            for row in tbl:
                c0 = cid_decode_num(row[0])      # 번호 (CID digits)
                if not re.fullmatch(r"\d+", c0):
                    continue
                no = int(c0)
                val = to_num(cid_decode_num(row[sidx])) if sidx < len(row) else None
                if val is None:
                    nums = [to_num(cid_decode_num(c)) for c in row[2:]]
                    nums = [v for v in nums if v is not None]
                    val = (nums[0] if (m == "E" and nums) else 0.0)
                key = (m, section)
                es = ENERGY_SOURCE.get(key)
                if es is None:
                    continue
                name = name_lookup.get((m, section, no), f"미상_{section}_{no}")
                recs.append({
                    "operator": name, "energy_source": es, "sector": section,
                    "metric": "electricity" if m == "E" else "heat",
                    "year": year, "production": val,
                    "unit_src": "MWh" if m == "E" else "Gcal",
                    "is_ces": in_ces, "edition_file": fname,
                })
    return recs


NAME_FIX = {
    "디에스파워": "DS파워", "지에스이앤알": "GS이앤알", "케이지이티에스": "코어엔텍",
    "한국지역난방공사*": "한국지역난방공사",
}


def clean_name(n: str) -> str:
    n = re.sub(r"\s+", " ", str(n)).strip().strip("*").strip()
    # drop parenthetical former/alt company names: (구.…) (전.…) (현.…) and bare (…)
    n = re.sub(r"\s*\((?:구|전|현)\.?[^)]*\)", "", n)
    n = re.sub(r"\s*\([^)]*\)\s*$", "", n)
    n = n.replace("㈜", "").replace("(주)", "").replace("주식회사", "")
    n = re.sub(r"^\d+\s+", "", n)            # stray leading 번호 (e.g. '6 OCI SE')
    n = re.sub(r"\s+", " ", n).strip()
    return NAME_FIX.get(n, n)


def build_name_lookup(clean_recs):
    """(metric_letter, section, 번호) -> operator name, from clean editions (2020 & 2022),
       reconstructing 번호 by row order within each (year,metric,section) block."""
    # We saved order implicitly; rebuild from per-edition ordering of the two nearest clean years.
    lk = {}
    df = pd.DataFrame(clean_recs)
    for yr in (2020, 2022):
        sub = df[df.year == yr]
        for (met_word, sec), g in sub.groupby(["metric", "sector"]):
            mletter = "E" if met_word == "electricity" else "H"
            ops = list(dict.fromkeys(g["operator"]))  # preserve order, dedup
            for idx, op in enumerate(ops, 1):
                lk.setdefault((mletter, sec, idx), op)
    return lk


# Ground-truth national 자체생산 totals from each edition's 부문 summary (계 row),
# pulled by _comen_truth.py. 열 소계 (Gcal), 전기 자체생산 (MWh). 2021/2022 summaries
# were CID/unreadable → None (validated by 연도별 추이 instead, see report).
TRUTH = {  # year: (heat_self_subtotal_Gcal, elec_self_MWh)
    2018: (103_919_405, 53_622_942),
    2019: (101_428_237, 52_399_182),
    2020: (102_820_394, 49_923_807),
    2021: (None, None),
    2022: (None, None),
    2023: (107_775_708, 54_790_073),
    2024: (74_068_319,  58_794_616),
}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    files = sorted(glob.glob(os.path.join(RAW, "*.pdf")))

    clean_recs, cid_files = [], []
    parse_log = {}
    for f in files:
        yr = stat_year(f)
        fname = os.path.basename(f)
        with pdfplumber.open(f) as pdf:
            # sample several mid-document pages to detect CID encoding robustly
            n = len(pdf.pages)
            sample = " ".join((pdf.pages[int(n * frac)].extract_text() or "")
                              for frac in (0.22, 0.28, 0.30))
            if is_cid(sample):
                cid_files.append(f)
                parse_log[yr] = "CID (deferred)"
                continue
            recs = parse_clean(pdf, yr, fname)
        clean_recs.extend(recs)
        parse_log[yr] = f"{len(recs)} rows"

    # CID editions: need name lookup from clean editions
    name_lookup = build_name_lookup(clean_recs)
    cid_recs = []
    for f in cid_files:
        yr = stat_year(f)
        fname = os.path.basename(f)
        with pdfplumber.open(f) as pdf:
            r = parse_cid(pdf, yr, fname, name_lookup)
        cid_recs.extend(r)
        parse_log[yr] = f"{len(r)} rows (CID-decoded)"

    full = pd.DataFrame(clean_recs + cid_recs)
    full = full.sort_values(["year", "metric", "sector", "operator"]).reset_index(drop=True)

    yrs = sorted(full.year.unique())
    start, end = int(min(yrs)), int(max(yrs))
    path = OUT / f"6_comen_KIEA_{start}_{end}_production.csv"
    full.to_csv(path, index=False, encoding="utf-8-sig")

    # ----------------------------- report ----------------------------------
    print("=" * 72)
    print("comen_kiea Stage 1 — 집단에너지편람 production by energy source (long-form)")
    print("=" * 72)
    print(f"-> {path}")
    print(f"  rows={len(full):,}  cols={list(full.columns)}")
    print(f"  연도(통계): {yrs}  (스펙 2012-2024 대비 2012-2017 누락 = GAP)")
    print(f"  energy_source: {sorted(full.energy_source.unique())}")
    print(f"  unit_src(raw): {sorted(full.unit_src.unique())}  (전기=MWh, 열=Gcal; 변환은 stage2)")
    print("\n  per-edition parse:")
    for yr in sorted(parse_log):
        print(f"    [{yr}] {parse_log[yr]}")
    print("\n  per-year operators × source totals (MAIN block only, CES excluded):")
    print("    yr  ops  rows | 열_self(천Gcal)  truth   Δ%  | 전기_self(TWh)  truth   Δ% | CES_rows")
    for yr in yrs:
        s = full[(full.year == yr) & (~full.is_ces)]
        nops = s.operator.nunique()
        h = s[s.metric == "heat"].production.sum()
        e = s[s.metric == "electricity"].production.sum()
        th, te = TRUTH.get(yr, (None, None))
        hd = f"{(h-th)/th*100:+5.1f}" if th else "  n/a"
        ed = f"{(e-te)/te*100:+5.1f}" if te else "  n/a"
        ths = f"{th/1e3:9.0f}" if th else "      n/a"
        tes = f"{te/1e6:6.2f}" if te else "  n/a"
        ces = int(full[(full.year == yr) & (full.is_ces)].shape[0])
        print(f"    {yr} {nops:4d} {len(s):4d} | {h/1e3:11.0f} {ths} {hd} | "
              f"{e/1e6:9.2f} {tes} {ed} | {ces}")
    miss = full[full.operator.str.startswith("미상")]
    print(f"\n  CID 미상 operator rows (2021, name not recovered by 번호-position): {len(miss)}")
    print(f"  CES(구역전기) rows total: {int(full.is_ces.sum())} (tagged is_ces=True; "
          f"NOT in 부문계 truth)")


if __name__ == "__main__":
    main()
