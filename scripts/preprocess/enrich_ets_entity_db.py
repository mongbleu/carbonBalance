# -*- coding: utf-8 -*-
"""Enrich the K-ETS entity/statement data (`d`) with, per 사업장/업체:
   (1) 업종코드 (KSIC code)  — via the 공장-KSIC matching table + KSIC 11차 세세분류
   (2) 주소 (address)        — Kakao geocoding (reuse existing master + cache; fill gaps)
   (3) 좌표 (lon/lat → SIG_CD/CTPRVN_CD) — Kakao → EPSG:5179 → GIR sjoin

GOAL  /carbon-preprocess "ets_assoc/raw 의 회사/업체 d 에 각 사업장의 좌표·주소·업종코드 채우기.
      공장-KISC 매칭표 + Kakao API 활용."

INPUTS
  data/raw/others/ets_assoc/raw/ets_statement_ts_2015_2024.csv   # d (10,329 rows = entity×year)
  data/raw/others/ets_assoc/processed/ets_facility_master.csv    # existing geocoded entity DB
  data/raw/others/KSIC_11차_세세분류_전체.xlsx                    # KSIC 11th, 1,205 세세분류 (업종코드 5-digit)
  data/raw/others/ksic_mapping.json                              # 공장-KSIC: high-emission sector→KSIC list
  data/raw/others/공장KSIC매칭_설계_v2.xlsx                       # 공장-KSIC matching design (sheet 공장_KSIC매칭)
  data/raw/boundaries/municipal_gir_2024.shp                     # GIR 시군구(229) EPSG:5179

OUTPUTS (processed; raw preserved)
  .../processed/ets_facility_master.csv             # master + ksic_code/ksic_name/ksic_level/ksic_method/ksic_conf
  .../processed/ets_statement_enriched_ts.csv       # d filled: every entity×year row + 좌표·주소·업종코드
  .../validation/ets_ksic_resolution.csv            # per distinct industry-label → KSIC (audit table)
  .../validation/ets_enrich_report.txt              # coverage / match-rate / honesty report

RULES (/carbon-preprocess §3, methodology, validation-signals)
  - 업종코드 5-digit string, leading zeros preserved. SIG_CD 5-digit zero-pad.
  - Unmatched = "데이터 없음" (blank + flag); NEVER 0-fill or guess. No fudge.
  - CRS: Kakao WGS84(4326) → reproject 5179 before GIR sjoin.
  - raw 보존 + processed 별도. KAKAO_API_KEY env (no hardcode); on-disk cache.
  - 업체(company) coord = HQ approx (multi-site unresolved) → honest flag kept.

Run:  source scripts/landcover/_env.sh; "$GEOPY" scripts/preprocess/enrich_ets_entity_db.py [--no-geocode] [--limit N]
"""
from __future__ import annotations
import json, os, re, sys, time
from pathlib import Path
import pandas as pd
import geopandas as gpd

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

REPO = Path("E:/Yuujeong/CarbonBalance")
ETS = REPO / "data/raw/others/ets_assoc"
SRC = ETS / "raw/ets_statement_ts_2015_2024.csv"
MASTER = ETS / "processed/ets_facility_master.csv"
STMT_OUT = ETS / "processed/ets_statement_enriched_ts.csv"
KSIC_RES = ETS / "validation/ets_ksic_resolution.csv"
REPORT = ETS / "validation/ets_enrich_report.txt"
KSIC_XLSX = REPO / "data/raw/others/KSIC_11차_세세분류_전체.xlsx"
KSIC_MAP = REPO / "data/raw/others/ksic_mapping.json"
MUNI = REPO / "data/raw/boundaries/municipal_gir_2024.shp"
CACHE = REPO / "data/interim/kakao_ets_facility_cache.json"
KEYWORD_URL = "https://dapi.kakao.com/v2/local/search/keyword.json"
SLEEP = 0.11

NO_GEOCODE = "--no-geocode" in sys.argv
LIMIT = None
for i, a in enumerate(sys.argv):
    if a == "--limit":
        LIMIT = int(sys.argv[i + 1])

rep_lines = []
def log(m):
    s = f"[{time.strftime('%H:%M:%S')}] {m}"
    print(s, flush=True); rep_lines.append(s)

# ----------------------------------------------------------------------------
# normalization shared by KSIC index build AND ETS label lookup
# ----------------------------------------------------------------------------
_DROP = "ㆍ·,()[]{}/&-_.·' \t　"
def norm(s) -> str:
    if s is None or (isinstance(s, float)):
        return ""
    s = str(s)
    s = s.replace("및", "").replace("그외", "").replace("그 외", "")
    s = re.sub(r"\s+", "", s)
    for ch in _DROP:
        s = s.replace(ch, "")
    return s.lower()

