# 데이터 출처 (declarative)

> 인벤토리·통계·경계도의 출처·구조·단위·vintage. inventory-data-curator/carbon-accounting-designer가 참조.
> 2026-06-04 GitHub 레이아웃으로 재편(영문 파일명). 원본↔영문 매핑: `.migration/manifest.csv`.

## 가공 정본 (long-format, 바로 사용)

| 파일 | scope | 스키마 | 행 |
|---|---|---|---|
| `data/processed/metro_emissions_removals_net_by_fuel.xlsx` | 광역(17 시도) | `시도｜지표｜연도｜연료 구분｜값` | 1,429 |
| `data/processed/municipal_emissions_removals_net_by_fuel.xlsx` | 기초(시군구) | `시도｜시군구｜지표｜연도｜연료 구분｜값` | 20,665 |

- 지표 값: `총배출량`·`순배출량`·`흡수`·`LULUCF 산림지`
- 연도: 2010~ (확인된 시작 2010). 국가 인벤토리는 1990–2023
- **단위: Gg CO₂eq 확정** (2026-06-23, 국가 인벤토리 헤더 "kt CO2-eq". 예: 서울 총배출 2010 ≈ 28,437)

## 논문 다운스케일 모델 입력 (`data/emission_model/`, 2026-12-02 해독)

| 파일 | 내용 |
|---|---|
| `ctprvn_input_before.csv` | 훈련 원천: 시도×연도(2018–19, 18유닛/년) 피처+`label`(총배출 t). **cp949 인코딩** |
| `{sig,emd,li}_input_before.csv` | 예측유닛 피처(2017–2019; 시군구250·읍면동5,065·리15,160). `pop`=주민등록 근사(읍면동 합 ~75M 과대계상 이력) |
| `balance_emd.xlsx` / `balance_li.xlsx` | **논문 결과표**: 구조 `balance = emission_p − SUM` (수치검증 완료). `SUM`=ArcGIS zonal 산림흡수(t, 양수), `emission_p`=모델 배출, `unit_emi`=원모델 intensity(음수 존재=클립 전) |

- 피처 단위: VALUE_*=m²(세분류 L3 면적), energy=**EPSIS 화석발전량 MWh**(`Elec_*`와 동일 스케일, 공통키 corr 0.93), 인구=명.
- **VALUE_urban(=living+work+public) = Σ L3 {111,112,131,132,141,162,163}** — 역공학 확정(corr 0.9975; living=111+112 corr 0.9996).
- ⚠ **법정동코드 vintage(2019↔2024) 개편 4건**: 강원 42→51(2023)·전북 45→52(2024)·군위 경북47720→대구27720(2023, GIR SIG는 47720 유지)·부천 일반구 부활 41190→4119x(2024). 2019 자료(인구·balance) 조인 시 크로스워크 필수 — 누락하면 강원·전북 산림 sink ~14Mt 소실. 구현: `scripts/paper_model/build_paper_budget_ts.py`.

## 원천 (`data/raw/`)

| 위치 | 비고 |
|---|---|
| `data/raw/regional_ghg_2025/regional_ghg_2025_01_seoul.xlsx … _17_jeju.xlsx` | 17개 시도. 인덱스: 01 seoul·02 busan·03 daegu·04 incheon·05 gwangju·06 daejeon·07 ulsan·08 sejong·09 gyeonggi·10 gangwon·11 chungbuk·12 chungnam·13 jeonbuk·14 jeonnam·15 gyeongbuk·16 gyeongnam·17 jeju. 시트구조 파일마다 상이 |
| `data/raw/national_inventory/national_ghg_inventory_1990_2023_ipcc2006.xlsx` | 국가 인벤토리 '06지침 (validation 기준) |
| `data/raw/national_inventory/national_ghg_inventory_1990_2023_ipcc1996.xlsx` | 국가 인벤토리 '96지침 (vintage 교차검증) |

