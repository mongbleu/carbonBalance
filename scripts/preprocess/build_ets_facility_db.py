# -*- coding: utf-8 -*-
"""Build a geocoded FACILITY DATABASE from the Korean K-ETS 명세서 statement
(emissions per facility, 2015-2024).

INPUT   data/raw/others/ets_assoc/raw/ets_statement_ts_2015_2024.csv
        10,329 rows = entity × year. cols: authority, entity, year, designation
        (사업장 site | 업체 company), industry, ghg_emissions(tCO2), energy_use(TJ),
        verifier, tCO2_source, vintage, sector(2024 only), sme. NO address/coords.

OUTPUT  data/raw/others/ets_assoc/processed/
          ets_facility_master.csv        one row / distinct entity: info + ADDRESS + lon/lat
                                          + GIR CTPRVN_CD/SIG_CD + geocode quality
          ets_facility_emissions_ts.csv  normalized long emissions ts (+ entity_id)
          ets_facility_emissions_wide.csv entity × year ghg_emissions (tCO2)
        data/raw/others/ets_assoc/validation/ets_facility_geocode_review.csv
        cache: data/interim/kakao_ets_facility_cache.json

GEOCODING  Kakao keyword search (no address in source -> geocode by entity NAME). For each
  distinct entity: clean corporate prefixes, query top-15, score each hit by name-token
  overlap with the entity, pick the best; record name_match score + flag low-confidence.
  Coordinates -> GIR 시군구(229)/시도 by EPSG:5179 sjoin. NO fabricated coords: unmatched
  entities get blank coords + needs_review (methodology §2.8).

  ⚠ LIMITATION: 업체(company) rows are company aggregates -> the coordinate is the HQ / main
  registered location, NOT necessarily the emitting site(s); multi-site companies are not
  spatially resolved. 사업장(site) rows localise better. Flagged in coord_source/note.

Run:  python scripts/preprocess/build_ets_facility_db.py [--limit N]
Needs KAKAO_API_KEY; conda geo-cbh (geopandas/requests).
"""
from __future__ import annotations
import json
import os
import re
import sys
import time
from pathlib import Path

import geopandas as gpd
import pandas as pd
import requests

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.stderr.reconfigure(encoding="utf-8", errors="replace")

REPO = Path("E:/Yuujeong/CarbonBalance")
ETS = REPO / "data/raw/others/ets_assoc"
SRC = ETS / "raw/ets_statement_ts_2015_2024.csv"
MASTER = ETS / "processed/ets_facility_master.csv"
EMIT_TS = ETS / "processed/ets_facility_emissions_ts.csv"
EMIT_WIDE = ETS / "processed/ets_facility_emissions_wide.csv"
REVIEW = ETS / "validation/ets_facility_geocode_review.csv"
MUNI = REPO / "data/raw/boundaries/municipal_gir_2024.shp"
CACHE = REPO / "data/interim/kakao_ets_facility_cache.json"
KEYWORD_URL = "https://dapi.kakao.com/v2/local/search/keyword.json"
SLEEP = 0.11

LIMIT = None
for i, a in enumerate(sys.argv):
    if a == "--limit":
        LIMIT = int(sys.argv[i + 1])

PREFIX = re.compile(r"^(\(주\)|\(유\)|\(재\)|\(사\)|\(합\)|\(학\)|\(의\)|\(주식회사\)|주식회사|유한회사|"
                    r"\(주\)\s|㈜|㈜\s)")
PAREN = re.compile(r"\([^)]*\)")


def log(m): print(f"[{time.strftime('%H:%M:%S')}] {m}", flush=True)


def clean_name(s: str) -> str:
    s = str(s or "").strip()
    s = s.replace("㈜", "")
    s = PREFIX.sub("", s).strip()
    return s


CANON_STRIP = re.compile(r"주식회사|유한회사|유한책임회사|합자회사|\(주\)|\(유\)|\(재\)|\(사\)|\(합\)|"
                         r"\(학\)|\(의\)|㈜|\s+")