CANON_STRIP = re.compile(r"주식회사|유한회사|유한책임회사|합자회사|\(주\)|\(유\)|\(재\)|\(사\)|\(합\)|"
                         r"\(학\)|\(의\)|㈜|\s+")
def canon(s) -> str:
    return CANON_STRIP.sub("", str(s or "")).strip().lower()

# ----------------------------------------------------------------------------
# KSIC 11차 multi-level name→code index (세세5 > 세4 > 소3 > 중2)
# ----------------------------------------------------------------------------
def build_ksic_index():
    k = pd.read_excel(KSIC_XLSX, sheet_name="KSIC_11차_세세분류", dtype=str)
    # zero-pad code columns to their canonical width
    widths = {"중분류코드": 2, "소분류코드": 3, "세분류코드": 4, "업종코드": 5}
    for c, w in widths.items():
        k[c] = k[c].astype(str).str.strip().str.zfill(w)
    # index per level: normalized name -> (code, level_tag, level_digits, official_name)
    levels = [
        ("업종명", "업종코드", "세세분류", 5),
        ("세분류명", "세분류코드", "세분류", 4),
        ("소분류명", "소분류코드", "소분류", 3),
        ("중분류명", "중분류코드", "중분류", 2),
    ]
    idx = {}  # level_digits -> {norm_name: (code, level_tag, official_name)}
    for name_col, code_col, tag, dig in levels:
        m = {}
        for _, r in k[[name_col, code_col]].dropna().drop_duplicates().iterrows():
            nn = norm(r[name_col])
            if nn and nn not in m:
                m[nn] = (r[code_col], tag, r[name_col])
        idx[dig] = m
    return k, idx

def _bigrams(s):
    return {s[i:i+2] for i in range(len(s) - 1)} if len(s) >= 2 else {s}

def bigram_best(nn, idx, min_len=6, thr=0.62):
    """Best KSIC match by char-bigram Jaccard, finest level first. min_len guards short
    generic umbrella labels (기계/광업/섬유...) from spurious matches."""
    if len(nn) < min_len:
        return None
    bn = _bigrams(nn)
    for dig in (5, 4, 3):
        best = None
        for cand_n, (code, tag, official) in idx[dig].items():
            if len(cand_n) < min_len:
                continue
            bc = _bigrams(cand_n)
            j = len(bn & bc) / len(bn | bc)
            if j >= thr and (best is None or j > best[0]):
                best = (j, code, tag, official)
        if best:
            return best
    return None

# ----------------------------------------------------------------------------
# 공장-KSIC high-emission sector map (coarse ETS labels → representative KSIC)
#   conservative: generic sector labels get the 중분류(2-digit) representative,
#   marked method=factory_ksic_sector so they are auditable. Finer codes come
#   from KSIC name matching when the label is specific enough.
# ----------------------------------------------------------------------------
def build_sector_map(ksic_map):
    # representative 중분류 per high-emission sector (defensible, no over-claim)
    rep = {
        "steel":   ("24", "중분류", "1차 금속 제조업"),
        "chem_ref":("20", "중분류", "화학 물질 및 화학제품 제조업; 의약품 제외"),
        "cement":  ("23", "중분류", "비금속 광물제품 제조업"),
        "power":   ("35", "중분류", "전기, 가스, 증기 및 공기 조절 공급업"),
    }
    # coarse ETS industry labels (normalized) -> sector
    coarse = {
        "철강": "steel", "비철금속": "steel",
        "석유화학": "chem_ref", "정유": "chem_ref", "화학": "chem_ref",
        "시멘트": "cement", "요업": "cement", "유리요업": "cement", "유리": "cement",
        "발전에너지": "power", "발전": "power", "전기업": "power", "집단에너지": "power",
        "발전·에너지": "power",
    }
    coarse_n = {norm(k): v for k, v in coarse.items()}
    return rep, coarse_n