## 경계도 (GIR 2024, `data/raw/boundaries/`)

| shapefile | 키 | features | 비고 |
|---|---|---|---|
| `metro_gir_2024.shp` | `CTPRVN_CD` (2자리) | 17 | dbf에 `CTP_KOR_NM`·`CTP_ENG_NM`·`area_ha` + 탄소수지 속성(총배출량·순배출량·흡수·LULUCF 등) 다수 |
| `municipal_gir_2024.shp` | `SIG_CD` (5자리) | 229 | 동반 .prj |

- **CRS 확정**: **EPSG:5179** (Korea 2000 / Unified CS, UTM-K; TM lon₀ 127.5, lat₀ 38, scale 0.9996, FE 1,000,000, FN 2,000,000).
- dbf 속성 인코딩 cp949. 구 `*.sr.lock`(stale)은 `.migration/stale_locks/`로 격리.
- dbf 기존 탄소수지 값 vs 신규 산정값 정합 대조 필요(어느 쪽 정본인지 명시).

## 토지피복 세분류 → 행정구역별 면적 (2020–2024, `data/processed/landcover/`)

| 파일 | scope | 키 | 비고 |
|---|---|---|---|
| `lc_area_sido_{2020,2021,2022,2023,2024}.csv` | 광역 17 | `CTPRVN_CD` | 시도×세분류 면적(ha) |
| `lc_area_sigungu_{...}.csv` | 기초 229 | `SIG_CD`(GIR) | |
| `lc_area_emd_{...}.csv` | 읍면동 ~5,06x | `EMD_CD` | |
| `lc_area_dongri_{...}.csv` | 동리 ~18,8xx | `DR_CD`(10자리) | 최소단위(동+리) |
| `lc_class_lut_*` / `lc_report_*` / `README.md` | — | `L1/L2/L3_CODE` | 코드↔명, 커버리지·vintage |
| `landuse_reclass.csv` → `data/processed/second/Landuse_{Municipal,Basic,EMD,Dongri}-{year}{,_wide}.csv` | 9종 재분류 (second/ 폴더) | `value_col` | L3→사용자 9종(forest 별도). wide=`VALUE_<class>` 모델입력형. Scale: Municipal=광역·Basic=기초·EMD·Dongri |

- **원천(연도별 상이)**: 환경부 토지피복지도 **세분류**, 원 CRS **EPSG:5186**(ITRF2000 TM, CM127) ≠ 5179.
  - 2022·2023: `G:/세분류{Y}/{일반,접경}지역/LC*.gdb`(도엽별 `patch`), 면적=`Shape_Area`(m²).
  - **2024**: `G:/세분류2024/…/v00_세분류토지피복지도_raw_merge.gpkg`(단일 52GB·41.7M 폴리곤, IMG_DATE 2023).
  - **2020·2021**: 벡터 삭제 → `G:/FinalRaster/LC{Y}_withborder.tif`(1 m 래스터, EPSG:5186, ArcGIS 제작; 픽셀값=세분류 L3코드, NoData 65535). `G:/세분류_{2020,2021}` 폴더는 빈 셸. ⚠파일명 vintage는 ArcGIS 리네임 이력→내용검증 필요.
- **방법**: `dongri_2024.shp` 귀속→4단계 롤업 → `fix_class_names.py` → `apply_landuse_reclass.py`(2nd-stage).
  2022/23=`preprocess_landcover.py`(GDB), 2024=`_gpkg.py`(대표점조인), **2020/21=`_raster.py --decimate 5`**
  (1 m를 5 m로 1-pass decimated read; 1 m 전국은 CPU 병목). conda `geo-cbh`(래퍼 `_env.sh`).
