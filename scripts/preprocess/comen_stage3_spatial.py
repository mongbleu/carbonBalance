# -*- coding: utf-8 -*-
"""comen_kiea · Stage 3 — spatial attribution of operator-level production to
GIR 광역/기초/EMD/LI, using the ADDRESS ROSTER printed in each 편람's LAST SECTION.

WHY THIS STAGE EXISTS (supersedes stage-2's "DEFERRED" note)
------------------------------------------------------------
Stage 2 (Part A) produced operator-level total production (전기+열, MWh) but left the
spatial attribution DEFERRED because the production tables (Section Ⅲ 운영실적) carry NO
address. The user confirmed the address lives elsewhere: each 편람 ends with
  §Ⅶ 집단에너지사업자 주소록  (operator address roster, the LAST SECTION)
a clean 5-column table  [번호 | 사업자 | 주 소 | 전화번호 | 홈페이지]  split into three
가나다-ordered sub-lists: 1.지역냉난방사업자 / 2.산업단지사업자 / 3.병행사업자.
The 주소 cell lists one or more site addresses, each prefixed (본사)/(사업장)/(site name);
multi-site operators (한국지역난방공사, GS파워, 한화에너지 …) list many.

ADDRESS EXTRACTION
  * We read the roster section (detected by the section header "집단에너지사업자 주소록"
    appearing in the DOCUMENT TAIL — the front Table-of-Contents copy is skipped) and parse
    its tables. Layout is stable across editions 2018/2019/2020/2022/2023/2024.
  * 2022_2021 edition is CID-font-encoded → its roster is UNREADABLE (glyphs, not text).
    We skip it: addresses are operator attributes that barely change year-to-year, so we
    UNION rosters across all readable editions and apply them to every operator (incl.
    the CID-year operators recovered in stage 1). LATEST edition wins per operator;
    earlier editions fill gaps. (Documented in the report; no fabrication.)

REPRESENTATIVE SITE & MULTI-SITE (no fabricated split)
  * The 편람 reports production at the OPERATOR level (stage 1), NOT per 사업장. A
    multi-site operator's production therefore CANNOT be split across its sites without
    fabricating a key. We DO NOT split. We assign the operator's whole production to ONE
    representative site — the (본사) HQ address (fallback: first listed address) — and set
    multi_site=True when the roster lists ≥2 distinct admin-resolved sites. The report
    quantifies how much production this affects.

ADDRESS → ADMIN CODES (GIR = reference; NO Kakao — IPS-blocked, and not needed for codes)
  * Parse 시도 then 시군구 from the Korean address text. Map names → GIR codes from the
    boundary dbfs (CTPRVN_CD 2-digit, SIG_CD 5-digit zfill). Conform vintage to GIR
    (통합시: 청주/창원/… ; 행정구 → parent 통합시 ; 강원도=강원특별자치도 ; 전북 etc.).
  * EMD/LI: 도로명 addresses rarely carry a legal 읍/면/동/리; we resolve EMD/LI ONLY when
    the address contains a 읍/면/동/리 token that uniquely matches a DR_KOR_NM within the
    resolved SIG_CD (dongri_2024). Otherwise EMD/LI = "데이터 없음" for that operator.
  * Coordinates: left null (Kakao IPS-blocked). admin codes come from text parsing.

OUTPUTS (English columns per spec ROW 3 second_output)
  data/processed/second/comen_Municipal-2018_2024.csv   (광역, by CTPRVN_CD × year)
  data/processed/second/comen_Basic-2018_2024.csv       (기초, by SIG_CD × year)
  data/processed/second/comen_EMD-2018_2024.csv         (읍면동, by DR_CD × year)
  data/processed/second/comen_LI-2018_2024.csv          (리,    by DR_CD × year)
  scripts/preprocess/comen_address_review.csv           (audit: operator → address → codes → status)

Unit: total_production_mwh already in MWh (stage 2 Part A: 전기 MWh + 열 Gcal×1.163).
"""
from __future__ import annotations
import glob
import os
import re
import sys
from pathlib import Path

