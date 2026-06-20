# -*- coding: utf-8 -*-
"""Geocode ETS master facilities (power plants + steel/cement/chem) to precise WGS84
lon/lat via Kakao keyword search, then complete facility_emissions_production_ts.csv.

WHY  master_facilities.csv carries only rough SEED coords for the 54 power plants
(coord_source=seed; several plants share one 시군구-centroid) and BLANK coords for
steel/cement/chem. The prior one-shot geocode (output/handoff/elec_geocoded.csv) took
Kakao's first keyword hit and so imported several wrong places (서울복합 -> Seoul Nat'l Univ,
삼척 -> a downtown campus ~30 km off, 광양복합 -> city hall). This re-geocodes with
TOP-N + validation: among Kakao hits, keep only those whose place_name looks like the
facility type AND lie within a distance gate of the region-accurate seed; pick the closest.
If nothing qualifies, KEEP the seed and flag it (no silent wrong coordinate).

OUTPUT
  - data/raw/others/ets_assoc/processed/master_facilities.csv   (lon/lat/주소/codes filled)
  - data/raw/others/ets_assoc/processed/facility_emissions_production_ts.csv  (+lon,lat,CTPRVN_CD,SIG_CD)
  - data/raw/others/ets_assoc/validation/powerplant_geocode_review.csv  (audit: query/candidate/decision)
  - cache: data/interim/kakao_powerplant_cache.json  (full top-N per query; re-runs are free)

Run:  python scripts/preprocess/geocode_powerplants.py
Needs: KAKAO_API_KEY env var; conda geo-cbh (geopandas/requests).
"""
from __future__ import annotations
import json
import math
import os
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
MASTER = ETS / "processed/master_facilities.csv"
PROD = ETS / "processed/facility_emissions_production_ts.csv"
ELEC_GEO = REPO / "output/handoff/elec_geocoded.csv"
REVIEW = ETS / "validation/powerplant_geocode_review.csv"
MUNI = REPO / "data/raw/boundaries/municipal_gir_2024.shp"
CACHE = REPO / "data/interim/kakao_powerplant_cache.json"

KEYWORD_URL = "https://dapi.kakao.com/v2/local/search/keyword.json"
SLEEP = 0.12
# facility-type keyword sets used to recognise a *plant* hit (reject city halls / campuses)
POWER_KW = ["발전", "화력", "복합", "열병합", "에너지", "LNG", "그린파워", "내연", "G/T", "C/C", "G.T"]
STEEL_KW = ["제철", "철강", "스틸", "특수강", "포스코", "현대제철"]
CEM_KW = ["시멘트", "클링커", "C&E", "양회"]
CHEM_KW = ["정유", "화학", "칼텍스", "에너지", "오일", "케미칼", "에틸렌", "NCC", "정제"]


def log(m): print(f"[{time.strftime('%H:%M:%S')}] {m}", flush=True)


def keyset(fid):
    if fid.startswith("POW"):
        return POWER_KW
    if fid.startswith("STEEL"):
        return STEEL_KW
    if fid.startswith("CEM"):
        return CEM_KW
    return CHEM_KW


def km(lon1, lat1, lon2, lat2):
    """approx great-circle km."""
    if None in (lon1, lat1, lon2, lat2):
        return 1e9
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp/2)**2 + math.cos(p1)*math.cos(p2)*math.sin(dl/2)**2
    return 2*r*math.asin(min(1, math.sqrt(a)))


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
        except Exception as e:
            log(f"  kakao err '{q}': {e}")
            docs = []
        out = [{"name": d.get("place_name"), "lon": float(d["x"]), "lat": float(d["y"]),
                "addr": d.get("road_address_name") or d.get("address_name"),
                "cat": d.get("category_name", "")} for d in docs if d.get("x")]
        self.cache[q] = out
        return out

    def save(self):
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        CACHE.write_text(json.dumps(self.cache, ensure_ascii=False), encoding="utf-8")


def build_queries(row, elec_q):
    """Ordered query variants for a facility, most specific first."""
    fid, comp, plant = row["facility_id"], str(row.get("업체명", "") or ""), str(row.get("사업장명", "") or "")
    # strip operator English tag like '한국서부발전 KOWEPO' -> '한국서부발전'
    comp_ko = comp.split()[0] if comp else ""
    base = plant.replace("C/C", "").replace("G/T", "").replace("G.T", "").strip()
    qs = []
    if isinstance(elec_q, str) and elec_q.strip():
        qs.append(elec_q.strip())
    if fid.startswith("POW"):
        for suf in ["화력발전소", "복합화력발전소", "발전소", "복합화력", "에너지"]:
            qs += [f"{base}{suf}", f"{plant}{suf}"]
        if comp_ko:
            qs.append(f"{comp_ko} {base}")
    elif fid.startswith("STEEL"):
        qs += [plant, f"{comp_ko} {plant}", base]
    elif fid.startswith("CEM"):
        qs += [f"{comp_ko} {plant}", f"{comp_ko}{plant}", plant]
    else:  # CHEM
        qs += [comp_ko, f"{comp_ko} 공장", f"{comp_ko} 정유"]
    # de-dup, keep order
    seen, out = set(), []
    for q in qs:
        q = q.strip()
        if q and q not in seen:
            seen.add(q); out.append(q)
    return out


