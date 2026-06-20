# ETS 시설 배출 데이터베이스 (geocoded) — v0.1 (2026-06-20)

한국 K-ETS **명세서 배출량**(GIR, 2015–2024)의 시설별 배출 시계열에 **시설정보·주소·좌표**를 결합한
데이터베이스. 원천 `data/raw/others/ets_assoc/raw/ets_statement_ts_2015_2024.csv`(10,329행 = 시설×연도).
재현 `scripts/preprocess/build_ets_facility_db.py` (Kakao Local API + GIR 5179 sjoin).

## 파일

| 파일 | 단위 | 내용 |
|---|---|---|
| `ets_facility_master.csv` | 1,636 canonical entity | entity_id·entity·name_variants·designations(사업장/업체)·industry·sector·sme·authority·연도범위·ghg_latest + **address·lon·lat·CTPRVN_CD·SIG_CD·SIG_KOR_NM** + name_match·coord_source·needs_review·note |
| `ets_facility_emissions_ts.csv` | 10,329행 (시설×연도) | entity_id·entity_raw·designation·year·industry·sector·**ghg_emissions(tCO2)**·energy_use(TJ)·verifier·vintage·authority |
| `ets_facility_emissions_wide.csv` | 1,636 × 연도 | entity_id·entity·`ghg_2015`…`ghg_2024` (업체 우선) |
| `ets_facility_geocode_review.csv` | 683 flagged | 수작업 검증 대상(no_match·low name_match·시군구 불일치) |

## 핵심 처리
- **명칭변형 통합**: 2024 GIR export의 '주식회사 '→'주식회사' 공백제거로 분리된 entity를 `canon()`으로
  통합 → **2,015 raw → 1,636 canonical**(포스코 등 2015–2024 시계열 복원). `name_variants`에 원명 보존.
- **좌표**: 시설명 Kakao 키워드검색(주소 부재) → 명칭일치 점수 최고 후보 → WGS84(4326). EPSG:5179
  재투영 후 GIR `municipal_gir_2024` sjoin → 229 시군구/17 시도. **957 kakao·488 lowconf·191 no_match**.

## ⚠ 한계 (사용 전 필독)
- **업체(company) 좌표 = 본사/등록지 근사**. 다사업장 기업의 실제 배출지가 아님(예 한국중부발전→제주,
  삼성전자→관악). 발전소 54기 site-level 정밀좌표는 `data/raw/.../master_facilities.csv`(POW) 별도 보유.
- 영문↔한글 음차는 명칭일치 낮으나 시군구는 대개 정확. **needs_review(42%)는 수작업 검증 권장**.
- 좌표는 검증신호일 뿐, 임의 보정 없음(원인 미상은 미상 표기, methodology §2.8).
