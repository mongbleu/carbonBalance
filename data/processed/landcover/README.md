# 토지피복 세분류 → 행정구역별 면적 (Land-cover area by admin unit)

환경부 **토지피복지도 세분류**(Level-3, 41+ classes)를 2022·2023년에 대해 전국
1:5000 도엽 단위로 집계하여 **모든 행정 단위**(시도·시군구·읍면동·동리)의
**토지피복 분류별 면적(ha)** 으로 변환한 결과.

## 산출 파일 (`data/processed/landcover/`)

| 파일 | 단위 | 키 | 비고 |
|---|---|---|---|
| `lc_area_sido_<YEAR>.csv` | 광역 17 | `CTPRVN_CD` | 시도 × 세분류 |
| `lc_area_sigungu_<YEAR>.csv` | 기초 229 | `SIG_CD` (GIR) | 시군구 × 세분류 |
| `lc_area_emd_<YEAR>.csv` | 읍면동 ~5,061 | `EMD_CD` (8+`00`) | 읍면동 × 세분류 |
| `lc_area_dongri_<YEAR>.csv` | 동리 ~18,809 | `DR_CD` (10자리) | 최소단위(동+리) × 세분류 |
| `lc_class_lut_<YEAR>.csv` | — | `L1/L2/L3_CODE` | 대/중/세분류 코드↔명 |
| `lc_report_<YEAR>.txt` | — | — | 커버리지·vintage·L1 요약 |

**long-format**: 한 행 = (행정단위 × L3 세분류) → `area_ha`. 컬럼: 행정키 + `L1_CODE/L1_NAME`,
`L2_CODE`, `L3_CODE/L3_NAME`, `area_ha`.

## 방법 (재현: `scripts/landcover/preprocess_landcover.py <YEAR>`)

1. **원천**: `G:/세분류<YEAR>/{일반지역,접경지역}/LC*.gdb` — 도엽별 `patch<도엽코드>` 레이어
   (MultiPolygon). 필드 `L1/L2/L3_CODE/_NAME`(대/중/세분류), `Shape_Area`(m², 원 CRS), `IMG_DATE`.
   원 CRS = **EPSG:5186** (ITRF2000 TM, CM127) — 프로젝트 표준 5179 아님.
2. **조인 대상**: `data/boundary2024/dongri_2024.shp` (18,816 최소단위; `DR_CD`·`TYPE`·
   GIR `SIG_CD`(229)·`CTPRVN_CD`(17) 보유). 5179→5186 재투영.
3. **대표점 공간조인**: 각 LC 폴리곤의 내부대표점(GDAL PointOnSurface)이 속한 동리에
   해당 폴리곤의 `Shape_Area`를 귀속 → (동리, 세분류)별 합. dongri 빌드와 동일 방법론
   (경계 횡단 오차는 LC 폴리곤이 작아 무시 가능). GDB당 osgeo.ogr **단일 open**으로 읽음
   (pyogrio 레이어별 재open 대비 ≈25× 빠름).
4. **롤업**: `DR_CD`에서 파생 — 동리=`DR_CD` | 읍면동=`DR_CD[:8]+'00'` | 시군구=`SIG_CD` |
   시도=`CTPRVN_CD`.

## 정합·한계 (methodology §2.8, validation §3.2)

- **커버리지 Σland/admin**: 2022 기준 **100.0%** (지상 면적이 행정경계 면적과 일치). face validity 통과.
- **UNASSIGNED**: 대표점이 육상 단위 밖(외해·해양수 등)인 폴리곤은 `DR_CD='UNASSIGNED'`로
  **별도 집계·보고**(은폐·임의보정 없음). 2022: 1,533,910 ha(매핑면적의 13.3%, 대부분 외해 수역).
- **단위**: 면적은 원 CRS(5186)의 `Shape_Area`(m²)→ha. 5186↔5179 면적차는 미미.
- **vintage**: `IMG_DATE`(촬영연도)를 도엽별로 집계해 리포트에 명시. 2022 지도 = 2021 촬영.
  2022·2023 데이터를 **섞지 않음**(연도별 독립 산출).
- **L1/L2 명칭**: 일부 원자료가 L1_NAME/L2_NAME 필드에 L3명을 넣음(코드는 정상). 코드별
  **다수결**로 표준명 부여(`fix_class_names.py`; 211→농업지역, 522→습지 등).
- **시군구 체계**: GIR 229 기준(`dongri_2024`가 GIR로 공간정합). boundary2024 252체계 아님.

## 세분류 7 대분류(L1)

100 시가화/건조지역 · 200 농업지역 · 300 산림지역 · 400 초지 · 500 습지 · 600 나지 · 700 수역
(+ 990 미분류 극소). LULUCF 흡수원(산림지=300)과 직접 연계.

## 사용자 분류 재분류 (landuse reclassification)

세분류(L3) → **사용자 최종 분류 9종**으로 재집계한 "second" 산출:

- 매핑표 `landuse_reclass.csv` (`L3_CODE｜L3_NAME｜L1_CODE｜L1_NAME｜reclass_en｜value_col`, 이 폴더에 보관).
  적용 `scripts/landcover/apply_landuse_reclass.py` → **`data/processed/second/`**에 저장(2단계 산출):
  - `Landuse_{Municipal,Basic,EMD,Dongri}-{2022,2023}.csv` — long: `행정키｜landuse｜area_ha`
  - `Landuse_{Scale}-{year}_wide.csv` — wide: `행정키｜VALUE_<class>…｜area_ha_total` (모델입력형)
  - Scale 명: Municipal=광역(시도)·Basic=기초(시군구)·EMD=읍면동·Dongri=동리(18,810)
- **최종 9종**: urban area(111·112·121·131·132·141·151·155·162·163) · Port(152) · Railroad(153) ·
  Road(154) · Environmental treatment facility(161) · rice paddy(211·212) · ranch and farm(251) ·
  **forest(311·321·331, LULUCF 산림 흡수원)** · other(밭·시설재배·과수원·초지·습지·나지·수역·미분류).
- 재분류 정의·면적(`make_landuse_reclass.py`)·적용은 코드로 보존(원 V6 `TrimFeature/CleanFeature` 후속).
  ⚠ 산림은 과거 emission-proxy 스킴에선 제외했으나 본 수지 연구는 **흡수원이므로 forest 별도 유지**.
  airport(151)·industry(121)는 현재 urban에 포함(분리 원하면 매핑표 수정).