import pandas as pd
import pdfplumber

os.environ.setdefault("GDAL_DATA",
                      r"C:\Users\user\.conda\envs\carbonBalance\Library\share\gdal")
import geopandas as gpd  # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

RAW = Path("data/raw/CommunityEnergy")
FIRST = Path("data/processed/first")
SECOND = Path("data/processed/second")
HERE = Path(__file__).resolve().parent
METRO_SHP = "data/raw/boundaries/metro_gir_2024.shp"
MUNI_SHP = "data/raw/boundaries/municipal_gir_2024.shp"
DONGRI_SHP = "data/boundary2024/dongri_2024.shp"

ROSTER_HDR = re.compile(r"집단에너지사업자\s*주소록")
TBL_HDR = re.compile(r"번호.*사업자.*주\s*소")


def stat_year(p: str) -> int:
    return int(re.search(r"_(\d{4})통계", os.path.basename(p)).group(1))


# ───────────────────────── operator-name normalisation ─────────────────────────
# Reuse stage-1's cleaning + alias map so roster names match production-table names.
NAME_FIX = {
    "디에스파워": "DS파워", "지에스이앤알": "GS이앤알", "케이지이티에스": "코어엔텍",
    "한국지역난방공사*": "한국지역난방공사",
    # roster spelling → production-table spelling
    "현대오일뱅크": "현대오일뱅크",  # stage1 also has 에이치디현대오일뱅크 (renamed) → handled below
    "팜한농": "팜한농", "한화토탈": "한화토탈", "한화토탈에너지스": "한화토탈에너지스",
    "포스메이트": "포스메이트", "포스코오앤엠": "포스코오앤엠",
    "엘에스니꼬동제련": "LS-Nikko동제련",
}


def clean_name(n: str) -> str:
    n = re.sub(r"\s+", " ", str(n)).strip().strip("*").strip()
    n = re.sub(r"\s*\((?:구|전|현)\.?[^)]*\)", "", n)   # (구.…)(전.…)(현.…)
    n = re.sub(r"\s*\([^)]*\)\s*$", "", n)              # trailing (…)
    n = n.replace("㈜", "").replace("(주)", "").replace("주식회사", "")
    n = re.sub(r"^\d+\s+", "", n)
    n = re.sub(r"\s+", " ", n).strip()
    return NAME_FIX.get(n, n)


def norm_key(n: str) -> str:
    """Aggressive key for fuzzy matching roster↔production names: drop all spaces,
    upper-case latin, normalise corporate-form synonyms (ES↔에너지서비스), strip
    trailing 컨소시엄 markers."""
    s = clean_name(n)
    # strip trailing consortium markers (컨소시엄/컨소시움/consortium)
    s = re.sub(r"[\s,]*(컨소시엄|컨소시움|consortium)\s*$", "", s, flags=re.I)
    s = s.replace(" ", "").upper()
    s = (s.replace("E&R", "이앤알").replace("E&P", "이앤피")
           .replace("이앤알", "EANR").replace("이앤피", "EANP"))
    s = s.replace("&", "")
    # ES (영문 약어) == 에너지서비스
    s = s.replace("에너지서비스", "ES")
    return s


# manual roster→operator-table reconciliations that survive norm_key differences
# (renames between editions / different romanisation in the two tables)
MANUAL_LINK = {
    "현대오일뱅크": "에이치디현대오일뱅크",
    "에이치디현대오일뱅크": "에이치디현대오일뱅크",
    "케이지이티에스": "코어엔텍",
    "코어엔텍": "코어엔텍",
    "디에스파워": "DS파워",
    "지에스이앤알": "GS이앤알",
    "포스메이트": "포스코오앤엠",   # 포스메이트(현.포스코오앤엠) → later 포스코오앤엠 / 포스코와이드
    "포스코오앤엠": "포스코오앤엠",
    "포스코와이드": "포스코와이드",
    "LS-Nikko동제련": "LS-Nikko동제련",
    "LSMnM": "LS MnM",
    "팜한농": "팜한농",
    "한림토건": "한림토건",
    "여천NCC": "여천NCC",
    "현대에너지": "현대에너지",
}