# Curated coarse umbrella label -> KSIC 중분류/소분류 representative (conf 0.5 proxy).
# Only for labels that map to ONE defensible code; genuinely ambiguous umbrellas
# (광업=05~08, 기타) are intentionally LEFT OUT so they stay blank (데이터없음).
COARSE_KSIC = {
    "폐기물": ("38", "중분류", "폐기물 수집, 운반, 처리 및 원료 재생업"),
    "반도체": ("261", "소분류", "반도체 제조업"),
    "디스플레이": ("262", "소분류", "전자 표시장치 제조업"),
    "반도체.디스플레이.전기전자": ("26", "중분류", "전자부품, 컴퓨터, 영상, 음향 및 통신장비 제조업"),
    "전기전자": ("26", "중분류", "전자부품, 컴퓨터, 영상, 음향 및 통신장비 제조업"),
    "제지": ("17", "중분류", "펄프, 종이 및 종이제품 제조업"),
    "목재": ("16", "중분류", "목재 및 나무제품 제조업; 가구 제외"),
    "자동차": ("30", "중분류", "자동차 및 트레일러 제조업"),
    "조선": ("311", "소분류", "선박 및 보트 건조업"),
    "기계": ("29", "중분류", "기타 기계 및 장비 제조업"),
    "섬유": ("13", "중분류", "섬유제품 제조업; 의복 제외"),
    "음식료품": ("10", "중분류", "식료품 제조업"),
    "통신": ("61", "중분류", "전기 통신업"),
    "수도": ("36", "중분류", "수도업"),
    "항공": ("51", "중분류", "항공 운송업"),
    "항만": ("529", "소분류", "기타 운송관련 서비스업"),
}
COARSE_KSIC_N = {norm(k): v for k, v in COARSE_KSIC.items()}

# non-manufacturing / sector-only ETS labels that have NO meaningful KSIC 업종 code
# (they are GIR 부문 labels, not industries) -> flagged sector_only, not forced.
NONMFG = {norm(x) for x in [
    "건물", "산업", "수송", "전환", "공공·기타", "공공기타", "건설", "산업단지",
    "교통(여객)", "교통(화물)", "교통(해운)", "교통(철도)", "교통(항공)",
]}

def resolve_ksic(label, idx, rep, coarse_n):
    """Return dict(ksic_code, ksic_name, ksic_level, ksic_method, ksic_conf) for one label.
    Tier 1: KSIC multi-level exact (normalized) name match, finest first.
    Tier 2: 공장-KSIC high-emission sector map (coarse label).
    Tier 3: non-manufacturing sector-only label -> blank + flag.
    Tier 4: token-fuzzy against KSIC names.
    else  : unmatched (blank + 데이터없음)."""
    nn = norm(label)
    if not nn:
        return dict(ksic_code="", ksic_name="", ksic_level="", ksic_method="", ksic_conf=0.0)
    # Tier 1: finest level wins
    for dig in (5, 4, 3, 2):
        if nn in idx[dig]:
            code, tag, official = idx[dig][nn]
            return dict(ksic_code=code, ksic_name=official, ksic_level=tag,
                        ksic_method="ksic_name_exact", ksic_conf=1.0)
    # Tier 2: high-emission coarse sector
    if nn in coarse_n:
        sec = coarse_n[nn]
        code, tag, official = rep[sec]
        return dict(ksic_code=code, ksic_name=official, ksic_level=tag,
                    ksic_method="factory_ksic_sector", ksic_conf=0.6)
    # Tier 3: non-manufacturing sector label (explicit, before fuzzy)
    if nn in NONMFG:
        return dict(ksic_code="", ksic_name="", ksic_level="",
                    ksic_method="sector_only_nonmfg", ksic_conf=0.0)
    # Tier 4: char-bigram Jaccard fuzzy (finest first; high threshold)
    best = bigram_best(nn, idx)
    if best:
        return dict(ksic_code=best[1], ksic_name=best[3], ksic_level=best[2],
                    ksic_method="ksic_name_fuzzy", ksic_conf=round(best[0], 2))
    # Tier 5: curated coarse umbrella label -> KSIC 중분류 proxy (mappable umbrellas only)
    if nn in COARSE_KSIC_N:
        code, tag, official = COARSE_KSIC_N[nn]
        return dict(ksic_code=code, ksic_name=official, ksic_level=tag,
                    ksic_method="coarse_label_map", ksic_conf=0.5)
    return dict(ksic_code="", ksic_name="", ksic_level="",
                ksic_method="unmatched", ksic_conf=0.0)

# ----------------------------------------------------------------------------
# Kakao geocoder (reuse cache; only used to FILL entities still missing coords)
# ----------------------------------------------------------------------------
PREFIX = re.compile(r"^(\(주\)|\(유\)|\(재\)|\(사\)|\(합\)|\(학\)|\(의\)|주식회사|유한회사|㈜)")
PAREN = re.compile(r"\([^)]*\)")
PLACE_SUFFIX = re.compile(r"(본사|본점|지사|지점|영업소|영업점|공장|사업장|발전소|빌딩|타워|센터|"
                          r"\d+공장|제\d+공장|물류센터|연구소|지원단)")
def clean_name(s):
    s = str(s or "").strip().replace("㈜", "")
    return PREFIX.sub("", s).strip()
def toks(s):
    s = PAREN.sub(" ", str(s or ""))
    s = re.sub(r"[^0-9A-Za-z가-힣]", " ", s)
    return [t for t in s.split() if t]
