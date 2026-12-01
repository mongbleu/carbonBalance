# 참조 파일 (References)

> 모든 경로는 작업 디렉토리(`E:\5_개인연구\탄소수지논문`) 기준 상대경로.
> 2026-06-04 GitHub 표준 레이아웃으로 재편(영문 파일명). 원본↔영문 매핑: `.migration/manifest.csv`, `data/README.md`.

## 핵심 데이터 — 가공 정본 (long-format)

| 파일 | 용도 |
|---|---|
| `data/processed/metro_emissions_removals_net_by_fuel.xlsx` | **광역(시도) 정본**. long-format: `시도｜지표｜연도｜연료 구분｜값` (1,429행). 지표=총배출량·순배출량·흡수·LULUCF 산림지 |
| `data/processed/municipal_emissions_removals_net_by_fuel.xlsx` | **기초(시군구) 정본**. `시도｜시군구｜지표｜연도｜연료 구분｜값` (20,665행) |
| `data/processed/landcover/lc_area_{sido,sigungu,emd,dongri}_{2020,2021,2022,2023,2024}.csv` | **토지피복 세분류 × 행정단위 면적(ha) 정본 (first)**. 환경부 세분류(원CRS EPSG:5186)를 `dongri_2024`에 귀속→4단계 롤업. long-format `행정키｜L1/L3_CODE/NAME｜area_ha`. **방법별 산정**: 2022/2023=`G:/세분류YYYY` GDB 대표점조인, 2024=`G:/세분류2024` 52GB gpkg 대표점조인(`preprocess_landcover_gpkg.py`), **2020/2021=`G:/FinalRaster/LC{Y}_withborder.tif`(1m, 벡터삭제) → `preprocess_landcover_raster.py --decimate 5`(5m, vat대비 −0.05%)**. 커버리지 99.8–100%. +`lc_class_lut_*`·`lc_report_*`. 재현 `preprocess_landcover{,_gpkg,_raster}.py`. LULUCF 산림지(300) 연계. ⚠연차증감=map edition차(직접해석 금지). ⚠2020/21(5m raster)↔2022–24(vector) 연차비교는 방법-동일(1m vat)로 |
| `data/processed/landcover/landuse_reclass.csv` (매핑표) → `data/processed/second/Landuse_{Municipal,Basic,EMD,Dongri}-{year}{,_wide}.csv` | **사용자 분류 재분류 (second, second/ 폴더)**. `landuse_reclass.csv`(L3→9종) 적용. 9종: urban area·Port·Railroad·Road·Environmental treatment facility·rice paddy·ranch and farm·**forest(311/321/331)**·other. long + wide(`VALUE_<class>`, 모델입력형). Scale: Municipal=광역·Basic=기초·EMD=읍면동·Dongri=동리. 재현 `scripts/landcover/{make,apply}_landuse_reclass.py` |
| `data/processed/ets_admin/ets_{sig,metro}_emissions_ts.csv` | **ETS site 배출 행정단위 집계 (지도화 입력, ets_map v0.1, 2026-06-23)**. v0.7 `ets_site_emissions_ts.csv`(tCO2)를 (SIG_CD/CTPRVN_CD)×year 합산·**Gg 환산(÷1000)**+n_sites·n_entities. SIG_CD 결측 566행=`ets_unassigned_report.csv` 별도(재배분 안 함). 보존 정확. 재현 `scripts/maps/aggregate_ets_site_to_admin.py`. ⚠ETS=대형점원 부분집합(지역총배출 아님)·보완 산업레이어 |
| `data/processed/ets_admin/ets_share_{sig,metro}_2023.csv` + `output/maps/ets_{site_emissions,share_of_total}_{sigungu,metro}_2023.png` | **ETS site choropleth + 산업집중도(ETS÷지역 정본 총배출 Gg)**. 집중도 분모=정본 xlsx, 이름→SIG_CD 크로스워크(227/246). >100%(포항 등 16 SIG)=생산기반↔영토기반 회계차(정직 유지). 재현 `scripts/maps/{ets_share_of_regional,map_ets_site_choropleth,map_ets_share}.py`. 스냅샷 `results/ets_map_v0.1_*` |
| `data/processed/ets_admin/ets_{emd,dongri}_emissions_ts.csv` + `ets_sites_point.shp` | **ETS site EMD·동리 집계 + site 포인트 (ets_map v0.2, 2026-06-23)**. site lon/lat→`dongri_2024` point-within sjoin→DR_CD·EMD(=DR_CD[:8]+'00') 롤업. emd 848 읍면동×yr·dongri 1,029 동리×yr(TYPE 동/리). **`ets_sites_point.shp`=1,971 site 포인트(EPSG:5179, utf-8+.cpg)**: ent_id·entity·site_nm·site_typ·alloc·SIG_CD(주소)·SIG_sjoin·DR_CD·EMD_CD·lon·lat·t2022/23/24(tCO2). ⚠district_energy 399 좌표無→EMD/DR UNASSIGNED(`ets_emd_dongri_unassigned.csv`). ⚠factory 좌표부정확이나 sjoin-SIG vs 주소SIG 99.6% 일치(SIG 내부 jitter). 보존 정확. 재현 `scripts/maps/aggregate_ets_site_to_emd_dongri.py`. 스냅샷 `results/ets_map_v0.2_*` |