# ───────────────────────── 시도 / 시군구 parsing ─────────────────────────
# canonical 시도 token → GIR CTP_KOR_NM ; ordered longest-first for greedy match.
SIDO_ALIASES = [
    ("서울특별시", "서울특별시"), ("서울시", "서울특별시"), ("서울", "서울특별시"),
    ("부산광역시", "부산광역시"), ("부산시", "부산광역시"), ("부산", "부산광역시"),
    ("대구광역시", "대구광역시"), ("대구시", "대구광역시"), ("대구", "대구광역시"),
    ("인천광역시", "인천광역시"), ("인천시", "인천광역시"), ("인천", "인천광역시"),
    ("광주광역시", "광주광역시"), ("광주시", "광주광역시"),
    ("대전광역시", "대전광역시"), ("대전시", "대전광역시"), ("대전", "대전광역시"),
    ("울산광역시", "울산광역시"), ("울산시", "울산광역시"), ("울산", "울산광역시"),
    ("세종특별자치시", "세종특별자치시"), ("세종시", "세종특별자치시"), ("세종", "세종특별자치시"),
    ("경기도", "경기도"), ("경기", "경기도"),
    ("강원특별자치도", "강원도"), ("강원도", "강원도"), ("강원", "강원도"),
    ("충청북도", "충청북도"), ("충북", "충청북도"),
    ("충청남도", "충청남도"), ("충남", "충청남도"),
    ("전라북도", "전라북도"), ("전북특별자치도", "전라북도"), ("전북", "전라북도"),
    ("전라남도", "전라남도"), ("전남", "전라남도"),
    ("경상북도", "경상북도"), ("경북", "경상북도"),
    ("경상남도", "경상남도"), ("경남", "경상남도"),
    ("제주특별자치도", "제주특별자치도"), ("제주도", "제주특별자치도"), ("제주", "제주특별자치도"),
]
# 광주 ambiguity: "광주" alone = 광주광역시 here only after 광주광역시/광주시; bare "광주" could
# be 경기 광주시 — we DON'T add bare "광주" to avoid that collision (도로명 always carries 시도).

# 광주광역시 vs 경기 광주시: when bare "광주시" appears with no 시도 prefix, it is ambiguous;
# the roster always prints a 시도 token first, so we never hit the bare case.

SI_GUN_GU_RE = re.compile(r"([가-힣]+(?:특별자치)?시|[가-힣]+군|[가-힣]+구)")


def parse_sido(addr: str):
    a = addr.strip()
    for tok, canon in SIDO_ALIASES:
        if a.startswith(tok):
            return canon, a[len(tok):].strip()
    # 시도 token not at start (rare) → search anywhere, longest alias
    for tok, canon in SIDO_ALIASES:
        idx = a.find(tok)
        if idx != -1:
            return canon, a[idx + len(tok):].strip()
    return None, a


