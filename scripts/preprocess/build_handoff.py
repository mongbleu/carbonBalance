# -*- coding: utf-8 -*-
"""Build output/handoff/ bundle for EXTERNAL Kakao geocoding (run where dapi.kakao.com
is reachable; it is FortiGuard-blocked on this machine).

Inputs (already produced):
  scripts/preprocess/comen_address_review.csv   (operator → rep_address → 시도/시군구/codes)
  scripts/preprocess/elec_geocode_review.csv    (fossil plant → query → current seed coords)
Outputs (output/handoff/):
  handoff.md                       — instructions + embedded tables + return spec
  comen_addresses_to_geocode.csv   — key, operator, address, sido, sigungu, sig_cd, multi_site
  elec_plants_to_geocode.csv       — key, plant, kakao_query, seed_lon, seed_lat (refine seed→live)
  geocode_handoff.py               — the script to run THERE (reads a *_to_geocode.csv → *_geocoded.csv)
"""
from __future__ import annotations
from pathlib import Path
import pandas as pd

HERE = Path("scripts/preprocess")
OUT = Path("output/handoff")
OUT.mkdir(parents=True, exist_ok=True)

# ---- comen operators (those with an address) ------------------------------
c = pd.read_csv(HERE / "comen_address_review.csv", dtype=str)
c = c[c["rep_address"].notna() & (c["rep_address"].str.strip() != "")].copy()
c = c.drop_duplicates(subset=["operator"])
comen = pd.DataFrame({
    "key": c["operator"],
    "operator": c["operator"],
    "address": c["rep_address"],
    "sido": c["ctp_nm"], "sigungu": c["sig_nm"], "sig_cd": c["sig_cd"],
    "multi_site": c["multi_site"], "n_admin_sites": c["n_admin_sites"],
})
comen.to_csv(OUT / "comen_addresses_to_geocode.csv", index=False, encoding="utf-8-sig")

# ---- elec fossil plants (currently seed coords → refine via Kakao) ---------
elec_rows = []
try:
    e = pd.read_csv(HERE / "elec_geocode_review.csv", dtype=str)
    for _, r in e.iterrows():
        elec_rows.append({"key": r.get("plant_clean"), "plant": r.get("plant_clean"),
                          "kakao_query": r.get("query"),
                          "seed_lon": r.get("lon"), "seed_lat": r.get("lat")})
except Exception:
    pass
elec = pd.DataFrame(elec_rows)
if len(elec):
    elec.to_csv(OUT / "elec_plants_to_geocode.csv", index=False, encoding="utf-8-sig")

# ---- the geocoder script to run in the unblocked environment ---------------
GEOCODER = r'''# -*- coding: utf-8 -*-
"""Run in an environment where https://dapi.kakao.com is reachable.
Usage:  set KAKAO_API_KEY, then:
    python geocode_handoff.py comen_addresses_to_geocode.csv address  comen_geocoded.csv
    python geocode_handoff.py elec_plants_to_geocode.csv  kakao_query elec_geocoded.csv
Reads <input.csv>, geocodes the <query_col>, writes <output.csv> with lon/lat (EPSG:4326).
"""
import sys, time, os, requests, pandas as pd
ADDR = "https://dapi.kakao.com/v2/local/search/address.json"
KW   = "https://dapi.kakao.com/v2/local/search/keyword.json"
def main():
    inp, qcol, outp = sys.argv[1], sys.argv[2], sys.argv[3]
    key = os.environ["KAKAO_API_KEY"]                 # do NOT hardcode
    hdr = {"Authorization": f"KakaoAK {key}"}
    df = pd.read_csv(inp, dtype=str)
    lon, lat, matched, n = [], [], [], []
    cache = {}
    for q in df[qcol].fillna(""):
        if q in cache:
            x, y, m, k = cache[q]
        elif not q.strip():
            x = y = m = None; k = 0
        else:
            x = y = m = None; k = 0
            try:
                r = requests.get(ADDR, headers=hdr, params={"query": q}, timeout=8)
                time.sleep(0.1)                       # rate limit: <=10/s
                docs = r.json().get("documents", []) if r.status_code == 200 else []
                if not docs:                          # fallback: keyword (POI) search
                    r = requests.get(KW, headers=hdr, params={"query": q, "size": 5}, timeout=8)
                    time.sleep(0.1)
                    docs = r.json().get("documents", []) if r.status_code == 200 else []
                if docs:
                    d = docs[0]; x = d.get("x"); y = d.get("y")
                    m = d.get("road_address_name") or d.get("address_name") or d.get("place_name")
                    k = len(docs)
            except Exception as ex:
                m = f"ERR:{type(ex).__name__}"
            cache[q] = (x, y, m, k)
        lon.append(x); lat.append(y); matched.append(m); n.append(k)
    df["lon"] = lon; df["lat"] = lat; df["matched_address"] = matched; df["n_results"] = n
    df.to_csv(outp, index=False, encoding="utf-8-sig")
    ok = sum(1 for v in lon if v)
    print(f"{outp}: {ok}/{len(df)} geocoded")
if __name__ == "__main__":
    main()
'''
(OUT / "geocode_handoff.py").write_text(GEOCODER, encoding="utf-8")

