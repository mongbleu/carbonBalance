# -*- coding: utf-8 -*-
"""Shared geocoder — Kakao Local API (주소/키워드 → WGS84 좌표).

Used by elec_epsis / factory / comen_kiea stage-2 to attach coordinates before the
spatial join to GIR boundaries (§6 of /carbon-preprocess).

Rules (from the command spec):
  - endpoint: https://dapi.kakao.com/v2/local/search/address.json  (keyword fallback)
  - API key: os.environ["KAKAO_API_KEY"]   (NEVER hardcode)
  - rate limit 10 req/s → time.sleep(0.1) between live calls
  - response is WGS84 (x=lon, y=lat, EPSG:4326)
  - on-disk cache so repeated/large runs don't re-call (공장 수십만 건)

CLI smoke test:  python geocode_kakao.py "서울특별시 종로구 세종대로 209"
"""
from __future__ import annotations
import json
import os
import sys
import time
from pathlib import Path

import requests

ADDR_URL = "https://dapi.kakao.com/v2/local/search/address.json"
KEYWORD_URL = "https://dapi.kakao.com/v2/local/search/keyword.json"
CACHE_PATH = Path("data/interim/geocode_cache.json")
SLEEP = 0.1                       # 10 req/s
TIMEOUT = 5


def _key() -> str:
    k = os.environ.get("KAKAO_API_KEY")
    if not k:
        raise RuntimeError(
            "KAKAO_API_KEY 환경변수가 없습니다. PowerShell: $env:KAKAO_API_KEY=\"<REST키>\" "
            "후 같은 세션에서 실행하세요 (Kakao Developers REST API 키).")
    return k


class Geocoder:
    """Caching Kakao geocoder. (lon, lat) in EPSG:4326, or None if not found."""

    def __init__(self, cache_path: Path = CACHE_PATH, sleep: float = SLEEP):
        self.headers = {"Authorization": f"KakaoAK {_key()}"}
        self.sleep = sleep
        self.cache_path = Path(cache_path)
        self.cache_path.parent.mkdir(parents=True, exist_ok=True)
        self.cache: dict[str, list | None] = {}
        if self.cache_path.exists():
            self.cache = json.loads(self.cache_path.read_text(encoding="utf-8"))
        self.calls = 0

    # -- low-level ---------------------------------------------------------
    def _get(self, url, query):
        r = requests.get(url, headers=self.headers, params={"query": query}, timeout=TIMEOUT)
        self.calls += 1
        time.sleep(self.sleep)
        if r.status_code != 200:
            return None
        docs = r.json().get("documents", [])
        if not docs:
            return None
        d = docs[0]
        x, y = d.get("x"), d.get("y")        # address.json
        if x is None and "address" in d:
            x, y = d["address"].get("x"), d["address"].get("y")
        return [float(x), float(y)] if x and y else None

    def geocode(self, query: str):
        """Return [lon, lat] (WGS84) or None. Address search → keyword fallback. Cached."""
        if query is None:
            return None
        q = str(query).strip()
        if not q:
            return None
        if q in self.cache:
            return self.cache[q]
        res = self._get(ADDR_URL, q) or self._get(KEYWORD_URL, q)
        self.cache[q] = res
        return res

    def geocode_many(self, queries, log_every: int = 200):
        out = {}
        uniq = list(dict.fromkeys(str(q).strip() for q in queries if q is not None and str(q).strip()))
        for i, q in enumerate(uniq, 1):
            out[q] = self.geocode(q)
            if i % log_every == 0:
                self.save()
                print(f"  geocoded {i}/{len(uniq)} (live calls so far: {self.calls})", flush=True)
        self.save()
        hit = sum(v is not None for v in out.values())
        print(f"  geocode done: {hit}/{len(uniq)} resolved, {len(uniq)-hit} unmatched, "
              f"{self.calls} live calls (rest cached)")
        return out

    def save(self):
        self.cache_path.write_text(json.dumps(self.cache, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    q = sys.argv[1] if len(sys.argv) > 1 else "서울특별시 종로구 세종대로 209"
    gc = Geocoder()
    print(f"query: {q!r}\nresult (lon,lat WGS84): {gc.geocode(q)}")