def name_score(ec, place):
    e = ec.replace(" ", "")
    p = PLACE_SUFFIX.sub("", str(place or "")).replace(" ", "")
    if len(e) < 2 or len(p) < 2:
        return 0.0
    if e in p or p in e:
        return round(min(len(e), len(p)) / max(len(e), len(p)), 2)
    et, pt = set(toks(ec)), set(toks(place))
    return round(len(et & pt) / max(1, len(et)), 2) if et else 0.0

class Kakao:
    def __init__(self):
        import requests
        self.requests = requests
        k = os.environ.get("KAKAO_API_KEY")
        if not k:
            raise SystemExit("KAKAO_API_KEY not set (PowerShell: $env:KAKAO_API_KEY=\"<REST키>\")")
        self.h = {"Authorization": f"KakaoAK {k}"}
        self.cache = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
        self.calls = 0
    def search(self, q):
        q = (q or "").strip()
        if not q:
            return []
        if q in self.cache:
            return self.cache[q]
        try:
            r = self.requests.get(KEYWORD_URL, headers=self.h,
                                  params={"query": q, "size": 15}, timeout=6)
            self.calls += 1; time.sleep(SLEEP)
            docs = r.json().get("documents", []) if r.status_code == 200 else []
        except Exception:
            docs = []
        out = [{"name": d.get("place_name"), "lon": float(d["x"]), "lat": float(d["y"]),
                "addr": d.get("road_address_name") or d.get("address_name")} for d in docs if d.get("x")]
        self.cache[q] = out
        return out
    def save(self):
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        CACHE.write_text(json.dumps(self.cache, ensure_ascii=False), encoding="utf-8")

def geocode_entity(kak, entity):
    ec = clean_name(entity)
    qs = [entity, ec] + ([ec + " 공장"] if len(ec) > 2 else [])
    best = None
    for q in qs:
        for c in kak.search(q):
            sc = name_score(ec, c["name"])
            if best is None or sc > best[0]:
                best = (sc, c)
        if best and best[0] >= 1.0:
            break
    if best is None:
        return None
    sc, c = best
    return dict(lon=c["lon"], lat=c["lat"], address=c["addr"], matched_place=c["name"],
                name_match=round(sc, 2), coord_source=("kakao" if sc >= 0.6 else "kakao_lowconf"))

# ----------------------------------------------------------------------------
# ETS_MasterList override (공장KSIC매칭_설계_v2.xlsx, sheet 'ETS_MasterList'):
# hand-verified named plant SITES with authoritative 시군구. The sheet itself says
# "좌표를 수동 확정". We geocode the primary site by name (Kakao) and pin SIG_CD to
# the authoritative 시군구. Multi-site companies (포스코/현대제철/쌍용) -> primary
# (dominant production) site, explicitly flagged primary-of-N (no production split here).
#   (match_canons, kakao_query, expect_sgg, multi_note)
MASTERLIST = [
    (["포스코"], "포스코 포항제철소", "포항시",
     "ETS_MasterList: 포항제철소(고로, primary); 타 site 광양제철소(광양시)"),
    (["현대제철"], "현대제철 당진제철소", "당진시",
     "ETS_MasterList: 당진제철소(고로, primary); 타 site 인천공장(인천 동구)·포항공장(포항시)"),
    (["쌍용씨앤이", "쌍용양회공업"], "쌍용씨앤이 동해공장", "동해시",
     "ETS_MasterList: 동해공장(클링커, primary); 타 site 영월공장(영월군)"),
    (["한일시멘트"], "한일시멘트 단양공장", "단양군", "ETS_MasterList: 단양공장(클링커)"),
    (["성신양회"], "성신양회 단양공장", "단양군", "ETS_MasterList: 단양공장(클링커)"),
    (["아세아시멘트"], "아세아시멘트 제천공장", "제천시", "ETS_MasterList: 제천공장(클링커)"),
    (["한라시멘트"], "한라시멘트 옥계공장", "강릉시", "ETS_MasterList: 옥계공장(클링커)"),
    (["삼표시멘트"], "삼표시멘트 삼척공장", "삼척시", "ETS_MasterList: 삼척공장(클링커)"),
    (["고려시멘트"], "고려시멘트 장성공장", "장성군", "ETS_MasterList: 장성공장(클링커)"),
    (["에스케이에너지"], "SK에너지 울산컴플렉스", "31140", "ETS_MasterList: 울산 남구(정유)"),
    (["지에스칼텍스"], "지에스칼텍스 여수공장", "여수시", "ETS_MasterList: 여수공장(정유)"),
    (["s-oil", "에쓰오일", "에스오일"], "에쓰오일 온산공장", "31710",
     "ETS_MasterList: 울산 울주군 온산공장(정유)"),
    (["에이치디현대오일뱅크", "현대오일뱅크"], "현대오일뱅크 대산공장", "서산시",
     "ETS_MasterList: 대산공장(정유)"),
]

