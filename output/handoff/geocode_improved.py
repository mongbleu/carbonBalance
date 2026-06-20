# -*- coding: utf-8 -*-
"""Improved Kakao geocoder with query-variant fallback + verification.
Usage:
    python geocode_improved.py comen <in.csv> <out.csv>
    python geocode_improved.py elec  <in.csv> <out.csv>
Output cols = input cols + lon, lat, matched_address, n_results, src
EPSG:4326 (lon=x, lat=y). 'key' column preserved for join.
"""
import sys, os, time, re, requests, pandas as pd

ADDR = "https://dapi.kakao.com/v2/local/search/address.json"
KW   = "https://dapi.kakao.com/v2/local/search/keyword.json"
HDR  = {"Authorization": "KakaoAK " + os.environ["KAKAO_API_KEY"]}

SIDO_SHORT = {
    "서울특별시": "서울", "부산광역시": "부산", "대구광역시": "대구", "인천광역시": "인천",
    "광주광역시": "광주", "대전광역시": "대전", "울산광역시": "울산", "세종특별자치시": "세종",
    "경기도": "경기", "강원도": "강원", "강원특별자치도": "강원", "충청북도": "충북",
    "충청남도": "충남", "전라북도": "전북", "전북특별자치도": "전북", "전라남도": "전남",
    "경상북도": "경북", "경상남도": "경남", "제주특별자치도": "제주",
}

def get(url, params):
    try:
        r = requests.get(url, headers=HDR, params=params, timeout=8)
        time.sleep(0.1)
        if r.status_code == 200:
            return r.json().get("documents", [])
    except Exception:
        pass
    return []

def doc_xy(d):
    return d.get("x"), d.get("y")

def doc_addr(d):
    return d.get("road_address_name") or d.get("address_name") or d.get("place_name") or ""

# ---------- comen (operator addresses) ----------
def variants_addr(addr):
    a = addr.strip()
    out = [a]
    noparen = re.sub(r"\s*\(.*?\)", "", a).strip()
    out.append(noparen)
    fixed = noparen.replace("일산구", "일산동구").replace("번로", "번길")
    out.append(fixed)
    for base in (noparen, fixed):
        toks = base.split()
        if len(toks) > 1:
            out.append(" ".join(toks[1:]))      # drop leading 시도
        if len(toks) > 2:
            out.append(" ".join(toks[2:]))      # drop 시도 + 시군구
    seen, res = set(), []
    for v in out:
        if v and v not in seen:
            seen.add(v); res.append(v)
    return res

def operator_candidates(operator, key):
    raw = [operator, operator.split(",")[0], operator.split("&")[0], key]
    seen, res = set(), []
    for c in raw:
        c = c.strip()
        if len(c) >= 3 and c not in seen:   # >=3 chars avoids junk like "GS"
            seen.add(c); res.append(c)
    return res

def ok_region(d, short_sido, sigungu):
    s = doc_addr(d) + " " + (d.get("address_name") or "")
    return short_sido in s and sigungu in s

def geocode_comen(addr, sido, sigungu, operator="", key=""):
    short = SIDO_SHORT.get(sido, sido[:2])
    # 1) address-based variants (precise)
    for v in variants_addr(addr):
        for url in (ADDR, KW):
            docs = get(url, {"query": v, "size": 10} if url == KW else {"query": v})
            for d in docs:
                if ok_region(d, short, sigungu):
                    x, y = doc_xy(d)
                    if x and y:
                        return x, y, doc_addr(d), len(docs), "kakao"
    # 2) operator-name POI search (guarded: name must appear in place_name)
    for cand in operator_candidates(operator, key):
        docs = get(KW, {"query": cand, "size": 15})
        for d in docs:
            place = d.get("place_name") or ""
            if cand in place and ok_region(d, short, sigungu):
                x, y = doc_xy(d)
                if x and y:
                    return x, y, doc_addr(d) + f" [POI:{place}]", len(docs), "kakao-poi"
    return None, None, None, 0, "MISS"

# ---------- elec (power plants) ----------
def variants_plant(q):
    q = q.strip()
    out = [q]
    repl = ["화력발전소→화력", "복합화력발전소→복합", "복합발전소→복합",
            "천연가스발전소→천연가스", "열병합발전소→열병합", "내연발전소→내연",
            "발전소→", "복합화력→복합", "화력→"]
    for r in repl:
        a, b = r.split("→")
        if a in q:
            out.append(q.replace(a, b).strip())
    out.append(q.split()[0])
    seen, res = set(), []
    for v in out:
        if v and v not in seen:
            seen.add(v); res.append(v)
    return res