- **vintage**: 2022=2021촬영·2023=2022촬영·2024=IMG_DATE 2023(체인 정합). 7 대분류+990 미분류.
- **검증**: 5 m vs 1 m `.vat.dbf` **−0.05%**, 4-scale rollup 정확정합, 커버리지 99.8–100%. 외해=UNASSIGNED(13.3%).
- ⚠ **연차비교 주의**: 2020/21(5 m raster)↔2022–24(vector)는 방법 상이(~0.1–0.3% 차) — 산림추세는
  방법-동일(1 m vat)로. 연차 L1 증감엔 map edition 효과 혼재. 스냅샷 `results/lc_v0.3_20260621_landcover-2020-2021-2024/`
  (+`lc_v0.1`·`lc_v0.2`). 상세 `memory/decisions/2026-06-20_landcover-2020-2021-2024-raster-and-gpkg.md`.

## ETS 시설 배출 + 지오코딩 (`data/raw/others/ets_assoc/`, `data/raw/EPSIS/`)

| 파일 | scope | 비고 |
|---|---|---|
| `raw/ets_statement_ts_2015_2024.csv` | K-ETS 명세서 원천 | 10,329행=시설×연도(2015–2024). `entity`·`designation`(**사업장 site/업체 company**)·`industry`·`ghg_emissions`(tCO2)·`energy_use`(TJ)·`sector`(2024만)·`sme`. 주소·좌표 없음. ⚠2024 export가 '주식회사 '공백제거→명칭변형 |
| `processed/ets_facility_{master,emissions_ts,emissions_wide}.csv` | 시설 DB(geocoded) | master=**1,636 canonical entity**(명칭 dedup)+주소·lon/lat·GIR `CTPRVN_CD/SIG_CD`·품질. 재현 `build_ets_facility_db.py` |
| `processed/{master_facilities,facility_emissions_production_ts}.csv` | 대형 72시설 | 발전54·철강·시멘트·화학. 정밀좌표+생산량. `geocode_powerplants.py` |
| `data/raw/EPSIS/HOME_발전·판매_발전량_회사별_{2019..2024}.csv` · `data/processed/second/Elec_*` | 발전량 | EPSIS 회사별 발전량 + 발전소 포인트 54기(`Elec_points-2019_2024.gpkg`) |
| `processed/ets_statement_enriched_ts.csv` (v0.4, 2026-06-22) | d 보강 | entity×year 10,329 + 좌표·주소·SIG_CD·**업종코드(ksic_code/name/level/method/conf)**. 업종코드=KSIC 11차+공장-KSIC 5-tier(entity 90%). `enrich_ets_entity_db.py` |
| `processed/ets_factory_{sites,allocated_ts}.csv` (v0.5) | 다사업장 실주소 | 639사·1,578 공장 site(공장등록현황 매칭)+면적/capacity 배분. `allocate_factory_emissions.py` |
| `processed/ets_power_plant_emissions.csv` (v0.3) | 발전 site | 16 GenCo→47 발전소 발전량배분, SIG 부여. `allocate_power_emissions.py` |
| **`processed/ets_site_emissions_ts.csv` (v0.7, 정본)** | **통합 site-level** | **17,112행 entity×site×year, site_type 5종**(factory·power·district_energy·facility_single·company_aggregate)+SIG_CD+tCO2_site. **SITE-RESOLVED 88%(cum)/90%(2024)**. 지역인벤토리·지도화 입력 정본. `build_ets_site_emissions.py` |
| `data/raw/others/factory_registry/factory_points_{2019,2021}.csv` (gitignored, ~80MB) | 공장등록현황 전국 | 202,184 공장(2021). Name·Address·Category(KSIC)·제조시설면적·Long/Lat. 원천=**`D:/emission/CarbonEmission/MyProject57/MyProject57.gdb` → `c{2019,2020,2021}_allFactory_XYTableToPoint`** |
| `scripts/preprocess/comen_address_review.csv` | 집단에너지 operator | 116 operator→ctp_nm/sig_nm/sig_cd·rep_address·multi_site·생산량. ETS 집단에너지 site 귀속 소스 |

