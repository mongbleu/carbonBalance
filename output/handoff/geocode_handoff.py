# -*- coding: utf-8 -*-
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