| `data/processed/budget/budget_{metro,municipal}_ts.csv` + `output/maps/budget_*_2023.png` | **탄소수지 정본 재계산 + 첫 탄소수지지도 (budget v0.1, 2026-06-23)**. 영토기반(직접) 회계: `gross_terr_Gg`(총배출 직접)·`removal_forest_Gg`(LULUC산림지)·`net_terr_Gg`(=gross+removal). **순배출=총배출(직접)−산림지흡수**(사용자 결정; 정본 순배출 컬럼은 더 넓은 LULUCF라 미사용, 차이 7.9%). 코드키 광역 CTPRVN_CD 17·기초 SIG_CD 229(세종 36110·군위 47720 alias). 지도 8종(gross/removal/net×광역/기초+면적당 net, net=diverging 0기준). 검증표 `results/budget_v0.1_*/validation/reconciliation_metro_vs_sigungu.csv`(광역↔기초 |diff|≈0). 재현 `scripts/budget/{build_carbon_budget,map_carbon_budget}.py`. ⚠렌더 geo-ml3. 스냅샷 `results/budget_v0.1_*` |

| `data/processed/budget/dongri_gross_downscaled_ets.csv` (+ `scripts/budget/build_gross_downscale_ets.py`) | **dongri gross 다운스케일 v0.2 — ETS 점원 앵커 하이브리드 (2026-06-24 repo 반영, 직전 세션 build)**. v0.1 토지피복-only(공간CV R²<0)의 NEXT 정밀화. `gross[d]=ets_contrib[d]+nonets[d]`: `ets_sig=Σ_d ETS_dongri`, `scale=min(1,budget_sig/ets_sig)`(ETS≤budget 캡), `ets_contrib=ETS_dongri·scale`, `nonets[d]=max(budget_sig−ets_sig,0)·LC_share[d]`(LC_share=v0.1 모델 raw share) ⇒ **Σ_sig gross==budget 정확(mass-preserving)**. 입력 `ets_dongri_emissions_ts.csv`(2023)+v0.1 LC share. 컬럼 DR_CD·SIG_CD·ets·ets_contrib·nonets·gross_cal_tCO2(tCO2). ⚠**중간 산출물**: `dongri_carbon_budget.csv`(net) 미통합·전용 결과리포트 미생성(`_validation/gross_downscale_report.txt`=v0.1 잔존)·결과 미검증. 재현 `scripts/budget/build_gross_downscale_ets.py`. NEXT: net 통합·검증·스냅샷(dongri_budget v0.2) |
| `data/processed/paper_budget/balance_{fine,sig,sido}_2021_2023.csv` + `output/maps/paper/*.png` + `deliverables/carbon_map_system_v2.0_20261202/` | **★논문·시스템 전달 정본★ 탄소수지 시계열 2021–2023 (paper_budget v1.0, 2026-12-02)**. **명명·단위 규약(2026-12-02 확정)**: 파일·레이어·컬럼 = emission(구 gross)·balance(구 net)·removal + 연도, 스케일 토큰 **dongri/emd/sig/sido**(구 fine→dongri), **단위 전 스케일 tCO2eq 통일**(1 Gg=1,000 t; Gg는 검증 서술 환산만) — 테이블 `balance_{dongri,emd,sig,sido}_2021_2023.csv`(컬럼 emission_t·removal_t·balance_t)·지도 21종 `{balance,emission}_{dongri,emd,sig}_<yr>.png`+`removal_*`(라벨 tCO₂eq)·GIS `carbon_balance_2021_2023.gpkg`(레이어 balance_{dongri,emd,sig,sido})·SHP 필드 E21_T/B21_T/RMV_T·**GeoJSON 8종 `{emission,balance}_{dongri,emd,sig,sido}_2021_2023_wgs84.geojson`**(balance엔 removal 동반·정밀도 6·dongri ~209MB/파일=웹 타일화 권장). **emd(읍면동 5,066)=`EMD_CD=DR_CD[:8]` 롤업**(4스케일 diff 0.000). zip 635MB 추출 전수검증 PASS — 재검증 스크립트 `deliverables/_verify_{zip,gis}.py`(CRC·목록대조·GIS 실개방·전국합). 사용자 정정("최종논문 지도=energy production 모델·output=시계열")에 따라 **논문 Ridge 다운스케일**(`src/emission_model`: 인구·토지피복 7종·에너지·시가지 10피처, ctprvn 2018–19 증강 훈련) 기준. 예측단위 dongri_2024 18,816→시군구/시도 롤업. 연도피처=`lc_area_dongri_{y}`(L3 직접+urban=Σ{111,112,131,132,141,162,163} 역공학 corr 0.9975)+`Elec_{LI,EMD}` MWh; 인구 2019 고정·흡수 balance 'SUM' 연도상수·**캘리브레이션=연도별 공식 Σ17시도 직접총배출**(factor 0.926/0.904/0.767 보고) — 3건 모두 사용자 결정. **2019↔2024 법정동 크로스워크**(강원42→51·전북45→52·군위·부천, 99.6%) 필수(누락 시 sink 14Mt 손실). 2021 net 667,421·2022 650,050·2023 633,598 Gg; resid 0·3스케일 diff 0.000. ⚠공식 시군구 corr 0.36(전국총량만 보정·점원 과소)·CV R² 0.06±1.48·2023 사전Σ=lc edition 효과. GIS=GPKG(fine tCO2/sig·sido Gg, 연도 wide)+SHP(G21_T 등)+GeoJSON. 재현 `scripts/paper_model/{build,map,export}_paper_budget_*.py`(geo-ml3). 스냅샷 `results/paper_budget_v1.0_20261202_*`. 상세 `memory/decisions/2026-12-02_paper-model-ts-2021-2023.md` |
| `data/processed/budget/dongri_carbon_budget.csv` + `output/maps/dongri_*_2023.png` | **dongri(동리 18,810) 탄소수지 — ETS 앵커 라인. ⚠지위 변경(2026-12-02): 논문·시스템 전달 정본은 위 paper_budget — 본 라인은 연구 보조/비교용**. 현재 working=v0.2 (ETS 앵커 gross, 2026-06-24): net=ETS앵커 gross+흡수, +ets/ets_contrib/nonets 추적컬럼. 2023 net 631,716 Gg·gross 64.9% ETS·|Σdongri−budget|=0(mass-preserving). 재현 `scripts/budget/build_dongri_budget_and_map_ets.py`(geo-ml3), 스냅샷 `results/dongri_budget_v0.2_20260624_ets-anchor-gross/`. **v0.1(토지피복-only gross)은 `results/dongri_budget_v0.1_*` 보존**. ⚠비-ETS 잔차(35%)는 토지피복 가중(공간CV R²<0)·ETS>budget 34 시군구 scale<1 캡. ↓아래는 v0.1 원기록 ▼<br>**dongri_budget v0.1 (2026-06-23, baseline)**: net=다운스케일 gross+흡수. **gross**=9분류 토지피복(산림제외) Ridge→budget v0.1 gross **mass-preserving 캘리브레이션**(시군구 총량 정확보존, 모델은 내부분포=dasymetric; ⚠공간CV R²<0). **흡수**=연구실 `sum_grid_c`(municipal_gir dbf 시군구, tCO2, 연도상수) 산림면적 배분 2방식(M1 시군구보존/M2 전국균일). 컬럼 gross_cal·removal_m1/m2·net_m1/m2(tCO2). 2023 전국 net 631,716 Gg·순흡수 동리 3,044. 집계 |Σdongri−budget|=0. 재현 `scripts/budget/{allocate_forest_removal_to_dongri,build_gross_downscale,build_dongri_budget_and_map}.py`(geo-ml3). 스냅샷 `results/dongri_budget_v0.1_*`. ⚠gross 정밀화 NEXT(ETS 점원 앵커) |