# ---- handoff.md -----------------------------------------------------------
def md_table(df, cols, headers):
    out = ["| " + " | ".join(headers) + " |", "|" + "|".join(["---"] * len(headers)) + "|"]
    for _, r in df.iterrows():
        out.append("| " + " | ".join(str(r[c]) if pd.notna(r[c]) else "" for c in cols) + " |")
    return "\n".join(out)

comen_sorted = comen.sort_values("operator")
ms = comen[comen["multi_site"] == "True"]
lines = []
lines.append("# Geocoding handoff — Kakao Local API (run in an unblocked environment)\n")
lines.append("**Why:** on the analysis machine, `dapi.kakao.com` is blocked by the corporate "
             "FortiGate (FortiGuard web filter), so live Kakao geocoding cannot run there. "
             "Run the geocoding here (mobile hotspot / home / any non-corporate network), then "
             "return the `*_geocoded.csv` files and I'll merge the coordinates back.\n")
lines.append("## How to run\n")
lines.append("```bash\n"
             "pip install requests pandas\n"
             "export KAKAO_API_KEY=\"<your Kakao REST API key>\"   # do NOT hardcode\n"
             "python geocode_handoff.py comen_addresses_to_geocode.csv address     comen_geocoded.csv\n"
             "python geocode_handoff.py elec_plants_to_geocode.csv  kakao_query    elec_geocoded.csv\n"
             "```\n"
             "- Endpoint: `https://dapi.kakao.com/v2/local/search/address.json` (주소 검색); "
             "falls back to `/keyword.json` (POI) when an address has no exact match.\n"
             "- Rate limit 초당 10건 → the script already inserts `time.sleep(0.1)`.\n"
             "- Output coords are **EPSG:4326 (lon=x, lat=y)**. I reproject to EPSG:5179 on merge.\n")
lines.append("## Return format\n"
             "Send back `comen_geocoded.csv` and `elec_geocoded.csv` — same columns as the input "
             "plus `lon, lat, matched_address, n_results`. Keep the `key` column unchanged so I can join.\n")
lines.append("## What needs geocoding\n")
lines.append(f"### 1) 집단에너지 operators — {len(comen)} addresses "
             f"(`comen_addresses_to_geocode.csv`)\n")
lines.append("Admin codes (시도/시군구) are ALREADY resolved from the address text; geocoding adds the "
             "point coordinate. Verify each result lands in the listed 시군구. "
             f"⚠ {len(ms)} are **multi-site operators** (production is operator-level and NOT split; "
             "the address below is the chosen representative production site — see "
             "`_comen_roster_lines.csv` for all of their site addresses if you want every point):\n")
lines.append(md_table(comen_sorted, ["operator", "address", "sido", "sigungu", "multi_site"],
                      ["operator", "address(주소)", "시도", "시군구", "multi_site"]))
lines.append("")
if len(elec):
    lines.append(f"\n### 2) (optional) 화력발전소 — {len(elec)} plants "
                 "(`elec_plants_to_geocode.csv`)\n")
    lines.append("These currently use **approximate seed coordinates**; re-geocoding by plant name "
                 "(keyword search) upgrades them to live Kakao points. Use the `kakao_query` column.\n")
    lines.append(md_table(elec, ["plant", "kakao_query", "seed_lon", "seed_lat"],
                          ["plant", "kakao_query", "seed_lon", "seed_lat"]))
    lines.append("")
lines.append("\n## Source-of-truth files (already in the repo)\n"
             "- `scripts/preprocess/comen_address_review.csv` — full per-operator detail (codes, status, production)\n"
             "- `scripts/preprocess/_comen_roster_lines.csv` — all 868 parsed roster address lines (multi-site)\n"
             "- `scripts/preprocess/elec_geocode_review.csv` — fossil-plant geocode review\n")

(OUT / "handoff.md").write_text("\n".join(lines), encoding="utf-8")

print("wrote:")
for p in ["handoff.md", "comen_addresses_to_geocode.csv", "elec_plants_to_geocode.csv", "geocode_handoff.py"]:
    f = OUT / p
    if f.exists():
        print(f"  {f}  ({f.stat().st_size:,} bytes)")
print(f"comen operators with address: {len(comen)} (multi_site={len(ms)}) ; elec plants: {len(elec)}")