def apply_masterlist(master, kak, muni, name2sig, sig2pt):
    """Override coords/SIG for ETS_MasterList named sites. Geocode primary site by name,
    pin SIG_CD to the authoritative 시군구 (centroid fallback if Kakao lands elsewhere)."""
    logs = []
    for canons, query, expect, note in MASTERLIST:
        hit_idx = master.index[master["canon"].isin(canons)]
        if len(hit_idx) == 0:
            logs.append(f"  [skip] no entity for {canons} ({query})")
            continue
        # expect may be a 5-digit SIG_CD (for ambiguous 구 names) or a unique 시군구 name
        forced = expect if (expect.isdigit() and len(expect) == 5) else None
        exp_sig = forced or name2sig.get(expect)     # None only if name ambiguous & no forced SIG
        # geocode primary site by name
        cand = None
        for c in kak.search(query):
            cand = c; break  # top keyword hit
        lon = lat = addr = place = None
        src = "masterlist"
        if cand:
            import geopandas as gpd
            pt = gpd.GeoDataFrame(geometry=gpd.points_from_xy([cand["lon"]], [cand["lat"]]),
                                  crs=4326).to_crs(5179)
            jj = gpd.sjoin(pt, muni, predicate="within", how="left")
            got = jj.iloc[0]["SIG_CD2"] if len(jj) and "SIG_CD2" in jj.columns else None
            got_nm = jj.iloc[0]["SIG_NM2"] if len(jj) else None
            ok = isinstance(got, str) and len(got) == 5 and (
                got_nm == expect or got == forced or (forced is None and exp_sig in (None, got)))
            if ok:  # Kakao point lands in the authoritative 시군구 -> use precise point
                lon, lat, addr, place = cand["lon"], cand["lat"], cand["addr"], cand["name"]
                exp_sig = got; src = "masterlist_kakao"
        if exp_sig is None:
            logs.append(f"  [warn] {canons[0]} expect 시군구 '{expect}' ambiguous & geocode "
                        f"unconfirmed -> coords left as-is, SIG unchanged")
            continue
        if lon is None:                               # geocode failed/elsewhere -> centroid of authoritative SIG
            cx = sig2pt.get(exp_sig)
            if cx is None:
                logs.append(f"  [warn] {canons[0]} no centroid for {exp_sig}"); continue
            lon, lat = cx; src = "masterlist_centroid"; place = query; addr = ""
        sig2name = dict(zip(muni["SIG_CD2"], muni["SIG_NM2"]))
        nm = sig2name.get(exp_sig, expect)
        for ix in hit_idx:
            master.at[ix, "lon"] = f"{lon:.6f}"; master.at[ix, "lat"] = f"{lat:.6f}"
            master.at[ix, "address"] = addr or ""; master.at[ix, "matched_place"] = place or query
            master.at[ix, "coord_source"] = src; master.at[ix, "name_match"] = "1.0"
            master.at[ix, "SIG_CD"] = exp_sig; master.at[ix, "CTPRVN_CD"] = exp_sig[:2]
            master.at[ix, "SIG_KOR_NM"] = nm
            master.at[ix, "note"] = note
            master.at[ix, "needs_review"] = ("Y:masterlist_primary_site" if "primary" in note else "")
        logs.append(f"  [ok] {master.at[hit_idx[0],'entity']} -> {expect} ({exp_sig}) via {src}")
    return logs

