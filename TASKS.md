# TASKS — CarbonBalance

> 분석(src/data/output) + 논문(paper/) 병합 리포지토리. research-orchestrator 워크플로우 기준.

## Open

- [x] 2026-12-02 — **★시스템 전달 정본 교체: 논문 모델 시계열 2021–2023 (paper_budget v1.0) + 패키지 v2.0★**: 사용자 정정(최종논문 지도=energy production 모델·output=시계열) → `src/emission_model` Ridge로 dongri 18,816 연도별 산정(인구 2019 고정·캘리브레이션=연도별 공식 Σ17시도·흡수 balance 연도상수 — 3건 사용자 결정). **2019↔2024 법정동 크로스워크 신규**(강원42→51·전북45→52·군위·부천, 99.6%; 누락 시 sink 14Mt 손실 버그 수정). 2021 net 667,421·2022 650,050·2023 633,598 Gg·resid 0·3스케일 diff 0.000. 지도 14종+GPKG/SHP/GeoJSON. 패키지 `deliverables/carbon_map_system_v2.0_20261202/`(737MB+zip 387MB, **v1.0 ETS기준은 superseded·보존**). 스냅샷 `results/paper_budget_v1.0_20261202_*`. 커밋 36da316(**push 미실행**). (decision: `2026-12-02_paper-model-ts-2021-2023.md`)
- [ ] **paper_budget 후속 정밀화**: (a) 연도별 법정동 인구 확보 시 2019 고정 인구 교체 (b) 흡수 연도별화(balance 재산출 또는 lc 산림면적 연계) (c) 공식 시군구 corr 0.36 개선 — 대형 점원(제철·산단) 피처 추가 검토 (d) 2023 사전Σ 급증(879Mt)=lc vector edition 효과 정량 분해
- [x] 2026-12-02 — **v1.0 패키지 삭제**: `deliverables/carbon_map_system_v1.0_20261201{,.zip}` 사용자 지시로 삭제(superseded). ETS 앵커 산정 자체는 `results/dongri_budget_v0.2_*` 스냅샷·`data/processed/budget/`에 보존
- [x] 2026-12-02 — **읍면동(emd) 스케일 추가 + fine→dongri 명명 확정**: 사용자 요청("읍면동지도도 필요함"·"fine→dongli") — `EMD_CD=DR_CD[:8]` 롤업으로 emd 5,066 테이블·지도 7종·GPKG 레이어·SHP 추가(단위 tCO2), "fine" 토큰은 기존 체계(Landuse_Dongri 등)와 일치하는 **dongri**로 변경. 4스케일(dongri/emd/sig/sido) 전국합 diff 0.000·emd 조인 5,066/5,066. 지도 총 21종, zip 513MB 재생성. emd.shp 경계를 패키지 입력에 추가
- [x] 2026-12-02 — **출력 명명 통일(balance/emission+연도)**: 사용자 지시로 paper_budget 산출 전체 렌임 — budget/net→**balance**·gross→**emission**. 테이블 `balance_{fine,sig,sido}_2021_2023.csv`·지도 `{balance,emission}_{fine,sig}_<yr>.png`·GPKG `carbon_balance_2021_2023.gpkg`(레이어 balance_*)·SHP `balance_*_2021_2023.shp`(필드 E/B/RMV)·컬럼 emission_t/balance_t. 파이프라인 재실행으로 수치 불변 검증(667,421/650,050/633,598 Gg·diff 0.000)·패키지 v2.0 재조립+re-zip. ⚠스냅샷 `results/paper_budget_v1.0_*`은 구명칭 그대로(불변 원칙)
- [x] 2026-06-23 — **단위 확정 = Gg CO₂eq**(=kt=천 t): 국가 인벤토리(2006) 요약시트 헤더 "kt CO2-eq"로 확정. (budget v0.1)
- [ ] **노트북 ↔ 새 구조 정합**: `src/*.ipynb`가 repo root 기준 `data/...` 경로로 동작하는지 재실행 확인 (conda env)
- [ ] **분석 데이터 영문화(후속)**: `data/` 한글 파일명(광역2019_BLG 등) → 영문 + 노트북 참조 갱신 (별도 refactor pass)
- [ ] **Σ(17 시도) ↔ 국가 인벤토리 총량 대조 (Task #6 잔여)**: 국가 인벤토리 요약시트 정밀 파싱(연도 헤더 7행·상단 블록 별도) 후 Σ직접 vs 국가 영토총량 ±% (validation §3.1). 직접 Σ=674.6 Mt가 국가 스케일과 정합함은 확인.
- [x] 2026-06-23 — **광역↔기초 reconcile 완료**: Σ(기초)==광역 238 (시도×연도) × 3지표 |diff|≈0(max 6.9e-14%). 표 `results/budget_v0.1_*/validation/reconciliation_metro_vs_sigungu.csv`. (budget v0.1)
- [x] 2026-06-23 — **순배출 검산 + 정본 재계산**: 정본 순배출 컬럼이 산림지 정의와 7.9% 불일치(더 넓은 LULUCF) 발견 → 사용자 결정으로 **순배출=총배출(직접)−LULUC산림지 재계산**(항등식 정확). 배출=직접(영토기반). `data/processed/budget/`. (budget v0.1, decision: `2026-06-23_carbon-budget-territorial-forest.md`)
- [x] 2026-06-23 — **첫 탄소수지지도(budget v0.1)**: gross/removal/net × 광역/기초 + 면적당 net = 8종 choropleth(`output/maps/budget_*_2023.png`, net=diverging 0기준). 2023 Σ시도 net 633,582 Gg. 스냅샷 `results/budget_v0.1_*`
- [x] 2026-06-23 — **★최종 결과물★ dongri 탄소수지 다운스케일(dongri_budget v0.1)**: 18,810 동리 net=다운스케일 gross(9분류→budget mass-preserving)+흡수(sum_grid_c 산림면적 배분 M1/M2). 2023 net 631,716 Gg·순흡수 동리 3,044. 집계 |Σdongri−budget|=0. `data/processed/budget/dongri_carbon_budget.csv`·`output/maps/dongri_*_2023.png`·스냅샷 `results/dongri_budget_v0.1_*`. (decision: `2026-06-23_dongri-downscale-final-deliverable.md`)
- [x] 2026-06-24 — **dongri gross v0.2 ETS 앵커 + net 통합 + 스냅샷**: ETS 점원 앵커 하이브리드(`gross=ets_contrib+nonets·LC_share`, ETS≤budget 캡, mass-preserving) → net 재계산 `dongri_carbon_budget.csv` v0.2 갱신. 2023 net 631,716 Gg(총량 v0.1 동일)·|Σdongri−budget|=0·gross 64.9% ETS·v0.1 대비 r=0.496. 지도 3종·검증리포트·스냅샷 `results/dongri_budget_v0.2_20260624_ets-anchor-gross/`. (decision `2026-06-24_ets-anchor-gross-and-repo-hygiene.md`)
- [ ] **dongri gross 추가 정밀화 (잔여)**: ⚠비-ETS 잔차(gross 35%)는 여전히 토지피복 가중(공간CV R²<0). ETS_sig>budget_sig 34 시군구 scale<1 캡(초과분 절단)=생산↔영토 회계차 해석/대안 필요. 인구·에너지 dongri 피처·비선형 모델 옵션. net 지도 노름(symlog/분위수) 가독성
- [ ] **dongri 흡수 sum_grid_c vs budget LULUC산림지 차이(4.5%) 규명** + net 지도 노름(symlog/분위수) 가독성·시계열(2020–2024)·emd 집계 지도
- [x] 2026-06-24 — **git 초기화·원격 운영**: repo 활성(`.gitattributes` LFS), 원격 `origin/gis`=github.com/mongbleu/carbonBalance push 정상. ⚠ **`data/interim/*` 전부 gitignore**(`.gitkeep`만 추적): 38GB 5m 래스터·캐시·스크래치 local-only(비-LFS push 금지)+`scripts/**/*.log`. blanket `git add .` 시 38GB junk 스테이징 주의 — scoped commit 권장
- [ ] **versioning.py 도입**: §outputs 5.3 불변 스냅샷
- [ ] **토지피복 산림지 → LULUCF 흡수 연계**: 세분류 L1=300(산림지역) 면적 ↔ LULUCF 산림지 흡수 매핑테이블 + 인벤토리 교차검증 (methodology §2.3·§3.3). **이제 2020–2024 5개년 가용**
- [ ] **토지피복 연차변화 분해(2020–2024)**: 실제 변화 vs map edition/방법(5m raster↔vector) 구분(분류 전이 cross-tab; 방법-동일 비교는 1m vat 기준)
- [ ] **ETS 비(非)발전 company_aggregate 시설분해**: 발전부문은 발전량 배분 완료(v0.3). 잔여 — 제조(포스코·현대제철·삼성전자 등)·집단에너지/열병합 30사(33.6 Mt)는 시설분해 데이터 없음 → flag만. 명백 오매칭(현대제철→광양) 수작업 교정. 발전 연료별 EF 가중 정밀화(옵션)
- [x] 2026-06-21 — **발전부문 배출→발전소 발전량 배분(v0.3)**: 16사→47발전소·170.2 Mt(83%) 화석발전량 비례. 보존정확·전국합 549.9 Mt 불변. `ets_power_plant_emissions.csv`·crosswalk·`ets_facility_emissions_allocated.csv`. 스냅샷 v0.3. push. ⚠배출∝발전량 가정 flag
- [ ] **ETS 시설 DB geocode lowconf 검토(481)**: 영문↔한글 음차 등 name_match<0.6 수작업 확인. **이제 tCO2-가중 22.4%가 kakao_lowconf placement 불확실 → 배출 큰 행 우선 검토**
- [x] 2026-06-23 — **ETS site 배출 지도화(Track B, ets_map v0.1)**: v0.7 site표→(SIG/CTPRVN)×year 집계·tCO2→Gg, GIR 경계 조인(193 SIG 전부 매칭·orphan 0), choropleth 4종(절대 YlOrRd + 산업집중도 ETS÷정본총배출 Purples). >100% 16 SIG(포항)=생산↔영토 회계차 정직 유지. 세종 swap 버그 정정. ⚠렌더는 geo-ml3 env(geo-cbh Agg 크래시)·make_valid 필수. 산출 `data/processed/ets_admin/`·`output/maps/ets_*2023.png`·스냅샷 `results/ets_map_v0.1_*`. (decision: `2026-06-23_ets-site-choropleth-mapping.md`)
- [x] 2026-06-23 — **ETS site EMD·동리 집계 + point.shp(ets_map v0.2)**: site 좌표→`dongri_2024` sjoin→EMD(848)·동리(1,029) 집계 + `ets_sites_point.shp`(1,971 포인트 EPSG:5179). sjoin-SIG 99.6% 일치(factory 좌표부정확=SIG내부). district_energy 399 좌표無→UNASSIGNED. 스냅샷 `results/ets_map_v0.2_*`. ⚠EMD/DR choropleth는 필요 시 별도
- [ ] **ETS↔지역 인벤토리 reconcile (잔여)**: (a) 기초 share 미매칭 2 SIG(부천시 4509 Gg·군위군[대구↔경북 vintage]) 크로스워크 보강. (b) **dbf 총배출(tonnes·SIG_CD키·vintage 692 Mt) vs 정본 xlsx(Gg·942,000) 차이 규명**(연도·경계·정본 확정). (c) ETS site 시계열 지도(2015–2024)·1인당/면적당 정규화(옵션)
- [ ] **(선택) 잔여 10% 분산배출 정밀화**: IPP(포스코인터내셔널·SK E&S·GS E&R) 발전소 수기위치·소매체인(롯데/이마트) 점포별·municipal 폐기물 소각장별 분할 — 추가 데이터 필요. 한수원(원자력)·철도/항공 fleet은 본질적 분산(귀속 불가)
- [x] 2026-06-23 — **Phase A.2+: 전 site 발견 완료(v0.7, 90%)**: district_energy(집단에너지 comen 47사 298 Mt)+facility_single(사업장 597사 77 Mt)+factory NCC alias(여천NCC 등 +74 Mt). **SITE-RESOLVED 2024 90%·2023 89%**. 잔여 10%=본질적 미발견(한수원·철도/항공·소매 다점포). site_type 5종. 스냅샷 v0.7. (decision §Phase A.2+)
- [x] 2026-06-22 — **Phase A.2: 통합 ETS site-level 배출표(v0.6)**: factory+power+aggregate 통합(17,030행). REAL-SITE 80%. 스냅샷 v0.6
- [ ] **다사업장 잔여 정밀화**: short-prefix(KC 등) low_conf 수작업 검토 / 비-heavy 반도체(삼성전자·SK하이닉스·디스플레이) area→capacity 정밀화 옵션 / 석화 NCC 다단지(LG화학·여천NCC·금호석화) 추가 anchor / factory 2019 vs 2021 vintage 정합
- [x] 2026-06-22 — **다사업장 업체 실주소 발견 + 생산앵커 배분(v0.5)**: 공장등록현황(D:/emission gdb, 202k 공장)→611사·1,581 site. KSIC-gate+longest-canon 매칭, SIG=주소파싱(공장좌표 57% 부정확), HYBRID 배분(heavy=capacity anchor·비-heavy=면적). 현대제철 당진82%·포스코 50/50 정합·보존 정확. 배분 2,639 Mt(matched 43.7%). 스냅샷 v0.5. adversarial 3-lens 검증. (decision: `memory/decisions/2026-06-22_factory-multisite-discovery-allocation.md`)
- [x] 2026-06-22 — **ETS 회사/업체 d → 좌표·주소·업종코드(KSIC) 보강(v0.4)**: 5-tier KSIC resolver(KSIC 11차+공장-KSIC 매칭표)+Kakao 지오코딩+ETS_MasterList 13개사 site override(현대제철→당진 등). entity KSIC 90%·tCO2 99.3%·coords 98.0%. GHG 보존 정확. adversarial 4-lens 검증 pass_with_caveats. `ets_statement_enriched_ts.csv`·master+5컬럼·스냅샷 v0.4. (decision: `memory/decisions/2026-06-22_ets-entity-enrichment-coords-address-ksic.md`)

## Done

- [x] 2026-06-21 — **ETS 시설배출 시설-수준 분리 + 정확도 플래그(v0.2)**: 사업장=facility(1,198)·업체=company_aggregate(438, 507 Mt 시설미분해) flag. 이중계산 없음(2024 reconcile). 895/1,636 flagged·741 정확. `ets_facility_emissions.csv`·`ets_company_inspection.csv`. 스냅샷 `results/ets_facility_v0.2_*`. push origin/gis. (부정확행은 보정 않고 flag 유지)
- [x] 2026-06-21 — **토지피복 세분류 2020·2021·2024 전처리**: 2024=52GB gpkg 벡터(`_gpkg.py`, 커버리지 100%·IMG_DATE 2023); **2020/2021=1m 래스터(벡터삭제) → `_raster.py --decimate 5` 5m**(vat대비 −0.05%·4-scale 정합·커버리지 99.8–99.9%). first+second(9분류) 양단계. 스냅샷 `results/lc_v0.3_20260621_landcover-2020-2021-2024/`. (decision: `memory/decisions/2026-06-20_landcover-2020-2021-2024-raster-and-gpkg.md`)
- [x] 2026-06-21 — **ETS 시설 지오코딩 + DB**: (1) 대형 72시설(발전54·철강·시멘트·화학) 정밀좌표+`facility_emissions_production_ts.csv` 완성(303/304행). (2) 명세서 `ets_statement_ts_2015_2024.csv`(10,329행)→**1,636 canonical entity DB**(명칭 dedup·Kakao geocode·GIR sjoin). 스냅샷 `results/{ets_v0.2_*, ets_facility_v0.1_*}`. ⚠업체=본사근사·needs_review 42%. (decision: `memory/decisions/2026-06-20_ets-facility-geocoding-and-db.md`)
- [x] 2026-06-20 — **토지피복 세분류(2022·2023) → 전 행정단위 면적 전처리**: `dongri_2024` 빌드+대표점 공간조인→시도/시군구/읍면동/동리 분류별 면적(ha). 커버리지 100%, vintage 검증(2023=2022촬영). 산출 `data/processed/landcover/`, 스냅샷 `results/lc_v0.1_20260620_landcover-by-admin/`. 코드 `scripts/landcover/`. (decision: `memory/decisions/2026-06-20_landcover-preprocess-by-admin.md`)
- [x] 2026-06-04 — **병합**: carbonBalance + 탄소수지논문 → `E:\CarbonBalance` (349파일·2.98GB, copy→verify 0-mismatch). `scripts/migrate_merge.py`·`verify_merge.py`
- [x] 2026-06-04 — CRS 확정 EPSG:5179 (UTM-K) / municipal 229 features
- [x] 2026-06-02~04 — agent 팀(7) + GitHub 레이아웃 + 패키지 스캐폴딩