⚠ ~~단위(천 톤 CO₂eq = Gg CO₂eq 추정)~~ → **단위 확정: Gg CO₂eq**(국가 인벤토리 헤더 "kt CO2-eq", 2026-06-23).
⚠ **지도 렌더 환경**: `geo-cbh` env의 matplotlib Agg(래스터) 백엔드가 네이티브 크래시(빈 figure savefig도 exit 127). 데이터 작업은 geo-cbh(`scripts/landcover/_env.sh`·`$GEOPY`) 정상이나 **지도 PNG 렌더는 `geo-ml3` env 사용**(`scripts/maps/_env_render.sh`·`$RENDERPY`, matplotlib PNG OK+geopandas 1.0.1). GIR 경계 invalid geometry(municipal 13개)는 렌더 전 `make_valid()` 필수.

## 원천 데이터 (`data/raw/`)

| 파일 | 용도 |
|---|---|
| `data/raw/regional_ghg_2025/regional_ghg_2025_NN_<region>.xlsx` | 17개 시도 원천 통계 (01 seoul ~ 17 jeju) + `regional_ghg_statistics_2025.zip` 번들 |
| `data/raw/national_inventory/national_ghg_inventory_1990_2023_ipcc2006.xlsx` | 국가 인벤토리 '06지침 — 지역 Σ 정합성 대조 기준 (validation §3) |
| `data/raw/national_inventory/national_ghg_inventory_1990_2023_ipcc1996.xlsx` | 국가 인벤토리 '96지침 — vintage 교차검증 |
| `data/raw/national_inventory/national_ghg_inventory_1990_2023_ipcc1996_2006.zip` | 위 두 인벤토리 원본 zip |
| `data/raw/others/ets_assoc/raw/ets_statement_ts_2015_2024.csv` | **K-ETS 명세서 시설별 배출 원천** (10,329행=시설×연도, 2015–2024). authority·entity·designation(사업장/업체)·industry·ghg_emissions(tCO2)·energy_use(TJ)·sector(2024)·sme. 주소·좌표 없음 |
| `data/raw/others/ets_assoc/processed/ets_facility_{master,emissions_ts,emissions_wide}.csv` | **ETS 시설 배출 DB (geocoded)**. master=1,636 canonical entity(명칭변형 dedup)+주소·lon/lat·GIR CTPRVN_CD/SIG_CD·품질. 재현 `scripts/preprocess/build_ets_facility_db.py`(Kakao+5179 sjoin). ⚠업체=본사근사·needs_review 42%. 스냅샷 `results/ets_facility_v0.1_*`. **master는 v0.4(2026-06-22)에서 +5 KSIC 컬럼·ETS_MasterList 좌표 갱신** |
| `data/raw/others/ets_assoc/processed/ets_statement_enriched_ts.csv` | **ETS 회사/업체 d 보강 정본 (v0.4, 2026-06-22)**. `ets_statement_ts_2015_2024.csv`(entity×year 10,329) + **좌표·주소·SIG_CD·CTPRVN_CD·업종코드(ksic_code/name/level/method/conf)**. 업종코드=KSIC 11차+공장-KSIC 매칭표 5-tier(entity 90%·tCO2 99.3%). 좌표=Kakao+ETS_MasterList override(현대제철→당진 등). ⚠join키=(entity,year,designation), 업체=HQ근사·needs_review, kakao_lowconf 22.4% tCO2 placement 불확실. 재현 `scripts/preprocess/enrich_ets_entity_db.py`. audit `validation/ets_ksic_resolution.csv`·`ets_enrich_report.txt`(tCO2-가중). 스냅샷 `results/ets_facility_v0.4_*` |
| `data/raw/others/factory_registry/factory_points_{2019,2021}.csv` | **공장등록현황 전국 (geocoded)**. 원천 `D:/emission/CarbonEmission/MyProject57/MyProject57.gdb` → `c{2019,2020,2021}_allFactory_XYTableToPoint`(2021=202,184 공장)에서 export. cols: Name(회사명)·Address(실주소)·Category+Category_Code(KSIC)·**제조시설면적**·Long/Lat. ⚠ **Long/Lat 부정확**(57% 좌표 중복; 원 ArcGIS 지오코딩 실패) → **SIG는 Address 파싱 사용**. ETS 다사업장 업체 site 매칭 소스 |
| `data/raw/others/ets_assoc/processed/ets_site_emissions_ts.csv` | **통합 ETS site-level 배출 정본 (v0.7, Phase A.2+, 2026-06-23)**. 17,112행 = entity×site×year, **site_type 5종 ∈ {factory(산업 공장 area/capacity), power(전환 발전소 EPSIS), district_energy(집단에너지 comen 시군구), facility_single(사업장 단일 실좌표), company_aggregate(본질적 분산·미발견 HQ근사)}** + location·SIG_CD·SIG_KOR_NM·CTPRVN_CD·lon·lat·tCO2_site·alloc_method. **SITE-RESOLVED = 전체 ETS의 88%(cum)·89%(2023)·90%(2024)**. 보존 max\|Σ−co\|=0.1 t. **지역 인벤토리·지도화 입력 정본(tCO2)**. 재현 `scripts/preprocess/build_ets_site_emissions.py`. report `validation/ets_site_coverage_report.txt`(coverage+irreducible 잔여). 스냅샷 `results/ets_facility_v0.7_*`. ⚠잔여 10%=한수원(원자력)·철도/항공 fleet·소매 다점포·분산 폐기물(단일 시군구 불가) |
| `data/raw/others/ets_assoc/processed/ets_factory_{sites,allocated_ts}.csv` | **ETS 다사업장 실주소 + 생산앵커 배분 (v0.5, 2026-06-22)**. `sites`=611사·1,581 실사업장(entity·site_name·address·SIG_CD·면적·match_conf·alloc_method). `allocated_ts`=entity×site×year tCO2_site(`=co tCO2×share`). HYBRID: heavy(철강·시멘트·정유)=capacity-anchor(현대제철 당진82% 등)·비-heavy=면적share. 보존 정확. ⚠면적≠CO2(비-heavy 잔존)·short-prefix over-match(low_conf)·**전환/발전 212 Mt 별도 EPSIS**. 재현 `scripts/preprocess/allocate_factory_emissions.py`. review `validation/ets_factory_match_review.csv`·report `_alloc_report.txt`. 스냅샷 `results/ets_facility_v0.5_*` |
| `data/raw/others/{공장KSIC매칭_설계_v2.xlsx, ksic_mapping.json, KSIC_11차_세세분류_전체.xlsx}` | **공장-KISC 매칭표**. `공장KSIC매칭_설계_v2.xlsx` 시트: 설계요약·공장_KSIC매칭(KSIC→고배출분야)·최종분류체계(6분류)·**ETS_MasterList(20개 명명 대형 site+시군구, "좌표 수동확정")**·전처리파이프라인. `ksic_mapping.json`=고배출 sector(steel/chem/cement/power)→KSIC 5자리 리스트. `KSIC_11차_세세분류_전체.xlsx`=1,205 세세분류(업종코드 5자리·업종명·다단계명). `classify_factories.py`=공장등록현황→LCE 6분류(⚠공장등록현황 raw 외부·부재) |
| `data/raw/others/ets_assoc/processed/{master_facilities,facility_emissions_production_ts}.csv` | **대형배출 72시설(발전54·철강·시멘트·화학)** 정밀좌표+생산. `geocode_powerplants.py`(발전소 elec_geocoded 재사용). 스냅샷 `results/ets_v0.2_*` |
| `data/raw/EPSIS/HOME_발전·판매_발전량_회사별_{2019..2024}.csv` + `data/processed/second/Elec_*` | EPSIS 회사별 발전량 + 지오코딩 발전소 포인트(`Elec_points-2019_2024.gpkg`, 54기) |

