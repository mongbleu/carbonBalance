# 2026-06-20 — ETS 시설 지오코딩 + 시설 배출 데이터베이스 (좌표 부여)

## 목표
사용자 요청 2건:
1. **발전소 long-lon 부여 + `facility_emissions_production_*.csv` 완성** (72개 ETS 대형배출 시설).
2. `data/raw/others/ets_assoc/raw`에 업로드한 **시설별 배출(K-ETS 명세서) → 시설정보·주소·좌표 DB 생성**.

## 1. 발전소(+철강/시멘트/화학) 지오코딩 — `geocode_powerplants.py`
- `master_facilities.csv`(72: STEEL5·CEM8·CHEM5·**POW54**)의 lon/lat가 비었거나(seed) 부정확.
- **POW 54**: 기존 `output/handoff/elec_geocoded.csv`(EPSIS 발전소 Kakao 지오코딩, 주소기반)를 **재사용**
  — 신규 키워드검색은 "XX복합화력"이 Kakao에 미등록이라 0건(복합화력 다수 실패)이나, elec_geocoded는
  다른 질의로 정확좌표 확보済. 39 kakao + 15 seed(잔존).
- **STEEL/CEM/CHEM 18**: Kakao 키워드 top-N + 시설키워드 매칭으로 신규 지오코딩(포스코 포항제철소 등 성공).
- 최종 좌표 → **GIR `municipal_gir_2024` 5179 sjoin → SIG_CD/CTPRVN_CD**(EPSIS 시군구가 틀린 경우 교정:
  예 고성 통영시→고성군). 결과 **55 kakao·15 seed·2 unresolved**, 65/70 시군구 매칭.
- `facility_emissions_production_ts.csv` **완성**: lon/lat/CTPRVN_CD/SIG_CD/coord_source/needs_review 추가
  (303/304행 좌표). **needs_review 25건**(seed/unresolved, 시군구 GIR≠EPSIS, >20km) 정직 플래그.
- ⚠ git HEAD 304행(POW+비POW)을 results 스냅샷(283행 POW-only)으로 잘못 복원→`git checkout HEAD`로 회복.
- 스냅샷 `results/ets_v0.2_20260620_powerplant-geocoded/`.

## 2. ETS 시설 배출 DB — `build_ets_facility_db.py`
- 원천 `ets_statement_ts_2015_2024.csv`(10,329행 = 시설×연도, 2,015 raw entity). 컬럼: authority·entity·
  year·designation(**사업장 site/업체 company**)·industry(185)·ghg_emissions(tCO2)·energy_use(TJ)·verifier·
  sector(2024만)·sme. **주소·좌표 없음** → 시설명 기반 지오코딩 필요.
- **명칭변형 dedup (중요)**: 2024 GIR export가 '주식회사 ' 뒤 공백 제거(`주식회사 포스코`→`주식회사포스코`)
  → 2015–23 vs 2024가 별 entity로 분리(357 canon그룹·732 raw 영향, 시계열 분절). `canon()`(주식회사/(주)/
  공백/대소문자 정규화)로 **2,015→1,636 canonical entity** 통합(포스코·현대제철·삼성전자 등 10년 연속 복원).
- **지오코딩**: entity명 Kakao 키워드 top-15 + 명칭일치 점수(양방향 substring·접미사 본사/공장 제거) 최고점
  선택. **957 kakao·488 lowconf·191 no_match**(1,445/1,636 좌표). GIR sjoin 1,436/1,445 시군구. sector는
  2024 industry→sector로 과거연도 backfill.
- **산출**(`data/raw/others/ets_assoc/processed/`): `ets_facility_master.csv`(1,636: 정보+주소+lon/lat+GIR코드+
  품질), `ets_facility_emissions_ts.csv`(10,329 long), `ets_facility_emissions_wide.csv`(entity×연도 ghg,
  업체우선), `validation/ets_facility_geocode_review.csv`(683 flagged, 42%). 스냅샷 `results/ets_facility_v0.1_*`.

## 3. 시설-수준 분리 + 정확도 플래그 (`separate_facility_emissions.py`, v0.2)
사용자 요청: "시설 수준으로 최대한 분리·전 기업 점검·부정확한 행은 flag 유지(임의 보정 말 것)".
- **데이터 실태**: designation별 — 사업장(site)=facility-level(933 entity, 14 Mt), **업체(company)=회사총량·시설
  미분해(438 entity, 507 Mt=전국 90%)**, both 269. 즉 **대형배출 90%는 명세서에 시설분해가 없어** 이 데이터만으로
  시설분리 불가(포스코·5대 발전사·현대제철·삼성전자 등 다사업장).
- **분리 정책(데이터 한계 내 최대)**: 사업장 행=facility로 유지; 업체 행=company_aggregate로 유지하되
  **시설 미해소로 flag**. (entity,연도)에 사업장 있으면 중복 업체총량 제거(이중계산 방지) — 2024 reconcile
  Σaggregate 523.1 Mt=raw 업체Σ 정확일치, facility 26.7 Mt(사업장) 추가, 누락·중복 없음.