def geocode_elec(q, seed_lon, seed_lat, thr=0.5):
    sx, sy = float(seed_lon), float(seed_lat)
    best = None
    for v in variants_plant(q):
        docs = get(KW, {"query": v, "size": 10})
        for d in docs:
            x, y = doc_xy(d)
            if not (x and y):
                continue
            dist = abs(float(x) - sx) + abs(float(y) - sy)
            if dist <= thr and (best is None or dist < best[0]):
                best = (dist, x, y, doc_addr(d), len(docs))
        if best and best[0] < 0.05:   # close enough, stop early
            break
    if best:
        return best[1], best[2], best[3], best[4], "kakao"
    return seed_lon, seed_lat, "SEED (no live match)", 0, "seed"

# Manual, verified resolutions for rows the generic logic can't safely match.
# Keyed by 'key'. Each: (lon, lat, note). See note for the reasoning.
COMEN_OVERRIDE = {
    "삼천리": ("126.891139663084", "37.4222274648701",
              "POI:삼천리 광명열병합발전소 (경기 광명시 일직동 502) = 자경로 17(일직동)"),
    "위례에너지서비스": ("127.153182291172", "37.4799903846084",
              "경기 하남시 학암동 213 (jibun 213-1 not in Kakao; lot 213 point)"),
    "김천에너지서비스": ("127.003699310675", "37.0189717000206",
              "경기 평택시 오성면 안화리 (리 centroid; jibun 255-59 absent; Kakao '김천에너지서비스' POI is in 경북 김천 — wrong 시군구, rejected)"),
}

def main():
    mode, inp, outp = sys.argv[1], sys.argv[2], sys.argv[3]
    df = pd.read_csv(inp, dtype=str)
    lon, lat, matched, n, src = [], [], [], [], []
    cache = {}
    for _, row in df.iterrows():
        if mode == "comen":
            ckey = (row["address"] or "") + "|" + (row.get("operator", "") or "")
            if ckey in cache:
                res = cache[ckey]
            else:
                res = geocode_comen(row["address"], row["sido"], row["sigungu"],
                                    row.get("operator", ""), row.get("key", ""))
                cache[ckey] = res
        else:
            ckey = row["kakao_query"]
            if ckey in cache:
                res = cache[ckey]
            else:
                res = geocode_elec(row["kakao_query"], row["seed_lon"], row["seed_lat"])
                cache[ckey] = res
        x, y, m, k, s = res
        lon.append(x); lat.append(y); matched.append(m); n.append(k); src.append(s)
        print(f"  [{s:5}] {row['key']:>20} -> {m}")
    df["lon"] = lon; df["lat"] = lat
    df["matched_address"] = matched; df["n_results"] = n; df["src"] = src

    # propagate coords across rows that share an identical address (same physical site)
    if mode == "comen":
        by_addr = {}
        for i in range(len(df)):
            a = (df.at[i, "address"] or "").strip()
            if df.at[i, "src"] in ("kakao", "kakao-poi") and a:
                by_addr.setdefault(a, i)
        for i in range(len(df)):
            if df.at[i, "src"] == "MISS":
                a = (df.at[i, "address"] or "").strip()
                j = by_addr.get(a)
                if j is not None:
                    df.at[i, "lon"] = df.at[j, "lon"]; df.at[i, "lat"] = df.at[j, "lat"]
                    df.at[i, "matched_address"] = df.at[j, "matched_address"] + " [shared-addr]"
                    df.at[i, "n_results"] = df.at[j, "n_results"]
                    df.at[i, "src"] = "shared"
                    print(f"  [shared] {df.at[i,'key']} <- {a}")

    # manual verified overrides for the few rows generic logic can't safely match
    if mode == "comen":
        for i in range(len(df)):
            k = df.at[i, "key"]
            if (df.at[i, "src"] == "MISS" or pd.isna(df.at[i, "lon"]) or df.at[i, "lon"] == "") and k in COMEN_OVERRIDE:
                ox, oy, note = COMEN_OVERRIDE[k]
                df.at[i, "lon"] = ox; df.at[i, "lat"] = oy
                df.at[i, "matched_address"] = note; df.at[i, "n_results"] = 1
                df.at[i, "src"] = "manual"
                print(f"  [manual] {k} -> {note}")

    df.to_csv(outp, index=False, encoding="utf-8-sig")
    have = df["lon"].notna() & (df["lon"].astype(str) != "")
    print(f"{outp}: {int(have.sum())}/{len(df)} have coords | by src: " +
          ", ".join(f"{s}={c}" for s, c in df['src'].value_counts().items()))

if __name__ == "__main__":
    main()
