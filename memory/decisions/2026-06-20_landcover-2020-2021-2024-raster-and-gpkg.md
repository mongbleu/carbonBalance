# 2026-06-20 — 토지피복 세분류 2020·2021·2024 → 행정구역별 면적 전처리 (raster + gpkg)

## 목표
기존 2022·2023 세분류 전처리(`2026-06-20_landcover-preprocess-by-admin.md`)를 **2020·2021·2024**로 확장.
모든 행정 단위(시도17·시군구229·읍면동·동리18,816)의 분류별 면적(ha). LULUCF 산림지 연계.

## 원천 데이터 실태 (G: 외장 EHDD) — 연도마다 형식이 다름 ⚠
`/carbon-preprocess`의 가정(`G:/세분류{YEAR}/{일반,접경}/*.gdb`)과 **불일치**. 실측:

| 대상연도 | 실제 원천 | 형식 | CRS | 비고 |
|---|---|---|---|---|
| **2020** | `G:/FinalRaster/LC2020_withborder.tif` (13 GB) | 래스터 1 m, UInt16 | 5186 | 벡터(`세분류_2020/`)는 **빈 폴더 셸만 남음**(8.2 MB, 파일 0개) — 삭제됨 |
| **2021** | `G:/FinalRaster/LC2021_withborder.tif` (26 GB) | 래스터 1 m, UInt32 | 5186 | 일반 벡터 삭제. 접경 zip 833개(1.9 GB)는 잔존하나 미사용(래스터가 접경 포함 "withborder") |
| **2024** | `G:/세분류2024/…/v00_세분류토지피복지도_raw_merge.gpkg` (52 GB) | 벡터 41,683,804 폴리곤 | 5186 | L1/L2/L3_CODE/_NAME·IMG_DATE 스키마 = GDB patch와 동일 |

- 래스터 사양: 643,756×613,704 px(3.95×10¹¹), NoData=**65535**, 픽셀 **VALUE = 세분류 L3 코드**(111–990; 990/999=미분류). `.vat.dbf`에 전역 Value→Count.
- 무관 폴더 정리: `G:/20_23`·`20_23_tif_*`·`245(21년)`는 **강수/기후 데이터**(landcover 아님).

