# -*- coding: utf-8 -*-
"""(a) Prove whether the EPSIS 2019 and 2020 files contain the SAME data.
   (b) Retry the ETS odcloud API with the stored key."""
import csv, os, glob, sys
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

def gen_multiset(path):
    """All non-zero generation values (cols 2,4,6,8,10,12), rounded to 0 dp, as a sorted list."""
    vals = []
    with open(path, encoding="cp949", newline="") as fh:
        rows = list(csv.reader(fh))
    for r in rows[2:]:
        if len(r) < 13:
            continue
        co = r[0].strip()
        if co.startswith(("합계", "한전및자회사계", "소계")) or "Total" in co or "Subtotal" in co:
            continue
        for gc in (2, 4, 6, 8, 10, 12):
            try:
                v = float(str(r[gc]).replace(",", "").strip().strip('"'))
            except (ValueError, IndexError):
                continue
            if v and abs(v) > 0.5:
                vals.append(round(v))
    return sorted(vals)

def total_row(path):
    with open(path, encoding="cp949", newline="") as fh:
        rows = list(csv.reader(fh))
    for r in rows:
        if r and ("Total" in r[0] or r[0].strip().startswith("합계")):
            return [r[i] for i in (2, 4, 6, 8, 10, 12, 13)]
    return None

f19 = "data/raw/EPSIS/HOME_발전·판매_발전량_회사별_2019.csv"
f20 = "data/raw/EPSIS/HOME_발전·판매_발전량_회사별_2020.csv"
m19, m20 = gen_multiset(f19), gen_multiset(f20)
print("=" * 64)
print("EPSIS 2019 vs 2020 — are the data identical?")
print("=" * 64)
print(f"  plant-level non-zero generation values: 2019={len(m19)}  2020={len(m20)}")
print(f"  multiset EQUAL (rounded to 1 MWh)?  -> {m19 == m20}")
print(f"  national 합계 Total (수력/석탄/유가스/내연복합/원자력/신재생/총계):")
print(f"    2019: {total_row(f19)}")
print(f"    2020: {total_row(f20)}")
if m19 == m20:
    print("  ⇒ The two files are the SAME dataset (every plant value matches). EPSIS's")
    print("    회사별 발전량 export returns identical data for 2019 and 2020.")
else:
    diff = sorted(set(map(tuple, [(v,) for v in m19])) ^ set(map(tuple, [(v,) for v in m20])))
    print(f"  ⇒ DIFFER. # mismatching values: {len(diff)} (sample: {diff[:8]})")

# (b) ETS API retry --------------------------------------------------------
print("\n" + "=" * 64)
print("ETS odcloud API retry (dataset 15148894)")
print("=" * 64)
try:
    import requests
    key = os.environ.get("ETS_API_KEY", "")
    url = "https://api.odcloud.kr/api/15148894/v1/uddi:535d3946-5dee-43f8-9c07-eca90f4ad99a"
    r = requests.get(url, params={"page": 1, "perPage": 3, "serviceKey": key}, timeout=20)
    print(f"  status={r.status_code}")
    print(f"  body[:400]: {r.text[:400]}")
except Exception as e:
    print(f"  ERROR: {type(e).__name__}: {str(e)[:160]}")