## 경계도 (GIS 정본, `data/raw/boundaries/`)

| 파일 | 용도 |
|---|---|
| `data/raw/boundaries/metro_gir_2024.shp` (+ .shx/.dbf/.prj/.sbn/.sbx/.shp.xml) | 광역 시도 경계 (17 features). 조인키 `CTPRVN_CD`. dbf에 탄소수지 속성 다수 보유 (GIR 공식 탄소데이터 보유 경계) |
| `data/raw/boundaries/municipal_gir_2024.shp` (+ 동반파일) | 기초 시군구 경계 (**229** features). 조인키 `SIG_CD`. dbf에 GIR 공식 탄소수지 속성(총배출·순배출·LULUCF·산림지 등) 보유 |
| `data/boundary2024/{CTPRVN,sig,emd,li}.shp` | 순수 지오메트리 경계 (속성=코드+명칭). CTPRVN 17 / **sig 252** / emd 5,066(읍면동) / li 15,161(리). 다운스케일 모델의 fine-unit 지도화·집계용 |
| `data/boundary2024/dongri_2024.shp` (+ .csv) | **동+리 최종 분할 (파생 정본, 18,816 features = 동 3,655 + 리 15,161)** — `scripts/build_dongri_boundary.py`가 boundary2024의 emd(동)+li(리)에서 생성. 리-부모 읍/면은 emd에서 제거(이중계산 방지, `utils.fine_partition`의 지오메트리 쌍둥이). **GIR 기준으로 정합** — 각 동리의 대표점을 `municipal_gir_2024`에 공간조인해 GIR 시군구(229)/시도(17)로 귀속(행정구→시 통합, 강원 51→42, 군위 대구→경북 등 vintage 자동 정합). 컬럼: `DR_CD`(10자리 법정동코드, 단위키)·`DR_KOR_NM`·`TYPE`(동/리)·`SIG_CD`+`SIG_KOR_NM`(GIR 기초)·`CTPRVN_CD`+`CTP_KOR_NM`(GIR 광역, metro에서 매핑)·`area_ha`(EPSG:5179 지오메트리)·`SIG_B24`(원 boundary2024 시군구코드, 추적용). 동리→시군구→시도 정합(18,816→229→17), 면적 median|diff| 0.00%/max 6.91% vs GIR 지오메트리 |