def canon(s: str) -> str:
    """Canonical entity key collapsing GIR naming variants. The 2024 export dropped the space
    after 주식회사 (e.g. '주식회사 포스코'→'주식회사포스코'), splitting each firm into 2 entities;
    stripping the corporate token + all whitespace + casefolding re-unifies them."""
    return CANON_STRIP.sub("", str(s or "")).strip().lower()


def tokens(s: str):
    s = PAREN.sub(" ", str(s or ""))
    s = re.sub(r"[^0-9A-Za-z가-힣]", " ", s)
    return [t for t in s.split() if t]


PLACE_SUFFIX = re.compile(r"(본사|본점|지사|지점|영업소|영업점|공장|사업장|발전소|빌딩|타워|센터|"
                          r"\d+공장|제\d+공장|물류센터|연구소|지원단)")


def name_score(entity_clean: str, place: str) -> float:
    """0..1 name similarity. Bidirectional substring (place is often a prefix/suffix of the
    entity or vice-versa, e.g. SK에보닉페록사이드코리아 ⊃ 에보닉페록사이드코리아), after stripping
    common place suffixes (본사/공장/빌딩…); falls back to token overlap."""
    e = entity_clean.replace(" ", "")
    p = PLACE_SUFFIX.sub("", str(place or "")).replace(" ", "")
    if len(e) < 2 or len(p) < 2:
        return 0.0
    if e in p or p in e:
        return round(min(len(e), len(p)) / max(len(e), len(p)), 2)
    et, pt = set(tokens(entity_clean)), set(tokens(place))
    if not et:
        return 0.0
    return round(len(et & pt) / max(1, len(et)), 2)


class Kakao:
    def __init__(self):
        k = os.environ.get("KAKAO_API_KEY")
        if not k:
            raise SystemExit("KAKAO_API_KEY not set")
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
            r = requests.get(KEYWORD_URL, headers=self.h, params={"query": q, "size": 15}, timeout=6)
            self.calls += 1
            time.sleep(SLEEP)
            docs = r.json().get("documents", []) if r.status_code == 200 else []
        except Exception:
            docs = []
        out = [{"name": d.get("place_name"), "lon": float(d["x"]), "lat": float(d["y"]),
                "addr": d.get("road_address_name") or d.get("address_name"),
                "cat": d.get("category_name", "")} for d in docs if d.get("x")]
        self.cache[q] = out
        return out

    def save(self):
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        CACHE.write_text(json.dumps(self.cache, ensure_ascii=False), encoding="utf-8")


def geocode_entity(kak: Kakao, entity: str):
    """Return dict(lon,lat,addr,place,score,coord_source)."""
    ec = clean_name(entity)
    queries = [entity, ec]
    if len(ec) > 2:
        queries.append(ec + " 공장")
    best = None
    for q in queries:
        for c in kak.search(q):
            sc = name_score(ec, c["name"])
            if best is None or sc > best[0]:
                best = (sc, c)
        if best and best[0] >= 1.0:
            break
    if best is None:
        return dict(lon=None, lat=None, addr="", place="", score=0.0, coord_source="no_match")
    sc, c = best
    src = "kakao" if sc >= 0.6 else "kakao_lowconf"
    return dict(lon=c["lon"], lat=c["lat"], addr=c["addr"], place=c["name"],
                score=round(sc, 2), coord_source=src)


