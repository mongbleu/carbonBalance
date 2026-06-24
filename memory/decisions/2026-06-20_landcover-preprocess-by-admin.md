# 2026-06-20 — 토지피복 세분류 → 행정구역별 면적 전처리 (2022·2023, 전 행정단위)

## 목표
환경부 토지피복지도 **세분류**(2022·2023, G:\세분류YYYY)를 **모든 행정 단위**(시도17·시군구229·
읍면동·동리)의 **분류별 면적(ha)** 으로 집계. LULUCF 산림지(흡수원) 연계용.

## 원천 데이터 (G: 외장 EHDD)
- `G:/세분류{2022,2023}/{일반지역,접경지역}/LC*.gdb` — 도엽별 `patch<도엽코드>` 레이어(MultiPolygon).
  필드 `L1/L2/L3_CODE/_NAME`(대/중/세분류), `Shape_Area`(m²), `IMG_DATE`. 일반=18 GDB(각 ~1000 레이어,
  ~500MB), 접경=1 GDB. **원 CRS=EPSG:5186**(ITRF2000 TM, CM127) ≠ 프로젝트 5179.
- 2023 폴더의 일반 GDB는 파일명이 `LC2022_*.gdb`이나 **IMG_DATE=2022**(2022지도는 2021촬영) → 실제
  2023 edition임을 확인(vintage 검증 통과, 2022 복제 아님).

## 방법 (`scripts/landcover/preprocess_landcover.py <YEAR>`)
1. 조인대상 `data/boundary2024/dongri_2024.shp`(18,816 최소단위, `build_dongri_boundary.py`로 신규 빌드;
   DR_CD·TYPE·GIR SIG_CD(229)·CTPRVN_CD(17) 보유) → 5179→5186 재투영.
2. **대표점 공간조인**: LC 폴리곤 내부대표점(GDAL PointOnSurface)이 속한 동리에 `Shape_Area` 귀속 →
   (동리,세분류) 합. dongri 빌드와 동일 방법론. 외해 폴리곤은 `UNASSIGNED`로 별도집계(은폐·보정 없음).
3. **성능**: GDB당 `osgeo.ogr` **단일 open**(pyogrio 레이어별 재open 대비 ≈25×: 200레이어 11s vs 276s).
   GDB를 로컬 SSD로 복사→처리→삭제(외장HDD 랜덤액세스 회피). 한 해 ~50–75분.
4. 롤업: DR_CD에서 동리=DR_CD·읍면동=DR_CD[:8]+'00'·시군구=SIG_CD·시도=CTPRVN_CD.

## 보정 (`scripts/landcover/fix_class_names.py <YEAR>`)
- **접경 2023(LC2023.gdb, ~경기 173,548 ha)**: L3_CODE만 채워지고 L1/L2_CODE 공백 → 미분류로 빠질 뻔.
  세분류 코드 위계(L1=L3//100*100, L2=L3//10*10; L3∈{990,999}만 진짜 미분류)로 **부모코드 복원·재집계**.
  → 2023 미분류 176,065 ha → **449 ha**, 173k ha가 경기 산림/농업/시가화로 정상 귀속.
- 일부 일반 레코드가 L1_NAME/L2_NAME에 L3명 기입(코드는 정상) → 코드기준 표준명 부여.

## 검증 (face validity, validation §3)
- **커버리지 Σland/admin = 100.0%**(both years). 전국 2022 10,021,118 ha / 2023 10,020,763 ha ≈ 행정면적
  10,020,355 ha. 서울 60,689 ha(≈607km²)·제주 184,788 ha(≈1,848km²) 실측 일치.
- UNASSIGNED(외해) 2022 1,533,910 ha(13.3%)·2023 1,534,317 ha — 대부분 해양수, 정상 제외.
- vintage: 2022지도=2021촬영, 2023지도=2022촬영. **연도 혼용 없음**(독립 산출).

## 산출물 (long-format, ha)
`data/processed/landcover/lc_area_{sido,sigungu,emd,dongri}_{2022,2023}.csv` + `lc_class_lut_*` +
`lc_report_*` + `README.md`. 스냅샷: `results/lc_v0.1_20260620_landcover-by-admin/`(+MANIFEST.sha256).

## 사용자 분류 재분류 (second, 2026-06-20 추가)
- 원 emission-proxy 스킴은 별도 lookup 파일이 아니라 `D:/emission/CarbonEmission/{data_processing,
  data_cleaning}.ipynb`의 `TrimFeature/CleanFeature` **코드**에 존재(VALUE_<L3코드> 면적을 합산/개명).
  원본 VALUE_면적은 lab 공유서버 `\\163.152.49.85\Proj_Li\input\0606\*_lc20{17,18,19}.xlsx`에서 추출.
- 이를 명시적 매핑표 `landuse_reclass.csv`(L3_CODE→reclass_en/value_col)로 **물질화**하고
  `apply_landuse_reclass.py`로 first(`landcover/lc_area_*`)→second(`data/processed/second/Landuse_{Municipal,
  Basic,EMD,Dongri}-{year}{,_wide}.csv`) 적용. 매핑표는 landcover/에 보관.
- **최종 9종**: urban area(111·112·121·131·132·141·151·155·162·163)·Port(152)·Railroad(153)·Road(154)·
  Environmental treatment facility(161)·rice paddy(211·212)·ranch and farm(251)·**forest(311·321·331)**·
  other(나머지). 전국합 10,020,763 ha 보존. 산출 long+wide(`VALUE_<class>`, 모델입력형) × 4단위 × 2년.
- 결정: 원 스킴은 **산림 제외**(흡수원이라 emission proxy 아님)였으나, 본 수지연구는 산림이 LULUCF
  흡수항이라 **forest를 별도 분류로 유지**(사용자 지시). airport(151)·industry(121)는 urban에 포함(분리 옵션 열어둠).

## 한계
- 2022↔2023 일부 L1 증감(산림 −78k·초지 +92k·시가화 +58k ha)은 **map edition 차이(실제변화+분류갱신 혼재)** —
  연차 변화로 직접 해석 금지. 논문 §한계 기술.
- 대표점 조인 → 경계 횡단 폴리곤은 한 단위에 전체 귀속(LC 폴리곤이 작아 오차 미미).
- 면적은 5186 `Shape_Area`. 환경: conda `geo-cbh`(GDAL_DATA/PROJ_LIB 필요), 래퍼 `scripts/landcover/_env.sh`.