- **CRS 확정**: EPSG:5179 (Korea 2000 / Unified CS, UTM-K; TM lon₀ 127.5, scale 0.9996). `.prj`로 확인 완료 (boundary2024·dongri_2024 동일).
- **기준은 항상 GIR**: 시군구 vintage 충돌은 GIR로 정합한다. `boundary2024/sig`(252, 시→행정구 분할·강원=51·군위→대구) ≠ `municipal_gir_2024`(229, 시 통합·강원=42). `dongri_2024`는 공간조인으로 **GIR 229 체계에 직접 정합 완료**(크로스워크 불필요); 원 코드는 `SIG_B24`에 보존.
- ⚠ **GIR `area_ha` 속성 신뢰 불가(통합시)**: 예) 수원시 속성 3,335 ha vs 지오메트리 12,097 ha. 면적은 **지오메트리에서 계산**할 것(속성 area_ha 합 9,749,565 ≪ 지오메트리 합 10,008,096).
- ⚠ 구 ArcGIS `*.sr.lock`(stale)은 `.migration/stale_locks/`로 격리.

## 참조 문서

| 파일 | 용도 |
|---|---|
| `paper/references/mois_2024_local_admin_districts_population.pdf` | 1인당 정규화 인구·행정구역 코드 (methodology §2.7) |
| `paper/본문/carbon_budget_map_v0.3.hwp` | **논문 정본 초안** (v0.2는 직전본, 같은 폴더) |
| `paper/study_presentation.pptx` | 발표 자료 |