def main():
    t0 = time.time()
    df = pd.read_csv(SRC, dtype=str)
    df["ghg_emissions"] = pd.to_numeric(df["ghg_emissions"], errors="coerce")
    df["energy_use"] = pd.to_numeric(df["energy_use"], errors="coerce")
    df["year"] = df["year"].astype(int)
    log(f"loaded {len(df):,} rows, {df['entity'].nunique():,} distinct entities")

    # industry -> sector backfill from 2024 (sector only filled there)
    ind2sec = (df.dropna(subset=["sector"]).groupby("industry")["sector"]
               .agg(lambda s: s.value_counts().idxmax()).to_dict())
    df["sector_f"] = df["sector"].fillna(df["industry"].map(ind2sec))

    # ---- entity registry: one row per CANONICAL entity (variants merged) ----
    def modal(s):
        s = s.dropna()
        return s.value_counts().idxmax() if len(s) else ""
    df["canon"] = df["entity"].apply(canon)
    n_raw = df["entity"].nunique()
    disp = df.groupby("canon")["entity"].agg(modal)          # display name = modal raw variant
    g = df.sort_values("year").groupby("canon")
    reg = pd.DataFrame({"canon": list(g.groups.keys())})
    reg["entity"] = reg["canon"].map(disp)
    agg = g.agg(designations=("designation", lambda s: ";".join(sorted(set(s)))),
                industry=("industry", modal),
                sector=("sector_f", modal),
                sme=("sme", modal),
                authority=("authority", modal),
                year_first=("year", "min"),
                year_last=("year", "max"),
                n_years=("year", "nunique"),
                name_variants=("entity", lambda s: ";".join(sorted(set(s)))))
    reg = reg.merge(agg, left_on="canon", right_index=True)
    # latest-year ghg, preferring 업체(company total) when both designations in that year
    pref = (df.assign(rank=df["designation"].map({"업체": 0, "사업장": 1}).fillna(2))
              .sort_values(["canon", "year", "rank"]))
    latest = pref.groupby("canon").tail(1).set_index("canon")
    reg["year_latest"] = reg["canon"].map(latest["year"])
    reg["ghg_latest"] = reg["canon"].map(latest["ghg_emissions"])
    reg = reg.sort_values("entity").reset_index(drop=True)
    reg["entity_id"] = ["ETS%04d" % (i + 1) for i in range(len(reg))]
    reg = reg[["entity_id", "entity", "canon", "name_variants", "designations", "industry",
               "sector", "sme", "authority", "year_first", "year_last", "n_years",
               "year_latest", "ghg_latest"]]
    if LIMIT:
        reg = reg.head(LIMIT)
    log(f"registry: {len(reg):,} canonical entities (from {n_raw:,} raw name variants)")

    # ---- geocode each canonical entity ----
    kak = Kakao()
    recs = []
    for i, (_, r) in enumerate(reg.iterrows(), 1):
        gc = geocode_entity(kak, r["entity"])
        recs.append({**gc, "entity": r["entity"], "entity_id": r["entity_id"]})
        if i % 200 == 0:
            kak.save()
            log(f"  geocoded {i}/{len(reg)} ({kak.calls} live calls)")
    kak.save()
    gc = pd.DataFrame(recs)
    n_match = int((gc["coord_source"] == "kakao").sum())
    n_low = int((gc["coord_source"] == "kakao_lowconf").sum())
    n_no = int((gc["coord_source"] == "no_match").sum())
    log(f"geocode done: kakao={n_match} lowconf={n_low} no_match={n_no} | {kak.calls} live calls")

    # ---- GIR sjoin -> SIG_CD / CTPRVN_CD ----
    have = gc[gc["lon"].notna()].copy()
    pts = gpd.GeoDataFrame(have, geometry=gpd.points_from_xy(have["lon"], have["lat"]),
                           crs=4326).to_crs(5179)
    muni = gpd.read_file(MUNI, encoding="cp949")[["SIG_CD", "SIG_KOR_NM", "geometry"]].to_crs(5179)
    muni["SIG_CD"] = muni["SIG_CD"].astype(str).str.zfill(5)
    j = gpd.sjoin(pts, muni, predicate="within", how="left")
    j = j[~j.index.duplicated(keep="first")]
    gc["SIG_CD"] = gc["entity_id"].map(dict(zip(j["entity_id"], j["SIG_CD"])))
    gc["SIG_KOR_NM"] = gc["entity_id"].map(dict(zip(j["entity_id"], j["SIG_KOR_NM"])))
    gc["CTPRVN_CD"] = gc["SIG_CD"].map(lambda s: s[:2] if isinstance(s, str) and len(s) == 5 else "")
    n_sig = int(gc["SIG_CD"].notna().sum())
    log(f"GIR sjoin: {n_sig}/{len(have)} entities matched a 시군구")

    gc["needs_review"] = gc.apply(
        lambda r: ("Y:no_match" if r["coord_source"] == "no_match"
                   else "Y:low_name_match(%.2f)" % r["score"] if r["coord_source"] == "kakao_lowconf"
                   else ("Y:no_시군구(offshore?)" if pd.isna(r["SIG_CD"]) and r["lon"] is not None else "")),
        axis=1)

    # ---- master ----
    gi = gc.set_index("entity_id")
    master = reg.copy()
    for c in ["lon", "lat", "addr", "place", "score", "coord_source", "SIG_CD", "SIG_KOR_NM",
              "CTPRVN_CD", "needs_review"]:
        master[c] = master["entity_id"].map(gi[c])
    master = master.rename(columns={"addr": "address", "place": "matched_place",
                                    "score": "name_match"})
    master["note"] = master["designations"].map(
        lambda d: "업체=company aggregate; coord=HQ approx (multi-site not resolved)"
        if "업체" in str(d) else "사업장=site-level")
    for c in ["lon", "lat"]:
        master[c] = master[c].apply(lambda v: f"{float(v):.6f}" if pd.notna(v) else "")
    master.to_csv(MASTER, index=False, encoding="utf-8-sig")
    log(f"wrote {MASTER.name}: {len(master):,} facilities, "
        f"{(master['lon']!='').sum():,} geocoded")

    # ---- normalized emissions ts (+ entity_id), mapped via canonical key ----
    canon2id = dict(zip(reg["canon"], reg["entity_id"]))
    ts = df.copy()
    ts["entity_id"] = ts["canon"].map(canon2id)
    ts = ts[ts["entity_id"].notna()]
    ts = ts.rename(columns={"entity": "entity_raw", "sector_f": "sector"})
    ts = ts[["entity_id", "entity_raw", "designation", "year", "industry", "sector",
             "ghg_emissions", "energy_use", "verifier", "vintage", "authority"]]
    ts.to_csv(EMIT_TS, index=False, encoding="utf-8-sig")
    log(f"wrote {EMIT_TS.name}: {len(ts):,} rows")

    # wide: entity × year ghg (prefer 업체 when both designations in a year)
    w = (ts.assign(rank=ts["designation"].map({"업체": 0, "사업장": 1}).fillna(2))
           .sort_values(["entity_id", "year", "rank"])
           .groupby(["entity_id", "year"]).first().reset_index())
    wide = w.pivot(index="entity_id", columns="year", values="ghg_emissions").reset_index()
    wide.columns = ["entity_id"] + [f"ghg_{c}" for c in wide.columns[1:]]
    wide = reg[["entity_id", "entity"]].merge(wide, on="entity_id", how="left")
    wide.to_csv(EMIT_WIDE, index=False, encoding="utf-8-sig")
    log(f"wrote {EMIT_WIDE.name}: {len(wide):,} entities × years")

    # ---- review ----
    REVIEW.parent.mkdir(parents=True, exist_ok=True)
    rev = master[master["needs_review"] != ""][
        ["entity_id", "entity", "designations", "industry", "matched_place", "address",
         "lon", "lat", "SIG_KOR_NM", "name_match", "coord_source", "needs_review"]]
    rev.to_csv(REVIEW, index=False, encoding="utf-8-sig")
    log(f"wrote {REVIEW.name}: {len(rev):,} flagged for review "
        f"({len(rev)/len(master)*100:.0f}% of facilities)")
    log(f"DONE {time.time()-t0:.0f}s")


if __name__ == "__main__":
    main()