def pick(cands, kws, seed_lon, seed_lat, gate_km):
    """Among candidate docs choose best facility hit: must contain a type keyword;
    if a seed exists prefer the closest within gate; else the first keyword hit."""
    kw_hits = [c for c in cands if any(k in (c["name"] or "") for k in kws)]
    pool = kw_hits or cands
    if seed_lon is not None:
        scored = sorted(((km(seed_lon, seed_lat, c["lon"], c["lat"]), c) for c in pool),
                        key=lambda t: t[0])
        for dist, c in scored:
            if dist <= gate_km and (c in kw_hits or not kw_hits):
                return c, dist, ("kakao" if c in kw_hits else "kakao_nokw")
        return None, (scored[0][0] if scored else 1e9), "rejected_far"
    # no seed: take first keyword hit
    if kw_hits:
        return kw_hits[0], None, "kakao"
    return None, None, "no_kw_hit"


def main():
    t0 = time.time()
    m = pd.read_csv(MASTER, dtype=str).fillna("")
    elec = pd.read_csv(ELEC_GEO, dtype=str) if ELEC_GEO.exists() else pd.DataFrame()
    # elec_geocoded: prior Kakao geocoding of the 54 power plants (address-backed; mostly
    # accurate). Reuse its lon/lat for POW (re-geocoding from scratch fails — combined-cycle
    # plants aren't registered under "XX복합화력"). Key = 사업장명.
    E = {r["plant"]: r for _, r in elec.iterrows()} if len(elec) else {}
    kak = Kakao()

    rows = []
    for _, row in m.iterrows():
        fid = row["facility_id"]
        plant = str(row.get("사업장명", "") or "")
        seed_lon = float(row["lon"]) if str(row.get("lon", "")).strip() else None
        seed_lat = float(row["lat"]) if str(row.get("lat", "")).strip() else None

        if fid.startswith("POW") and plant in E:
            # ---- reuse prior geocoding ----
            e = E[plant]
            esrc = e.get("src", "")
            elon = float(e["lon"]) if str(e.get("lon", "")).strip() else None
            elat = float(e["lat"]) if str(e.get("lat", "")).strip() else None
            if esrc == "kakao" and elon is not None:
                lon, lat, src = elon, elat, "kakao"
                addr = e.get("matched_address", ""); place = e.get("kakao_query", "")
                used_q = e.get("kakao_query", "")
                best_dist = km(seed_lon, seed_lat, elon, elat)
            else:  # elec fell back to seed
                lon, lat, src = (seed_lon, seed_lat, "seed") if seed_lon is not None else (None, None, "unresolved")
                addr = row.get("주소", ""); place = ""; used_q = e.get("kakao_query", ""); best_dist = ""
        else:
            # ---- fresh Kakao geocoding (STEEL/CEM/CHEM, or POW missing from elec) ----
            kws = keyset(fid)
            gate = 25.0 if fid.startswith("POW") else 60.0
            queries = build_queries(row, None)
            matched, best_dist, used_q = None, "", ""
            for q in queries:
                cands = kak.search(q)
                if not cands:
                    continue
                c, dist, status = pick(cands, kws, seed_lon, seed_lat, gate)
                used_q = q
                if c is not None:
                    matched, best_dist = c, dist
                    break
            if matched is not None:
                lon, lat, src = matched["lon"], matched["lat"], "kakao"
                addr = matched["addr"]; place = matched["name"]
            elif seed_lon is not None:
                lon, lat, src = seed_lon, seed_lat, "seed"; addr = row.get("주소", ""); place = ""
            else:
                lon, lat, src = None, None, "unresolved"; addr = ""; place = ""
        rows.append({"facility_id": fid, "업체명": row.get("업체명", ""), "사업장명": plant,
                     "used_query": used_q, "matched_place": place, "matched_addr": addr,
                     "lon": lon, "lat": lat, "seed_lon": seed_lon, "seed_lat": seed_lat,
                     "master_시군구": row.get("시군구", ""),
                     "dist_seed_km": round(best_dist, 1) if isinstance(best_dist, (int, float)) and best_dist < 1e8 else "",
                     "coord_source": src})
    kak.save()
    g = pd.DataFrame(rows)
    log(f"geocode: {kak.calls} live calls; "
        f"kakao={int((g.coord_source=='kakao').sum())} "
        f"seed={int((g.coord_source=='seed').sum())} "
        f"unresolved={int((g.coord_source=='unresolved').sum())}")

    # ---- GIR sjoin: lon/lat (4326) -> SIG_CD (5179, 229) ; CTPRVN_CD = SIG_CD[:2] ----
    have = g[g["lon"].notna()].copy()
    pts = gpd.GeoDataFrame(have, geometry=gpd.points_from_xy(have["lon"], have["lat"]),
                           crs=4326).to_crs(5179)
    muni = gpd.read_file(MUNI, encoding="cp949")[["SIG_CD", "SIG_KOR_NM", "geometry"]].to_crs(5179)
    muni["SIG_CD"] = muni["SIG_CD"].astype(str).str.zfill(5)
    j = gpd.sjoin(pts, muni, predicate="within", how="left")
    j = j[~j.index.duplicated(keep="first")]
    sig = dict(zip(j["facility_id"], j["SIG_CD"]))
    signm = dict(zip(j["facility_id"], j["SIG_KOR_NM"]))
    g["SIG_CD"] = g["facility_id"].map(sig)
    g["CTPRVN_CD"] = g["SIG_CD"].map(lambda s: s[:2] if isinstance(s, str) and len(s) == 5 else "")
    g["SIG_KOR_NM_gir"] = g["facility_id"].map(signm)
    nmatch = g["SIG_CD"].notna().sum()
    log(f"GIR sjoin: {nmatch}/{len(have)} points matched a 시군구 (229); "
        f"{len(have)-nmatch} fell outside (offshore/island?)")

    # ---- needs_review flag: seed/unresolved, far-from-seed kakao, or 시군구 disagreement ----
    def flag(r):
        if r["coord_source"] in ("seed", "unresolved"):
            return "Y:seed/unresolved-coord"
        d = r.get("dist_seed_km")
        try:
            far = float(d) > 20
        except (TypeError, ValueError):
            far = False
        gir = str(r.get("SIG_KOR_NM_gir") or "").strip()
        msig = str(r.get("master_시군구") or "").strip()
        sig_bad = bool(gir) and bool(msig) and (msig not in gir) and (gir not in msig)
        if not gir and r["lon"] is not None:
            return "Y:offshore-no-시군구"
        if far and sig_bad:
            return "Y:far+시군구-differs"
        if sig_bad:
            return "Y:시군구 differs(GIR vs EPSIS) — verify which"
        if far:
            return "Y:>20km from seed — verify"
        return ""
    g["needs_review"] = g.apply(flag, axis=1)
    nrev = int((g["needs_review"] != "").sum())
    log(f"needs_review: {nrev}/{len(g)} facilities flagged for manual check")

    # ---- update master_facilities.csv ----
    upd = m.copy()
    gi = g.set_index("facility_id")
    for c in ["lon", "lat", "SIG_CD", "CTPRVN_CD"]:
        upd[c] = upd["facility_id"].map(gi[c]).where(upd["facility_id"].map(gi[c]).notna(), upd.get(c, ""))
    upd["주소"] = upd["facility_id"].map(gi["matched_addr"]).fillna(upd.get("주소", ""))
    upd["note"] = upd["facility_id"].map(
        lambda f: (f"coord_source={gi.loc[f,'coord_source']}" +
                   (f"; review={gi.loc[f,'needs_review']}" if gi.loc[f, "needs_review"] else ""))
        if f in gi.index else "")
    upd["SIG_KOR_NM_gir"] = upd["facility_id"].map(gi["SIG_KOR_NM_gir"])
    upd["lon"] = upd["lon"].apply(lambda v: f"{float(v):.6f}" if str(v).strip() not in ("", "nan") else "")
    upd["lat"] = upd["lat"].apply(lambda v: f"{float(v):.6f}" if str(v).strip() not in ("", "nan") else "")
    upd.to_csv(MASTER, index=False, encoding="utf-8-sig")
    log(f"updated {MASTER.name}: {len(upd)} facilities")

    # ---- complete facility_emissions_production_ts.csv (join coords by facility_id) ----
    prod = pd.read_csv(PROD, dtype=str)
    for c in ["lon", "lat", "CTPRVN_CD", "SIG_CD"]:
        prod[c] = prod["facility_id"].map(gi[c] if c in gi else {})
    prod["lon"] = prod["lon"].apply(lambda v: f"{float(v):.6f}" if str(v).strip() not in ("", "nan", "None") else "")
    prod["lat"] = prod["lat"].apply(lambda v: f"{float(v):.6f}" if str(v).strip() not in ("", "nan", "None") else "")
    prod["coord_source"] = prod["facility_id"].map(gi["coord_source"])
    prod["needs_review"] = prod["facility_id"].map(gi["needs_review"])
    prod.to_csv(PROD, index=False, encoding="utf-8-sig")
    ncoord = (prod["lon"] != "").sum()
    log(f"completed {PROD.name}: {ncoord}/{len(prod)} rows have lon/lat "
        f"({prod[prod['lon']!='']['facility_id'].nunique()} facilities)")

    # ---- review audit ----
    REVIEW.parent.mkdir(parents=True, exist_ok=True)
    g.to_csv(REVIEW, index=False, encoding="utf-8-sig")
    log(f"wrote review {REVIEW.name}")
    susp = g[g["needs_review"] != ""]
    log(f"NEEDS REVIEW ({len(susp)}):")
    for _, r in susp.iterrows():
        log(f"   {r.facility_id} {r['사업장명']:<12s} src={r.coord_source} "
            f"GIR={r.SIG_KOR_NM_gir} vs EPSIS={r['master_시군구']} | {r.needs_review}")
    log(f"DONE {time.time()-t0:.0f}s")


if __name__ == "__main__":
    main()