## 과거자료 (`archive/`, git-ignored, 재활용 가능)

| 위치 | 용도 |
|---|---|
| `archive/carbon_budget_paper/` (+ `.zip`) | 이전 분석 산출 — 방법·결과 참조 |
| `archive/output_emi_bal/` (+ `.zip`) | 배출+수지 산출물 (재활용 가능, 정합 확인 후) |
| `archive/carbon_balance.zip` | 탄소수지 산정 관련 과거 자료 |

## 코드·인프라

| 위치 | 용도 |
|---|---|
| `src/carbon_budget/` | **Python 패키지** — config(경로·CRS·단위·코드) / data(ingest) / accounting(순배출·정합) / eda / visualization(choropleth). 각 모듈은 대응 skill 참조 |
| `scripts/reorganize_workspace.py` | 워크스페이스 재편(영문화) 1회성 스크립트. 산출: `.migration/manifest.csv`·`undo_reorganize.py` |
| `scripts/landcover/{preprocess_landcover,preprocess_landcover_gpkg,preprocess_landcover_raster,fix_class_names,apply_landuse_reclass,validate_lc_years}.py`·`_env.sh` | 토지피복 세분류→행정단위 면적 전처리. `_env.sh`=geo-cbh conda 래퍼. `preprocess_landcover.py`=GDB 대표점조인(2022/23), `_gpkg.py`=52GB gpkg(2024), `_raster.py --decimate 5`=1m 래스터 5m처리(2020/21). `fix_class_names`→`apply_landuse_reclass`(2nd-stage). `build_dongri_boundary.py`(상위)=`dongri_2024` 빌드 |
| `scripts/preprocess/{geocode_kakao,geocode_powerplants,build_ets_facility_db}.py` | ETS 시설 지오코딩(Kakao Local API + GIR 5179 sjoin). `geocode_kakao`=공용 캐싱 지오코더. `geocode_powerplants`=72 대형배출시설. `build_ets_facility_db`=명세서 10,329행→1,636 entity DB. 캐시 `data/interim/kakao_*_cache.json`, KAKAO_API_KEY 필요 |
| `src/emission_model/` (utils.py·노트북 01–03) + `scripts/paper_model/{build,map,export}_paper_budget_*.py` | **논문 다운스케일 모델 + 2021–2023 시계열 확장 파이프라인 (2026-12-02)**. utils=피처정의·증강·그룹CV·fine_partition·calibrate. build=훈련+연도피처+크로스워크+캘리브레이션+net, map=지도 14종(공통구간·net p0.5–99.5 클리핑, ⚠캡션 ≈/U+2212 금지), export=GPKG/SHP/GeoJSON. 입력 `data/emission_model/`(cp949; balance_emd/li.xlsx 구조 `balance=emission_p−SUM`) |
| `scripts/budget/export_budget_gis.py` + `deliverables/` (gitignore) | **시스템 전달 GIS export·패키지**. export_budget_gis=v1.0(ETS 기준, superseded). `deliverables/carbon_map_system_v2.0_20261202/`(737MB+zip 387MB)=**현행 전달 정본**(논문 모델 시계열); v1.0_20261201=사용자 지시로 삭제(2026-12-02). ⚠deliverables는 local-only(gitignore) — 대용량 중복, push 금지 |
| `pyproject.toml`·`requirements.txt`·`Makefile`·`.gitignore`·`.gitattributes`(LFS) | 패키징·재현·GitHub 설정. ⚠ **`data/interim/*`는 전부 gitignore**(`.gitkeep`만 추적, 2026-06-24): 38GB 5m 래스터(`lc_src/`·`lc_raster_tmp/`)·kakao geocode 캐시·audit/pivot 스크래치는 **local-only**(재생성 가능, 비-LFS라 push 금지). `scripts/**/*.log`도 무시. 원격 `origin/gis`=github.com/mongbleu/carbonBalance |
| `.claude/agents/` | 7개 subagent (research-orchestrator 포함) |
| `.claude/skills/` | 6개 procedural skill |
| `.claude/rules/` | CLAUDE.md 분할 (이 파일들) |
| `.claude/commands/` · `.claude/hooks/` | 슬래시 명령 5종 · hooks 3종 |
| `memory/knowledge/` · `memory/decisions/` · `memory/sessions/` | declarative 지식 · 의사결정 로그 · 세션 로그 |
| `output/{figures,maps}/` · `paper/본문/` · `results/<version_tag>/{budget,accounting,eda,maps,validation}/` | 산출 그림·지도·원고 · 버전 스냅샷 |
| `TASKS.md` | 작업 task list (root) |