def main():
    SECOND.mkdir(parents=True, exist_ok=True)

    # ── boundaries ──────────────────────────────────────────────────────────
    metro = gpd.read_file(METRO_SHP)[["CTPRVN_CD", "CTP_KOR_NM"]].copy()
    metro["CTPRVN_CD"] = metro["CTPRVN_CD"].astype(str).str.zfill(2)
    ctp_by_name = dict(zip(metro.CTP_KOR_NM, metro.CTPRVN_CD))

    muni = gpd.read_file(MUNI_SHP)[["SIG_CD", "SIG_KOR_NM", "CTPRVN_CD"]].copy()
    muni["SIG_CD"] = muni["SIG_CD"].astype(str).str.zfill(5)
    muni["CTPRVN_CD"] = muni["CTPRVN_CD"].astype(str).str.zfill(2)
    # (CTPRVN_CD, SIG_KOR_NM) → SIG_CD  ; SIG_KOR_NM is just gu/si/gun (no 시도 prefix)
    sig_by = {(r.CTPRVN_CD, r.SIG_KOR_NM): r.SIG_CD for r in muni.itertuples()}
    # 통합시: GIR 시군구 list per province for matching '…시 …구' → parent 통합시
    munis_by_ctp = muni.groupby("CTPRVN_CD")["SIG_KOR_NM"].apply(list).to_dict()

    dongri = gpd.read_file(DONGRI_SHP)[
        ["DR_CD", "DR_KOR_NM", "TYPE", "SIG_CD", "CTPRVN_CD"]].copy()
    dongri["SIG_CD"] = dongri["SIG_CD"].astype(str).str.zfill(5)
    dongri["CTPRVN_CD"] = dongri["CTPRVN_CD"].astype(str).str.zfill(2)

    # ── resolve a single Korean address → (CTPRVN_CD, ctp_name, SIG_CD, sig_name, status) ──
    def resolve(addr: str):
        canon, rest = parse_sido(addr)
        if canon is None or canon not in ctp_by_name:
            return dict(ctp_cd=None, ctp_nm=None, sig_cd=None, sig_nm=None,
                        status="시도 미파싱")
        ctp_cd = ctp_by_name[canon]
        # gather candidate 시/군/구 tokens in remaining text
        toks = SI_GUN_GU_RE.findall(rest)
        sig_cd = sig_nm = None
        cand_sigs = munis_by_ctp.get(ctp_cd, [])
        # 1) direct exact match of a token to a GIR SIG name (gu/si/gun)
        for t in toks:
            if (ctp_cd, t) in sig_by:
                sig_cd, sig_nm = sig_by[(ctp_cd, t)], t
                break
        # 2) 통합시 + 행정구 ('수원시 영통구') → GIR carries the 통합시 only; or GIR carries
        #    the 구 for 광역시. If first token is a '시' present in GIR, take it.
        if sig_cd is None:
            for t in toks:
                if t.endswith("시") and (ctp_cd, t) in sig_by:
                    sig_cd, sig_nm = sig_by[(ctp_cd, t)], t
                    break
        # 3) substring fallback: a GIR SIG name contained in the remaining address
        if sig_cd is None:
            for nm in sorted(cand_sigs, key=len, reverse=True):
                if nm in rest:
                    sig_cd, sig_nm = sig_by[(ctp_cd, nm)], nm
                    break
        # 세종: single-tier 시도 = 시군구 (GIR 36110 '세종특별자치시'). When 시도=세종 and no
        #       sub-시군구 token is present (도로명 address), assign the sole 세종 SIG.
        if sig_cd is None and canon == "세종특별자치시" and len(cand_sigs) == 1:
            sig_nm = cand_sigs[0]
            sig_cd = sig_by[(ctp_cd, sig_nm)]
        # 제주: has 제주시·서귀포시 → handled by toks/substring above.
        if sig_cd is None:
            return dict(ctp_cd=ctp_cd, ctp_nm=canon, sig_cd=None, sig_nm=None,
                        status="시군구 미매칭")
        # EMD/LI: only if address has a 읍/면/동/리 uniquely matching within this SIG
        dr_cd = dr_nm = dr_type = None
        sub = dongri[dongri.SIG_CD == sig_cd]
        emdli_toks = re.findall(r"([가-힣]+(?:읍|면|동|리))", rest)
        for t in emdli_toks:
            hit = sub[sub.DR_KOR_NM == t]
            if len(hit) == 1:
                dr_cd, dr_nm, dr_type = hit.iloc[0].DR_CD, hit.iloc[0].DR_KOR_NM, hit.iloc[0].TYPE
                break
        return dict(ctp_cd=ctp_cd, ctp_nm=canon, sig_cd=sig_cd, sig_nm=sig_nm,
                    dr_cd=dr_cd, dr_nm=dr_nm, dr_type=dr_type, status="OK")

    # ── extract address roster from every readable edition ───────────────────
    files = sorted(glob.glob(str(RAW / "*.pdf")), key=stat_year)
    # roster records: list of dicts {year, raw_name, site_label, address}
    roster_rows = []
    ext_log = {}
    for f in files:
        yr = stat_year(f)
        with pdfplumber.open(f) as pdf:
            n = len(pdf.pages)
            # roster pages = those past the document mid-point carrying the table header
            pages = []
            for i in range(int(n * 0.55), n):
                txt = pdf.pages[i].extract_text() or ""
                if txt.count("(cid:") > 50:          # CID edition → unreadable roster
                    continue
                if TBL_HDR.search(txt) or ("주 소" in txt and "전화번호" in txt):
                    pages.append(i)
            if not pages:
                ext_log[yr] = "roster UNREADABLE (CID) → skipped"
                continue
            cnt = 0
            for pi in pages:
                pg = pdf.pages[pi]
                for tbl in pg.extract_tables() or []:
                    # find the address column by header; else assume col-2
                    hdr = [str(c) if c else "" for c in tbl[0]]
                    addr_col = next((j for j, h in enumerate(hdr) if "주" in h and "소" in h), 2)
                    name_col = next((j for j, h in enumerate(hdr) if "사업자" in h), 1)
                    if addr_col >= len(hdr):
                        continue
                    for row in tbl[1:]:
                        if name_col >= len(row) or addr_col >= len(row):
                            continue
                        nm = (row[name_col] or "").strip()
                        ad = (row[addr_col] or "").strip()
                        if not nm or not ad:
                            continue
                        if nm in ("사업자", "번호") or "주 소" in nm:
                            continue
                        # one operator cell, possibly multiple newline-separated site lines
                        for line in re.split(r"[\n]+", ad):
                            line = line.strip()
                            if not line:
                                continue
                            m = re.match(r"\(([^)]*)\)\s*(.+)", line)
                            if m:
                                site_label, address = m.group(1).strip(), m.group(2).strip()
                            else:
                                site_label, address = "", line
                            if not re.search(r"[가-힣]", address):
                                continue
                            roster_rows.append(dict(
                                year=yr, raw_name=nm.replace("\n", " "),
                                site_label=site_label, address=address))
                            cnt += 1
            ext_log[yr] = f"{cnt} address lines from {len(pages)} roster pages"

    roster = pd.DataFrame(roster_rows)
    roster["operator"] = roster["raw_name"].map(clean_name)
    # apply manual links to align with production-table operator names
    roster["operator"] = roster["operator"].map(lambda x: MANUAL_LINK.get(x, x))
    roster["key"] = roster["operator"].map(norm_key)
    # resolve every address line
    res = roster["address"].map(resolve).apply(pd.Series)
    roster = pd.concat([roster.reset_index(drop=True), res.reset_index(drop=True)], axis=1)
    roster.to_csv(HERE / "_comen_roster_lines.csv", index=False, encoding="utf-8-sig")

    # ── representative site per operator: the PRODUCTION SITE (사업장), not the 본사 ──
    # METHODOLOGY: community-energy production physically occurs at the plant/district,
    # NOT the corporate 본사. The roster systematically registers industrial operators'
    # 본사 in metropolitan offices (서울 강남/중구/영등포, 세종 KT&G타워 …) while the CHP plant
    # is listed as 사업장 / a named district (여수/울산/서산/군산 …). Verified e.g.:
    #   금호석유화학·여천NCC·LG화학·SK에너지 본사=서울, 사업장=여수/울산 ; 한화에너지 본사=세종,
    #   사업장=(여수)(군산). Mapping production to the 본사 office would mislocate large
    #   industrial CHP emissions (e.g. 한화에너지 161 TWh → 세종 instead of 여수) — wrong.
    # RULE (label-driven, vintage-stable, fully general — not Seoul-specific):
    #   * site_label "본사"/"본 사"/empty            → corporate-HQ candidate
    #   * any other label (사업장 / 여수 / 군산 / 노원 / 별내 …) → PLANT candidate
    #   PRODUCTION-SITE set = the operator's PLANT lines if it has any; else its 본사/sole
    #   lines (single-site district operators whose 본사 IS the plant, e.g. 나래에너지서비스
    #   하남). Representative = most-frequent SIG within that set (tie → latest year).
    #   multi_site = ≥2 distinct production SIGs in that set; flagged, production NOT split.
    #   ⚠ For namesake operators with a 본사-plant AND a 사업장 (e.g. 김천에너지서비스 본사=경북
    #     김천 + 사업장=경기 평택), the labeled 사업장 (평택 오성 산단) is taken as the production
    #     site and the operator is flagged multi_site — consistent with "사업장 = production".
    def is_hq(lbl):
        return any(k in str(lbl) for k in ("본사", "본 사")) or str(lbl).strip() == ""

    op_addr = {}            # operator → chosen representative resolved row (Series)
    op_multi = {}           # operator → multi_site bool
    op_nsite = {}           # operator → # distinct production SIGs
    for op, g in roster.groupby("operator"):
        ok = g[g.status == "OK"].copy()
        cand = ok if len(ok) else g.copy()
        if len(cand) == 0:
            continue
        base = ok if len(ok) else cand
        base = base.assign(_is_plant=~base["site_label"].map(is_hq))
        plant = base[base["_is_plant"]]
        site_rows = plant if len(plant) else base       # plants if any, else 본사/sole lines
        sigs = set(site_rows["sig_cd"].dropna().unique())
        op_nsite[op] = len(sigs)
        op_multi[op] = len(sigs) >= 2
        rank_pool = (site_rows[site_rows.status == "OK"]
                     if (site_rows.status == "OK").any() else site_rows)
        freq = rank_pool["sig_cd"].value_counts(dropna=False)
        rank_pool = rank_pool.assign(_freq=rank_pool["sig_cd"].map(freq).fillna(0))
        rank_pool = rank_pool.sort_values(["_freq", "year"], ascending=[False, False])
        op_addr[op] = rank_pool.iloc[0]

    # ── load operator production table & join ────────────────────────────────
    cands = sorted(glob.glob(str(SECOND / "comen_operator-*.csv")))
    if not cands:
        raise SystemExit("Stage-2 Part A output not found — run comen_stage2.py first.")
    optab = pd.read_csv(cands[-1])
    yrs = sorted(optab.year.unique())
    START, END = int(min(yrs)), int(max(yrs))

    # production-table operator → roster operator linkage (by exact name, then norm_key)
    roster_ops = {op: op for op in op_addr}
    roster_keys = {}
    for op in op_addr:
        roster_keys.setdefault(norm_key(op), op)

    def link_operator(prod_op):
        po = MANUAL_LINK.get(prod_op, prod_op)
        if po in op_addr:
            return po
        if prod_op in op_addr:
            return prod_op
        k = norm_key(prod_op)
        if k in roster_keys:
            return roster_keys[k]
        # strip trailing 컨소시엄 then retry exact/normkey
        bare = re.sub(r"[\s,]*(컨소시엄|컨소시움|consortium)\s*$", "", prod_op, flags=re.I).strip()
        if bare and bare != prod_op:
            r = link_operator(bare)
            if r:
                return r
        # consortium / multi-name ("청라에너지, 한국서부발전, GS에너지" or space-joined) → first member
        first = re.split(r"[,/]| 및 | ", prod_op)[0].strip()
        if first and first != prod_op:
            return link_operator(first)
        return None

    # build per-operator attribution
    attr_rows = []
    for prod_op in sorted(optab.operator.unique()):
        linked = link_operator(prod_op)
        if linked is None:
            attr_rows.append(dict(operator=prod_op, matched_roster_name=None,
                                  ctp_cd=None, ctp_nm=None, sig_cd=None, sig_nm=None,
                                  dr_cd=None, dr_nm=None, dr_type=None,
                                  rep_address=None, rep_site_label=None,
                                  multi_site=False, n_admin_sites=0,
                                  status="주소 없음 (roster 미수록)"))
            continue
        a = op_addr[linked]
        attr_rows.append(dict(
            operator=prod_op, matched_roster_name=linked,
            ctp_cd=a.get("ctp_cd"), ctp_nm=a.get("ctp_nm"),
            sig_cd=a.get("sig_cd"), sig_nm=a.get("sig_nm"),
            dr_cd=a.get("dr_cd"), dr_nm=a.get("dr_nm"), dr_type=a.get("dr_type"),
            rep_address=a.get("address"), rep_site_label=a.get("site_label"),
            multi_site=op_multi.get(linked, False),
            n_admin_sites=op_nsite.get(linked, 0),
            status=("OK" if a.get("status") == "OK" else a.get("status"))))
    attr = pd.DataFrame(attr_rows)

    # merge production with attribution
    df = optab.merge(attr, on="operator", how="left")

    # ── audit file ───────────────────────────────────────────────────────────
    audit = (attr.merge(
        optab.groupby("operator", as_index=False)
             .agg(years=("year", "nunique"),
                  mean_total_mwh=("total_production_mwh", "mean"),
                  total_all_years_mwh=("total_production_mwh", "sum")),
        on="operator", how="left")
        .sort_values("total_all_years_mwh", ascending=False))
    audit_cols = ["operator", "matched_roster_name", "rep_site_label", "rep_address",
                  "ctp_nm", "sig_nm", "ctp_cd", "sig_cd", "dr_nm", "dr_cd",
                  "multi_site", "n_admin_sites", "status",
                  "years", "mean_total_mwh", "total_all_years_mwh"]
    audit[audit_cols].to_csv(HERE / "comen_address_review.csv",
                             index=False, encoding="utf-8-sig")

    # ── aggregate to 4 scales (year × admin), 데이터 없음 kept separate ───────────
    def agg_scale(level):
        if level == "Municipal":
            keycols = ["CTPRVN_CD", "province_name"]
            d = df.assign(CTPRVN_CD=df.ctp_cd, province_name=df.ctp_nm)
            d = d[d.CTPRVN_CD.notna()]
            namecols = dict(province_name="province_name")
            grp = ["CTPRVN_CD", "province_name", "year"]
        elif level == "Basic":
            d = df.assign(CTPRVN_CD=df.ctp_cd, SIG_CD=df.sig_cd,
                          province_name=df.ctp_nm, municipality_name=df.sig_nm)
            d = d[d.SIG_CD.notna()]
            grp = ["CTPRVN_CD", "SIG_CD", "province_name", "municipality_name", "year"]
        elif level == "EMD":
            d = df[(df.dr_type == "동") & df.dr_cd.notna()].assign(
                DR_CD=df.dr_cd, CTPRVN_CD=df.ctp_cd, SIG_CD=df.sig_cd,
                province_name=df.ctp_nm, municipality_name=df.sig_nm,
                emd_name=df.dr_nm)
            grp = ["DR_CD", "emd_name", "CTPRVN_CD", "SIG_CD",
                   "province_name", "municipality_name", "year"]
        else:  # LI
            d = df[(df.dr_type == "리") & df.dr_cd.notna()].assign(
                DR_CD=df.dr_cd, CTPRVN_CD=df.ctp_cd, SIG_CD=df.sig_cd,
                province_name=df.ctp_nm, municipality_name=df.sig_nm,
                li_name=df.dr_nm)
            grp = ["DR_CD", "li_name", "CTPRVN_CD", "SIG_CD",
                   "province_name", "municipality_name", "year"]
        if not len(d):
            return pd.DataFrame(columns=grp + ["total_production_mwh", "n_operators",
                                               "multi_site_operators"])
        out = (d.groupby(grp, as_index=False)
                 .agg(total_production_mwh=("total_production_mwh", "sum"),
                      electricity_mwh=("electricity_mwh", "sum"),
                      heat_mwh_equiv=("heat_mwh_equiv", "sum"),
                      n_operators=("operator", "nunique"),
                      multi_site_operators=("multi_site", "sum"),
                      operators=("operator", lambda s: "; ".join(sorted(set(s))))))
        return out.sort_values(grp)

    out_paths = {}
    scale_stats = {}
    for level in ["Municipal", "Basic", "EMD", "LI"]:
        o = agg_scale(level)
        p = SECOND / f"comen_{level}-{START}_{END}.csv"
        o.to_csv(p, index=False, encoding="utf-8-sig")
        out_paths[level] = p
        scale_stats[level] = o

    # ── reconciliation & report ───────────────────────────────────────────────
    total_prod = optab.total_production_mwh.sum()
    # production share by status
    op_prod = optab.groupby("operator").total_production_mwh.sum()
    attr["prod_total"] = attr.operator.map(op_prod)
    matched_ops = attr[attr.status == "OK"].operator.tolist()
    unmatched = attr[attr.status != "OK"].copy()
    matched_prod = attr[attr.status == "OK"].prod_total.sum()
    multi_ops = attr[attr.multi_site]
    multi_prod = multi_ops.prod_total.sum()

    print("=" * 78)
    print("comen_kiea Stage 3 — spatial attribution via §Ⅶ 주소록 (operator address roster)")
    print("=" * 78)
    print("\n[address extraction by edition]")
    for yr in sorted(ext_log):
        print(f"   [{yr}] {ext_log[yr]}")
    print(f"   roster address lines parsed: {len(roster):,}  "
          f"distinct roster operators: {roster.operator.nunique()}")

    print("\n[operator → address coverage]")
    n_ops = optab.operator.nunique()
    n_addr_found = attr.matched_roster_name.notna().sum()
    n_ok = (attr.status == "OK").sum()
    print(f"   operators in production table : {n_ops}")
    print(f"   address found (roster linked) : {n_addr_found}  "
          f"({n_addr_found/n_ops*100:.1f}%)")
    print(f"   resolved to 시도+시군구 (status OK): {n_ok}  ({n_ok/n_ops*100:.1f}%)")
    print(f"   production reconciliation: Σ operator-table = {total_prod/1e6:.2f} TWh "
          f"(all years)")
    print(f"   matched-to-기초 production = {matched_prod/1e6:.2f} TWh "
          f"({matched_prod/total_prod*100:.1f}% of total)")
    print(f"   UNRESOLVED production       = {(total_prod-matched_prod)/1e6:.2f} TWh "
          f"({(total_prod-matched_prod)/total_prod*100:.1f}%) → 데이터 없음 (not 0-filled)")

    print("\n[per-scale outputs]")
    for level in ["Municipal", "Basic", "EMD", "LI"]:
        o = scale_stats[level]
        s = o.total_production_mwh.sum() if len(o) else 0.0
        units = o.iloc[:, 0].nunique() if len(o) else 0
        print(f"   comen_{level}-{START}_{END}.csv : rows={len(o):4d}  "
              f"distinct units={units:3d}  Σ={s/1e6:7.2f} TWh  -> {out_paths[level].name}")

    print("\n[multi-site operators] (operator-level production → representative PLANT site,"
          " flagged; NOT split — 편람 has no per-site output)")
    ms = (attr[attr.multi_site][["operator", "n_admin_sites", "ctp_nm", "sig_nm",
                                 "prod_total"]]
          .sort_values("prod_total", ascending=False))
    for r in ms.itertuples():
        print(f"   {r.operator:<24} sites={r.n_admin_sites:2d}  rep={r.ctp_nm}/{r.sig_nm}  "
              f"Σprod={r.prod_total/1e6:6.2f} TWh")
    print(f"   → multi-site operators: {len(ms)}  ; their production = "
          f"{multi_prod/1e6:.2f} TWh ({multi_prod/total_prod*100:.1f}% of total)")

    print("\n[unmatched / unresolved operators] (데이터 없음 — never 0-filled)")
    um = unmatched.sort_values("prod_total", ascending=False)
    for r in um.itertuples():
        pt = (r.prod_total / 1e6) if pd.notna(r.prod_total) else 0.0
        print(f"   {r.operator:<28} status='{r.status}'  Σprod={pt:6.2f} TWh")
    print(f"   → {len(um)} operators unresolved, "
          f"{um.prod_total.sum()/1e6:.2f} TWh ({um.prod_total.sum()/total_prod*100:.1f}%)")

    print(f"\n   audit -> {HERE / 'comen_address_review.csv'}")
    print(f"   roster lines -> {HERE / '_comen_roster_lines.csv'}")


if __name__ == "__main__":
    main()