# ----------------------------------------------------------------------------
def main():
    t0 = time.time()
    log("=== ETS entity DB enrichment: 좌표·주소·업종코드 ===")

    # ---- load d (raw statement) + existing master ----
    d = pd.read_csv(SRC, dtype=str)
    d["year"] = d["year"].astype(int)
    d["canon"] = d["entity"].apply(canon)
    master = pd.read_csv(MASTER, dtype=str)
    log(f"loaded d: {len(d):,} rows, {d['entity'].nunique():,} raw entities, "
        f"{d['canon'].nunique():,} canonical | master: {len(master):,} entities")

    # ---- KSIC resolver ----
    k_raw, idx = build_ksic_index()
    ksic_map = json.loads(KSIC_MAP.read_text(encoding="utf-8"))
    rep, coarse_n = build_sector_map(ksic_map)
    log(f"KSIC 11차 index: 세세{len(idx[5])} 세{len(idx[4])} 소{len(idx[3])} 중{len(idx[2])} names")

    # resolve every DISTINCT industry label once (audit table)
    labels = sorted(d["industry"].dropna().unique())
    res = {lab: resolve_ksic(lab, idx, rep, coarse_n) for lab in labels}
    audit = pd.DataFrame([{"industry_label": lab, **res[lab]} for lab in labels])
    n_lab = len(labels)
    n_ok = int((audit["ksic_code"] != "").sum())
    log(f"industry labels resolved to KSIC: {n_ok}/{n_lab} distinct "
        f"(exact={int((audit.ksic_method=='ksic_name_exact').sum())}, "
        f"sector={int((audit.ksic_method=='factory_ksic_sector').sum())}, "
        f"fuzzy={int((audit.ksic_method=='ksic_name_fuzzy').sum())}, "
        f"nonmfg={int((audit.ksic_method=='sector_only_nonmfg').sum())}, "
        f"unmatched={int((audit.ksic_method=='unmatched').sum())})")
    KSIC_RES.parent.mkdir(parents=True, exist_ok=True)
    audit.to_csv(KSIC_RES, index=False, encoding="utf-8-sig")

    # per CANONICAL entity: pick FINEST KSIC across all its industry labels
    levrank = {"세세분류": 5, "세분류": 4, "소분류": 3, "중분류": 2, "": 0}
    def best_for_entity(labs):
        cands = [res[l] for l in labs if l in res]
        cands = [c for c in cands if c["ksic_code"]]
        if not cands:
            # keep a sector_only flag if any label was nonmfg, else unmatched
            methods = {res[l]["ksic_method"] for l in labs if l in res}
            m = "sector_only_nonmfg" if "sector_only_nonmfg" in methods else "unmatched"
            return dict(ksic_code="", ksic_name="", ksic_level="", ksic_method=m, ksic_conf=0.0)
        # finest level, then highest conf
        return sorted(cands, key=lambda c: (levrank.get(c["ksic_level"], 0), c["ksic_conf"]))[-1]
    ent_labels = d.groupby("canon")["industry"].agg(lambda s: sorted(set(s.dropna())))
    ent_ksic = {c: best_for_entity(labs) for c, labs in ent_labels.items()}

    # ---- attach KSIC to master (entity-level), via canon ----
    for col in ["ksic_code", "ksic_name", "ksic_level", "ksic_method", "ksic_conf"]:
        master[col] = master["canon"].map(lambda c: ent_ksic.get(c, {}).get(col, ""))
    m_ok = int((master["ksic_code"] != "").sum())
    log(f"master entities with KSIC: {m_ok}/{len(master)} "
        f"({m_ok/len(master)*100:.0f}%)")

    # ---- geocoding: reuse master coords; fill gaps + MasterList site override via Kakao ----
    miss = master[(master["lon"].isna()) | (master["lon"] == "") | (master["lon"].astype(str) == "nan")]
    log(f"entities still missing coords in master: {len(miss)}")
    if not NO_GEOCODE:
        kak = Kakao()
        # GIR boundary once + name->SIG (unique names only) + SIG->centroid
        muni = gpd.read_file(MUNI, encoding="cp949")[["SIG_CD", "SIG_KOR_NM", "geometry"]].to_crs(5179)
        muni["SIG_CD2"] = muni["SIG_CD"].astype(str).str.zfill(5)
        muni["SIG_NM2"] = muni["SIG_KOR_NM"]
        muni = muni[["SIG_CD2", "SIG_NM2", "geometry"]]
        nm_counts = muni["SIG_NM2"].value_counts()
        name2sig = {nm: muni.loc[muni.SIG_NM2 == nm, "SIG_CD2"].iloc[0]
                    for nm in nm_counts[nm_counts == 1].index}  # unambiguous names only
        cent = muni.to_crs(4326).geometry.representative_point()
        sig2pt = {muni.iloc[i]["SIG_CD2"]: (cent.iloc[i].x, cent.iloc[i].y) for i in range(len(muni))}

        # (a) fill entities still missing coords
        filled = 0
        sub = miss if LIMIT is None else miss.head(LIMIT)
        for i, (ix, r) in enumerate(sub.iterrows(), 1):
            gc = geocode_entity(kak, r["entity"])
            if gc:
                for c, v in gc.items():
                    master.at[ix, c] = (f"{v:.6f}" if c in ("lon", "lat") else v)
                filled += 1
            if i % 100 == 0:
                kak.save(); log(f"  geocode-fill {i}/{len(sub)} ({kak.calls} live, {filled} filled)")
        log(f"geocode-fill done: {filled}/{len(sub)} newly geocoded ({kak.calls} live calls)")

        # (b) GIR sjoin for any coords still lacking SIG_CD
        need = master[(master["lon"].astype(str).str.len() > 0)
                      & (master["lon"].astype(str) != "nan")
                      & ((master["SIG_CD"].isna()) | (master["SIG_CD"] == ""))].copy()
        need = need[pd.to_numeric(need["lon"], errors="coerce").notna()]
        if len(need):
            pts = gpd.GeoDataFrame(need[["entity_id"]].copy(),
                geometry=gpd.points_from_xy(pd.to_numeric(need["lon"]), pd.to_numeric(need["lat"])),
                crs=4326).to_crs(5179)
            j = gpd.sjoin(pts, muni, predicate="within", how="left")
            j = j[~j.index.duplicated(keep="first")]
            sigmap = dict(zip(j["entity_id"], j["SIG_CD2"])); nmmap = dict(zip(j["entity_id"], j["SIG_NM2"]))
            n_new = 0
            for ix in need.index:
                sig = sigmap.get(master.at[ix, "entity_id"])
                if isinstance(sig, str) and len(sig) == 5:
                    master.at[ix, "SIG_CD"] = sig; master.at[ix, "SIG_KOR_NM"] = nmmap.get(master.at[ix, "entity_id"])
                    master.at[ix, "CTPRVN_CD"] = sig[:2]; n_new += 1
            log(f"GIR sjoin (newly geocoded): {n_new}/{len(need)} points matched a 시군구")

        # (c) ETS_MasterList named-site override (highest-emission multi-site companies)
        ml_logs = apply_masterlist(master, kak, muni, name2sig, sig2pt)
        for l in ml_logs:
            log(l)
        kak.save()

    # honest flag: ALL 업체(company-aggregate) coords are HQ/site approximations -> needs_review,
    # regardless of name_match (the company-aggregate nature is why placement is unreliable),
    # EXCEPT where ETS_MasterList authoritatively pinned the primary site.
    def _mark(r):
        d_ = str(r.get("designations", ""))
        if "업체" in d_ and str(r.get("coord_source", "")) not in ("masterlist_kakao", "masterlist_centroid"):
            cur = str(r.get("needs_review", "") or "")
            return cur if cur and cur != "nan" else "Y:업체_HQ_approx"
        return str(r.get("needs_review", "") or "").replace("nan", "")
    master["needs_review"] = master.apply(_mark, axis=1)

    # normalize SIG_CD zero-pad
    master["SIG_CD"] = master["SIG_CD"].apply(
        lambda s: str(s).split(".")[0].zfill(5) if pd.notna(s) and str(s) not in ("", "nan") else "")
    master["CTPRVN_CD"] = master["SIG_CD"].apply(lambda s: s[:2] if len(str(s)) == 5 else "")

    n_coord = int(master["lon"].apply(lambda v: str(v) not in ("", "nan") and pd.notna(v)).sum())
    n_sig = int((master["SIG_CD"] != "").sum())
    master.to_csv(MASTER, index=False, encoding="utf-8-sig")
    log(f"wrote master: {len(master):,} entities | coords {n_coord} | SIG_CD {n_sig} | KSIC {m_ok}")

    # ---- fill d (statement-level): every entity×year row gets 좌표·주소·업종코드 ----
    keep = ["entity_id", "canon", "lon", "lat", "address", "matched_place", "name_match",
            "coord_source", "SIG_CD", "SIG_KOR_NM", "CTPRVN_CD", "needs_review", "note",
            "ksic_code", "ksic_name", "ksic_level", "ksic_method", "ksic_conf"]
    mslim = master[[c for c in keep if c in master.columns]].drop_duplicates("canon")
    de = d.merge(mslim, on="canon", how="left")
    de.to_csv(STMT_OUT, index=False, encoding="utf-8-sig")
    row_coord = int(de["lon"].apply(lambda v: str(v) not in ("", "nan") and pd.notna(v)).sum())
    row_ksic = int((de["ksic_code"].fillna("") != "").sum())
    log(f"wrote enriched d: {len(de):,} rows | with coords {row_coord} "
        f"({row_coord/len(de)*100:.0f}%) | with KSIC {row_ksic} ({row_ksic/len(de)*100:.0f}%)")

    # ---- honesty / coverage report (count + EMISSION-weighted) ----
    de["_g"] = pd.to_numeric(de["ghg_emissions"], errors="coerce").fillna(0.0)
    G = de["_g"].sum()
    def emis_share(mask):  # share of cumulative tCO2 (2015-2024) under a row mask
        return de.loc[mask, "_g"].sum() / G * 100 if G else 0.0
    has_coord = de["lon"].apply(lambda v: str(v) not in ("", "nan") and pd.notna(v))
    has_ksic = de["ksic_code"].fillna("") != ""
    has_sig = de["SIG_CD"].fillna("").astype(str).str.len().eq(5)
    lowconf = de["coord_source"].fillna("") == "kakao_lowconf"
    nreview = de["needs_review"].fillna("").astype(str).str.startswith("Y")
    rep_lines.append("")
    rep_lines.append("=== HONESTY / COVERAGE (counts + EMISSION-weighted, cumulative 2015-2024 tCO2) ===")
    rep_lines.append(f"cumulative ghg = {G:,.0f} tCO2 (weight basis)")
    rep_lines.append(f"distinct industry labels: {n_lab} | resolved to KSIC: {n_ok} | "
                     f"unresolved(nonmfg+unmatched): {n_lab - n_ok}")
    rep_lines.append("KSIC method breakdown (entity-level master):")
    rep_lines.append(master["ksic_method"].value_counts(dropna=False).to_string())
    rep_lines.append("")
    rep_lines.append("FIELD COVERAGE (entity / statement-row / emission-weighted):")
    rep_lines.append(f"  업종코드(KSIC): {m_ok}/{len(master)} ent ({m_ok/len(master)*100:.0f}%) | "
                     f"{int(has_ksic.sum())}/{len(de)} rows | {emis_share(has_ksic):.1f}% of tCO2 "
                     f"(missing {100-emis_share(has_ksic):.1f}%)")
    rep_lines.append(f"  좌표/주소:     {n_coord}/{len(master)} ent ({n_coord/len(master)*100:.0f}%) | "
                     f"{int(has_coord.sum())}/{len(de)} rows | {emis_share(has_coord):.1f}% of tCO2 "
                     f"(missing {100-emis_share(has_coord):.1f}%)")
    rep_lines.append(f"  SIG_CD:        {n_sig}/{len(master)} ent | "
                     f"{int(has_sig.sum())}/{len(de)} rows | {emis_share(has_sig):.1f}% of tCO2")
    rep_lines.append("")
    rep_lines.append("⚠ PLACEMENT CONFIDENCE (load-bearing for 지도화):")
    rep_lines.append(f"  coord_source=kakao_lowconf (name_match<0.6, placement suspect): "
                     f"{int(lowconf.sum())} rows = {emis_share(lowconf):.1f}% of tCO2")
    rep_lines.append(f"  needs_review flagged: {int(nreview.sum())} rows = {emis_share(nreview):.1f}% of tCO2")
    rep_lines.append(f"  designation=업체 (HQ/site approx): {emis_share(de['designation']=='업체'):.1f}% of tCO2")
    rep_lines.append("  → downstream choropleth: treat lowconf + 업체 emissions as a separate "
                     "low-confidence placement layer; do NOT impute the missing (데이터없음, never 0-fill).")
    rep_lines.append("")
    # top stranded emitters (no coord / no KSIC)
    ent_g = de.groupby("entity")["_g"].sum()
    strand_coord = de[~has_coord].groupby("entity")["_g"].sum().sort_values(ascending=False).head(8)
    strand_ksic = de[~has_ksic].groupby("entity")["_g"].sum().sort_values(ascending=False).head(8)
    rep_lines.append("top emitters MISSING coords: " + "; ".join(f"{e}({v/1e6:.1f}Mt)" for e, v in strand_coord.items()))
    rep_lines.append("top emitters MISSING KSIC:   " + "; ".join(f"{e}({v/1e6:.1f}Mt)" for e, v in strand_ksic.items()))
    rep_lines.append("")
    rep_lines.append("METHODS / LIMITATIONS:")
    rep_lines.append("- 업종코드: KSIC 11차 multi-level name match (세세>세>소>중) + 공장-KSIC sector map "
                     "(철강24/석화20/정유20/시멘트23/발전35, 중분류 proxy conf 0.6) + bigram fuzzy + "
                     "coarse_label_map (폐기물38/반도체261/자동차30… conf 0.5). 업종코드 = entity-FINEST across "
                     "all of an entity's industry labels (entities sharing a coarse label can legitimately differ).")
    rep_lines.append("- 좌표: Kakao name geocode → EPSG:5179 → GIR sjoin. ETS_MasterList(공장-KSIC) overrode "
                     "named high-emission sites (현대제철→당진 등); coord_source=masterlist_kakao/centroid.")
    rep_lines.append("- ⚠ 공장등록현황 raw 부재 → 업체(95%+ of tCO2) 다사업장은 본사/대표site 근사만 가능 "
                     "(MasterList ~13개사 외 long tail은 HQ-approx). 업종코드도 공장관리번호 site-match 아님.")
    rep_lines.append("- ⚠ 일부 업종코드는 원자료 industry 라벨 오류를 그대로 승계(예 포스코퓨처엠=배터리지만 "
                     "라벨이 '시멘트…'→2331). 임의보정 없이 flag 유지(methodology §2.8).")
    rep_lines.append("- 통합/join 키는 (entity, year, designation): raw d에 (entity,year) 중복 826행 존재.")
    rep_lines.append(f"runtime {time.time()-t0:.0f}s")
    REPORT.write_text("\n".join(rep_lines), encoding="utf-8")
    log(f"wrote report: {REPORT}")
    log("DONE")

if __name__ == "__main__":
    main()
