# -*- coding: utf-8 -*-
"""E1 — fetch ETS 명세서배출량(검증배출량) per 업체×연도 → ets_entity_ts (raw + processed).

Source: 공공데이터포털 dataset 15148894 "명세서배출량정보공개" (환경부 온실가스종합정보센터)
  columns: NO·업체명·대상년도·지정구분·부문·계획업종·온실가스배출량·에너지사용량·검증수행기관·중소기업여부
  OpenAPI (odcloud): https://api.odcloud.kr/api/15148894/v1/uddi:535d3946-5dee-43f8-9c07-eca90f4ad99a

Two input paths (whichever is available):
  (A) API  — needs a VALID data.go.kr serviceKey in env ETS_API_KEY. NOTE: as of this
      session the stored 64-hex key returns code -4 "등록되지 않은 인증키" (unregistered);
      a data.go.kr serviceKey is normally a long base64 string. Fix the key (or wait ~1h
      for a just-issued key to propagate) and re-run.
  (B) FILE — drop the downloaded CSV/XLSX into data/raw/others/ets_assoc/raw/ets_public/
      (any *.csv / *.xlsx); this script parses it with no key needed.

Outputs (data/raw/others/ets_assoc/):
  raw/ets_public/ets_15148894_raw.(json|csv kept as-is)
  processed/ets_entity_ts.csv   (entity, year, designation, sector, industry,
                                  ghg_emissions, energy_use, verifier, sme, source)
"""
from __future__ import annotations
import glob
import json
import os
import sys
from pathlib import Path

import pandas as pd

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

BASE = Path("data/raw/others/ets_assoc")
RAW = BASE / "raw" / "ets_public"
PROC = BASE / "processed"
DATASET_ID = "15148894"
UDDI = "uddi:535d3946-5dee-43f8-9c07-eca90f4ad99a"
API = f"https://api.odcloud.kr/api/{DATASET_ID}/v1/{UDDI}"

COLMAP = {
    "업체명": "entity", "대상년도": "year", "지정구분": "designation",
    "부문": "sector", "계획업종": "industry", "온실가스배출량": "ghg_emissions",
    "에너지사용량": "energy_use", "검증수행기관": "verifier", "중소기업여부": "sme",
}


def from_api():
    import requests
    key = os.environ.get("ETS_API_KEY")
    if not key:
        return None, "ETS_API_KEY not set"
    rows, page = [], 1
    while True:
        r = requests.get(API, params={"page": page, "perPage": 1000, "serviceKey": key},
                         timeout=30)
        try:
            js = r.json()
        except Exception:
            return None, f"non-JSON (status {r.status_code}): {r.text[:200]}"
        if r.status_code != 200 or "data" not in js:
            return None, f"API error (status {r.status_code}): {js}"
        rows.extend(js["data"])
        total = js.get("totalCount", len(rows))
        if len(rows) >= total or not js["data"]:
            break
        page += 1
    RAW.mkdir(parents=True, exist_ok=True)
    (RAW / "ets_15148894_raw.json").write_text(
        json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    return pd.DataFrame(rows), None


def from_file():
    files = glob.glob(str(RAW / "*.csv")) + glob.glob(str(RAW / "*.xlsx"))
    files = [f for f in files if "ets_15148894_raw" not in Path(f).name]
    if not files:
        return None, "no dropped CSV/XLSX in raw/ets_public/"
    f = files[0]
    for enc in ("utf-8-sig", "cp949", "utf-8"):
        try:
            df = pd.read_excel(f) if f.endswith("xlsx") else pd.read_csv(f, encoding=enc)
            return df, None
        except Exception as e:
            last = e
    return None, f"could not read {f}: {last}"


def main():
    PROC.mkdir(parents=True, exist_ok=True)
    # prefer a dropped file (no key needed); else API
    df, ferr = from_file()
    src = "file"
    if df is None:
        df, aerr = from_api()
        src = "api"
        if df is None:
            print("=" * 72)
            print("E1 ETS fetch — NOT YET AVAILABLE")
            print("=" * 72)
            print(f"  file path: {ferr}")
            print(f"  api  path: {aerr}")
            print("\n  → Fix ONE of:")
            print("    (A) put a valid data.go.kr serviceKey in env ETS_API_KEY "
                  "(long base64; current 64-hex returns -4 unregistered), then re-run.")
            print(f"    (B) download dataset {DATASET_ID} CSV and drop it in {RAW}\\, then re-run.")
            sys.exit(2)

    df = df.rename(columns={k: v for k, v in COLMAP.items() if k in df.columns})
    keep = [c for c in COLMAP.values() if c in df.columns]
    out = df[keep].copy()
    out["tCO2_source"] = f"공공데이터포털 {DATASET_ID} 명세서배출량정보공개 ({src})"
    out["vintage"] = "IPCC2006"  # ETS/명세서 uses 2006 guidelines (methodology §2.4)
    out.to_csv(PROC / "ets_entity_ts.csv", index=False, encoding="utf-8-sig")

    print("=" * 72)
    print("E1 — ets_entity_ts built")
    print("=" * 72)
    print(f"  source: {src}  -> {PROC / 'ets_entity_ts.csv'}")
    print(f"  rows={len(out)}  entities={out['entity'].nunique() if 'entity' in out else '?'}")
    if "year" in out:
        print(f"  years: {sorted(out['year'].dropna().unique())[:20]}")
    if "sector" in out:
        print(f"  sectors: {out['sector'].dropna().unique()[:12]}")
    print("  ⚠ confirm 온실가스배출량 unit (tCO2eq vs tCO2) from the source header before summing.")


if __name__ == "__main__":
    main()