## Vintage 검증 — 파일명 신뢰 불가, 내용은 별개 edition (검증 통과)
⚠ FinalRaster tif는 ArcGIS `MosaicToNewRaster`+`Rename` 이력이 뒤섞임: `LC2020`←`Raster2022`,
`LC2022`←`Raster2022`(동일 베이스), `LC2021`←`Raster_2021+Raster2021`. **파일명 연도로 vintage 단정 불가.**
그러나 내용 검증으로 **별개의 순차 edition** 확인:
- vat.dbf 전역 L1(=value//100) 면적이 연도별로 다르고, **산림(L1=300) 단조 시계열** 형성:
  2020 5,930k → 2021 5,925k → 2022(벡터) 5,883k → 2023(벡터) 5,805k ha. → 라벨 순서와 일치, 중복 아님.
- 2024 gpkg `IMG_DATE=2023`. 기존 체인(2022→IMG2021, 2023→IMG2022)과 정합 → 2024는 다음 edition(중복 아님).
- 래스터의 습지/수역이 벡터보다 큰 것은 vintage가 아니라 **"withborder" 범위 차이**(해양수 721 포함);
  육상 dongri 조인 시 외해는 UNASSIGNED로 빠져 육상 L1은 벡터와 정합.
- **결론**: 사용자 라벨대로 LC2020→2020, LC2021→2021, gpkg→2024. ArcGIS 리네임 이력은 한계로 명시.

## 방법
- **2020·2021 (래스터, 5 m decimated)**: `preprocess_landcover_raster.py <YEAR> <1m tif> --decimate 5`.
  블록(8192)별 **decimated read**(`ReadAsArray(buf_xsize=block/5)`, nearest)로 1 m 래스터를 **5 m 셀로 1-pass
  처리**(별도 warp 불필요). 각 블록에서 dongri를 5 m 그리드에 on-the-fly 래스터화(GPKG rtree 공간필터,
  decimated geotransform 정렬) → 셀중심 포함 dongri 귀속(벡터 대표점조인의 래스터 등가, ALL_TOUCHED off,
  비중첩→이중계산 없음). 면적 = 셀수 × 25 m² ÷1e4 = ha. 외해=UNASSIGNED 별도.
  - **5 m 채택 근거**: 1 m 전국(643,756×613,704 = 3.95×10¹¹ px)은 블록당 rasterize+bincount가 CPU 병목
    (~2.5–3.5 h/년, 3-동시 실행 시 contention으로 정체). 5 m(25× 감소)는 ~20–40 분/년이며 행정단위
    면적오차 무시(테스트 box 산림 5 m 108,145 vs 1 m 108,192 ha = **0.04%**). 지도 목적(시군구/시도)에 충분.
    별도 5 m gdalwarp는 LZW write 병목으로 더 느려 폐기 → **decimated read**가 최적.
  - 검증: ① 보존 `acc.sum()==valid cells` ② **독립 교차검증** 5 m 전역 L1 면적(ha) vs 1 m `.vat.dbf`(÷1e4).
  - 비표준 edge 코드(114 등, 전국 극소)는 미분류로 버리지 않고 **코드위계 L1=value//100에 귀속**.
- **2024 (벡터, exact)**: `preprocess_landcover_gpkg.py`. osgeo 단일 open, 200만 폴리곤 청크 →
  PointOnSurface+GetArea(@5186) → dongri sjoin(within) 누적. 2022/2023 벡터 방법론과 동일. 41.7M 피처
  try/except. **완료: 커버리지 100.0%, IMG_DATE 2023, 산림 5,773,604 ha**(시계열 정합).
- **공통 후처리**: `fix_class_names.py <YEAR>`(L1/L2 위계 재구성·미분류 blank) → `apply_landuse_reclass.py`
  (2nd-stage 9분류 `data/processed/second/Landuse_{Municipal,Basic,EMD,Dongri}-{year}{,_wide}.csv`).
- **성능 교훈**: 8코어/64 GB. 1 m raster 3-동시(2020·2021·2024gpkg)는 contention으로 정체 → gpkg(벡터)는
  단독 완주시키고 raster는 **5 m decimated 순차**가 안정·고속. SSD 로컬복사(G.6), 외장 G: HDD I/O 회피.

## 검증 (face validity) — 통과
- **5 m vs 1 m `.vat.dbf`(독립)**: 2020 11,543,438 vs 11,549,135 ha(**−0.05%**), 2021 11,286,164 vs
  11,291,663 ha(**−0.05%**). per-class 최대편차 ≤0.2% → decimated 5 m가 1 m raster에 충실.
- **4-scale rollup 정합**: 전 연도 dongri=emd=sigungu=sido 정확 일치(2020/21/22/23/24 모두 OK).
- **커버리지 Σland/admin**: 2024 100.0%, 2020 99.9%, 2021 99.8%(5 m 경계샘플링으로 일부 극소 동리
  미샘플 — 2021 동리 18,794/18,816). UNASSIGNED(외해) 13.3%(전 연도 정합).
- **L1 시계열**(전국 ha): 산림 5,872k(20)·5,867k(21)·5,883k(22)·5,805k(23)·5,774k(24); 시가화
  709k→785k(도시화 정합). 시도별 토지면적 ±0.5% 안정. **vintage 2024=IMG_DATE 2023** 확인.

## 한계
- **방법 불일치(연차비교 주의)**: 2020·2021=**5 m raster**, 2022/2023/2024=**exact vector**. 동일
  중심포함 규칙이나 5 m 경계샘플링으로 raster연도 산림이 vector연도보다 ~0.1–0.3% 낮음(2020 산림 5.87M
  vs 2022 5.88M). **연차 산림추세는 방법-동일 비교(1 m vat: 2020>2022>2023)로 해석**, raster↔vector
  혼합 직접비교 지양. 5 m 면적오차 자체는 행정단위에서 무시(<0.05% 전국).
- 래스터 파일명 vintage는 ArcGIS 리네임 이력 → 내용검증(산림 단조·IMG_DATE)으로 연도확정. 논문 §한계.
- 2022↔연차 L1 증감은 map edition 차이 혼재 — 연차변화 직접해석 금지(인벤토리 교차검증).
- 산출: first `lc_area_{sido,sigungu,emd,dongri}_{2020,2021,2024}.csv`(+lut+report), second
  `data/processed/second/Landuse_{Municipal,Basic,EMD,Dongri}-{2020,2021,2024}{,_wide}.csv`(9분류).
  스냅샷 `results/lc_v0.3_20260621_landcover-2020-2021-2024/`. 코드 `preprocess_landcover_{raster,gpkg}.py`·
  `_finish_decimate.sh`·`validate_lc_years.py`·`_validate_5m_vs_vat.py`.
