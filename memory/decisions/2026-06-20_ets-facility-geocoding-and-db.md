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

## 한계 (정직 보고)
- **업체(company) 좌표 = 본사/등록지 근사** — 다(多)사업장 기업의 실제 배출지(공장·발전소)와 불일치
  (예 한국중부발전→제주, 삼성전자→관악). master/note·coord_source·needs_review에 명시. 발전소 54기는
  `master_facilities.csv`(POW)에 site-level 정밀좌표 별도 보유.
- 영문↔한글 음차(SIMPAC↔심팩) 명칭일치 0 → lowconf이나 시군구는 대개 정확.
- 주소 부재 데이터의 명칭 지오코딩은 본질적 불확실 → needs_review로 수작업검증 위임(은폐·임의보정 없음,
  methodology §2.8). KAKAO_API_KEY 환경변수, 캐시 `data/interim/kakao_*_cache.json`.