- **플래그(임의보정 없음)**: `company_aggregate`(업체 총량, 좌표=본사 근사·시설 아님) / `low_geocode_conf`
  (name_match<0.6 or lowconf, 488) / `no_coord`(191) / `no_시군구`(9). **895/1,636(55%) flagged, 741 정확(blank)**.
  ⚠일부 업체 좌표는 명백 오매칭(현대제철→광양=실은 포스코 위치, 한국중부발전→제주) — flag로 표시(수작업 검토 위임).
- **산출**: `ets_facility_emissions.csv`(per entity-year: level+flag, 이중계산 없음), `ets_company_inspection.csv`
  (1,636 기업, 배출순 정렬, 상위 company_aggregate=수작업 분해 대상), enriched `ets_facility_master.csv`
  (+level/flag/accurate). 스냅샷 `results/ets_facility_v0.2_20260621_facility-separation/`.
## 4. 발전부문 배출 → 발전소 발전량 비례 배분 (`allocate_power_emissions.py`, v0.3)
사용자 지시: "발전부문 업체배출을 POW 발전소에 발전량으로 배분. **이 결정을 정확히 기록**할 것."

**산식(정본)**: 발전사 c·연도 y의 ETS 업체배출 E[c,y]를 소속 발전소 p의 **화석 발전량** G[p,y] 비례로 배분
> `Emission[p,y] = E[c,y] · G[p,y] / Σ_{p∈c} G[p,y]`

- **발전량 기준 = 화석발전량만**(`Elec_points.production_fossil_mwh`, EPSIS). 원자력·수력·신재생 발전량은
  연소 CO₂ 미발생 → 배분 제외(배제 안 하면 무배출 설비에 배출 귀속). 양수·비발전 토큰은 상류에서 제외済.
- **업체→발전소 매핑**(crosswalk 산출 `ets_power_allocation_crosswalk.csv`):
  · **공공 5사+KEPCO**: ETS사명↔EPSIS사명 **정확 operator match**(5 GenCo=31기). 명세 plant set=EPSIS.
  · **민자(EPSIS '타사 Others')**: **명칭 crosswalk**(스크립트 명시). 단일발전소사=업체배출 100%, 다발전소사=
    발전량 분할. 불확실 매핑 2건(평택에너지앤파워→오성복합·포천민자발전→포천천연복합)은 `name_match(verify)` 플래그.
- **연도**: EPSIS 발전량 2019–2024. ETS 2015–2018은 발전량 없음 → **최근가용연도(2019) share를 proxy**로
  사용·`gen_share_proxy_pre2019` 플래그.
- **보존(검증)**: share 합=1 → Σ_p Emission[p,y] = E[c,y] **정확 보존**(전사 company-year **max|Σ−E|=0.1 t**).
  통합표 `ets_facility_emissions_allocated.csv` 2024 전국합 **549.9 Mt 불변**(생성·손실 없음).
- **결과**: **16사 → 47 발전소, 170.2 Mt(발전부문 203.8 Mt의 83%) 배분**. 상위 태안19.3·당진18.7·영흥18.2·
  하동10.8·보령9.9 Mt(전국 최대 석탄화력에 정확 집중). **미배분 30사·33.6 Mt**(집단에너지·열병합·한수원·
  한국가스공사·한국전력공사[norm 미스]·GS파워 등 — POW에 화석발전소 없음) → company_aggregate `power_unallocated` 유지.

**가정·한계(은폐 없이 플래그)**: ⚠ **배출 ∝ 화석발전량**은 사내 발전소 간 **균일 배출원단위(tCO₂/MWh) 가정** —
연료믹스 미보정(석탄≈LNG의 2× 원단위)이라 석탄+LNG 혼합사는 LNG에 과배분·석탄에 과소배분. 정밀화는 연료별
EF 가중(`Σ G[p,fuel]·EF[fuel]`, EPSIS fuel_type 가용) 가능하나 EF 가정 추가 — 옵션으로 남김. 각 배분행
`alloc=fossil_gen_share` 플래그. 발전소 좌표는 Elec_points/POW(일부 geocode 오류, 예 고성→통영시) — 기존 review 참조.
산출 `ets_power_plant_emissions.csv`·`ets_power_allocation_crosswalk.csv`·`ets_facility_emissions_allocated.csv`,
스냅샷 `results/ets_facility_v0.3_20260621_power-generation-allocation/`.

## 한계 (정직 보고)
- **업체(company) 좌표 = 본사/등록지 근사** — 다(多)사업장 기업의 실제 배출지(공장·발전소)와 불일치
  (예 한국중부발전→제주, 삼성전자→관악). master/note·coord_source·needs_review에 명시. 발전소 54기는
  `master_facilities.csv`(POW)에 site-level 정밀좌표 별도 보유.
- 영문↔한글 음차(SIMPAC↔심팩) 명칭일치 0 → lowconf이나 시군구는 대개 정확.
- 주소 부재 데이터의 명칭 지오코딩은 본질적 불확실 → needs_review로 수작업검증 위임(은폐·임의보정 없음,
  methodology §2.8). KAKAO_API_KEY 환경변수, 캐시 `data/interim/kakao_*_cache.json`.
