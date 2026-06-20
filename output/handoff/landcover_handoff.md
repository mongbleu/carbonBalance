# Handoff — preprocess 세분류토지피복도 (2019) on another desktop

**Goal:** turn the 환경부 세분류토지피복지도(2019) polygons into per–admin-unit land-cover **area (ha)** tables for 7 cover types, at all four scales:
`lc_Municipal-2019.csv` (광역) · `lc_Basic-2019.csv` (기초) · `lc_EMD-2019.csv` (읍면동) · `lc_LI-2019.csv` (리).
(Spec: Prompt-Data-Preprocess.xlsx ROW 5. This dataset is **2019 single-year**.)

## Why this is a handoff
The land-cover .shp isn't on the analysis machine and is large; you're running it elsewhere. Everything below is self-contained — bring the boundary files + the script, download the land-cover tiles there, run.

## 1. Source data (download on that desktop)
- 환경부 **환경공간정보서비스 (EGIS)** → 세분류토지피복지도, 기준연도 **2019**, polygon `.shp` (distributed as **per-도(권역) tiles**; nationwide = many files, millions of polygons). https://egis.me.go.kr
- Put every tile `.shp` (+ `.dbf/.shx/.prj`) under `data/raw/landcover_2019/`.
- ⚠ Confirm the `.prj` CRS. 세분류 maps are often **EPSG:5186** (중부원점 TM) or 5174; the script reprojects to **EPSG:5179** to match the boundaries. If a tile lacks `.prj`, set its CRS before running.

## 2. Boundaries to bring from this repo (GIR = reference, EPSG:5179)
| file (+ siblings) | key | unit |
|---|---|---|
| `data/raw/boundaries/metro_gir_2024.shp` | `CTPRVN_CD` (2-digit) | 시도 17 |
| `data/raw/boundaries/municipal_gir_2024.shp` | `SIG_CD` (5-digit) | 시군구 229 |
| `data/boundary2024/dongri_2024.shp` | `DR_CD` (10-digit, carries `SIG_CD`/`CTPRVN_CD`/`TYPE`=동/리) | 동리 18,816 |

## 3. The 7 land-cover types (map from the 세분류 classification)
`도로(road) · 항만(port) · 철도(railway) · 논(paddy) · 목장및농장(ranch_farm) · 시가지(urban) · 환경기초시설(env_facility)`

The shp has a 세분류(L3) field (name and/or code). **Run the script with `--inspect` first** to see the exact field name and its unique values, then verify the keyword map in the script (`LC_MAP`). Rough correspondence in 환경부 분류체계:
- **urban** ← 시가화건조지역: 주거지역 / 상업지역 / 공업지역
- **road / railway / port** ← 시가화건조지역 > 교통지역: 도로 / 철도 / 항만
- **env_facility** ← 시가화건조지역 > 공공시설지역: 환경기초시설
- **paddy** ← 농업지역: 논 (경지정리답 + 미경지정리답)
- **ranch_farm** ← ⚠ **verify** — likely 농업지역 기타재배지 or 초지 인공초지(목장·양식장); the exact L3 name varies by vintage, so check the `--inspect` output and adjust `LC_MAP["ranch_farm"]`.

Everything not in these 7 is excluded (산림/수역/나지/습지/밭/과수원/etc. are not part of this feature).

## 4. Method (what the script does)
1. Load all tiles → reproject to **EPSG:5179**.
2. Map L3 name → one of the 7 `lc_type` (drop the rest).
3. For each scale, **`geopandas.overlay(..., how="intersection")`** land-cover × boundary → split polygons at admin borders.
4. **area_ha = geometry.area / 10,000** (m² → ha, computed from geometry — *not* from any attribute area).
5. Group by `(admin code × lc_type)`, sum → pivot wide (one column per type) + `total_ha`.

## 5. Run
```bash
# env with geopandas (e.g. conda env carbonBalance)
python landcover_preprocess.py --inspect            # 1) confirm CLASS_FIELD + L3 names
# edit CLASS_FIELD and LC_MAP in the script if needed, then:
python landcover_preprocess.py --scales metro,basic # 광역·기초 first (fast, most important)
python landcover_preprocess.py --scales emd,li      # 읍면동·리 (heavy — see perf note)
```
Edit the CONFIG block at the top of the script (`LC_DIR`, boundary paths, `OUT`, `CLASS_FIELD`, `LC_MAP`).

## 6. Output schema
`lc_{Municipal,Basic,EMD,LI}-2019.csv` — admin code(s) + name + the 7 type columns (ha) + `total_ha` + `year`. EMD/LI also carry `SIG_CD`/`CTPRVN_CD`.

## 7. MUST conventions (match the rest of the pipeline)
- **GIR = reference** for all admin codes; codes as zero-padded strings during the join (the CSV may store them numerically to match `Elec_*`/`comen_*` convention — lossless for Korean codes).
- **Area from geometry in EPSG:5179**, ha. Unit recorded.
- **미매칭 = 데이터 없음** (never 0-fill a missing admin unit). Report match counts.
- **Preserve raw + processed both** (keep the downloaded tiles; write only to `data/processed/second/`).
- **EMD+LI double-count caution**: EMD (동) and LI (리) tables are separate and must NOT be summed together (읍면동 already tile the country); `dongri_2024` already removes 리-parent 읍/면 from the 동 set, so per-scale tables are clean.
- ⚠ **ranch_farm + env_facility** mappings are the two to double-check against your tiles' actual L3 names.

## 8. Performance (nationwide overlay is heavy)
- Process **per-도 tile** if memory is tight: run the overlay tile-by-tile and concat the per-tile aggregates (the script loads all tiles at once — fine on a workstation; if it OOMs, loop tiles).
- Do **metro/basic first** (small boundary sets). **EMD/LI overlay against 18,816 dongri polygons is the slow part** — run it separately; ensure a spatial index (geopandas builds one automatically for overlay).

## 9. Return
Send back `lc_Municipal-2019.csv` / `lc_Basic-2019.csv` / `lc_EMD-2019.csv` / `lc_LI-2019.csv` and I'll integrate them (and reconcile areas vs the GIR boundary areas) into the cross-dataset `ALL_*` merge.