- **단위**: ghg_emissions=tCO2(원자료 그대로), energy_use=TJ. K-ETS 명세서 전국합 ~520–624 Mt/년(업체 기준).
- **지오코딩**: Kakao Local API(키워드, 주소 부재) → WGS84(4326) → GIR `municipal_gir_2024` 5179 sjoin → 시군구.
  캐시 `data/interim/kakao_*_cache.json`, `KAKAO_API_KEY` 환경변수. `geocode_kakao.py`=공용 모듈.
- ⚠ **한계**: 업체(company) 좌표=**본사 근사**(다사업장 미해소; 발전사 등). 영문↔한글 음차 lowconf. 명칭
  지오코딩은 본질적 불확실 → `needs_review`(facility DB 42%) 정직 플래그(은폐·임의보정 없음). 스냅샷
  `results/{ets_v0.2_*, ets_facility_v0.1_*}`. 상세 `memory/decisions/2026-06-20_ets-facility-geocoding-and-db.md`.
- ⚠ **공장등록현황 좌표 신뢰 불가(중요)**: `factory_points_*.csv`의 Long/Lat은 **202,184 중 114,833행(57%)이 중복좌표**
  (원 ArcGIS XYTableToPoint 지오코딩 실패→기본/중복점; 예 당진·울산 현대제철이 모두 광주 광산구 좌표). **Address 텍스트가
  신뢰 필드** → SIG는 주소 파싱(시도→GIR CTPRVN[강원42·전북45·제주50], 시군구명)으로. 좌표는 주소-SIG와 일치 시만 사용.
- ⚠ **업종코드(KSIC) = 명칭 기반**(공장관리번호 site-match 아님). 공장등록현황엔 공장관리번호 無(이 export). 매칭은
  회사명 exact co_stem + 영한 ALIAS(s-oil↔에쓰오일·여천엔씨씨↔여천NCC 등). 일부 업종코드는 원자료 industry 라벨오류 승계
  (예 포스코퓨처엠=배터리지만 라벨 '시멘트'→KSIC 2331) — 임의보정 없이 flag.
- **ETS site 발견 chain v0.4→v0.7**(2026-06-22~23, 스냅샷 `results/ets_facility_v0.{4,5,6,7}_*`): v0.4 entity 좌표·주소·
  KSIC 보강 → v0.5 다사업장 공장 실주소+생산앵커 배분(adversarial 검증·2 bug fix) → v0.6 통합표 → v0.7 집단에너지·
  facility_single·NCC alias로 **90% site-resolved**. 잔여 10%=본질적 분산(한수원·철도/항공·소매 다점포·분산 폐기물).
  상세 `memory/decisions/2026-06-22_{ets-entity-enrichment-coords-address-ksic, factory-multisite-discovery-allocation}.md`.

## 파생 경계 (`data/boundary2024/`)

- `dongri_2024.shp` (18,816 = 동 3,655 + 리 15,161) — `scripts/build_dongri_boundary.py`로 빌드. 최소 비중첩
  타일링. `DR_CD`(10자리)·`TYPE`·GIR `SIG_CD`(229)·`CTPRVN_CD`(17)+명·`area_ha`(5179). 읍면동=`DR_CD[:8]+'00'`.
  EPSG:5179. 토지피복·다운스케일 fine-unit 조인·집계 정본.

## 참조·과거자료

- `paper/references/mois_2024_local_admin_districts_population.pdf` — 1인당 정규화 인구·행정코드
- `archive/{carbon_budget_paper, output_emi_bal, carbon_balance}` (+zip, git-ignored) — 이전 산출 (재활용 시 정합 확인)
- `paper/본문/carbon_budget_map_v0.3.hwp` — 논문 정본 초안

## 코드 진입점

- `carbon_budget.config` — 경로·CRS(EPSG:5179)·단위(Gg CO₂eq)·지표명·조인키·시도 인덱스
- `carbon_budget.data.load_metro_budget()` / `load_municipal_budget()` — 정본 long-format 로드
