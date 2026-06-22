# 2026-06-22 — ETS 회사/업체 d 보강: 좌표·주소·업종코드(KSIC) (v0.4)

## 목표 (사용자: /carbon-preprocess, ultracode)
`data/raw/others/ets_assoc/raw`의 회사/업체 데이터 `d`(`ets_statement_ts_2015_2024.csv`, 10,329행=entity×year,
1,636 canonical)에 각 사업장의 **좌표·주소·업종코드**를 채운다. **"공장-KISC 매칭표"(`공장KSIC매칭_설계_v2.xlsx`
+ `ksic_mapping.json`)와 Kakao API 활용.** 코드 `scripts/preprocess/enrich_ets_entity_db.py`.

## 핵심 제약 (착수 전 surface)
- 원천 `d`는 한글 **업종 NAME**(석유화학·철강·1차철강제조업…)·sector(6)·designation(사업장/업체)만 보유 —
  **주소·좌표·KSIC 코드 없음**.
- **공장등록현황(factory registration) raw가 본 머신에 부재** → 공장관리번호 site-match로 실주소/KSIC 부여 불가.
  → 업종코드는 **KSIC 11차 + 공장-KSIC 매칭표**에서, 좌표/주소는 **Kakao 명칭 지오코딩**에서 도출(정직 플래그).
- KAKAO_API_KEY 설정·캐시(`kakao_ets_facility_cache.json` 3,430건)·dapi.kakao.com 도달 가능(HTTP 400=응답) 확인.

## 방법
### 1) 업종코드(KSIC) 해소 — 5-tier resolver
KSIC 11차 세세분류(1,205, 업종코드 5자리)에서 **4단계 정규화 name index**(세세5>세4>소3>중2) 구축.
정규화: 공백·ㆍ·,·및·괄호 제거, lower. 라벨별 1회 해소(audit 표 `ets_ksic_resolution.csv`):
1. **ksic_name_exact** — 다단계 정규화 정확일치(finest first). 137/185 라벨.
2. **factory_ksic_sector** — 공장-KSIC 고배출 sector 매핑(철강→24·석유화학/정유→20·시멘트→23·발전→35,
   **중분류 proxy conf 0.6**). coarse 라벨 11종.
3. **ksic_name_fuzzy** — char-bigram Jaccard ≥0.62(finest first). 5종(시멘트석회플라스터→2331·일차전지→28201 등).
4. **sector_only_nonmfg** — 건물·산업·수송·전환·교통 등 비제조 sector 라벨 → blank(데이터없음).
5. **coarse_label_map** — 매핑가능 umbrella(폐기물38·반도체261·디스플레이262·제지17·자동차30·조선311·섬유13·
   음식료품10·통신61·기계29·목재16 등, **conf 0.5**). 진짜 모호(광업=05~08)는 blank 유지.
- entity 단위는 그 entity의 **모든 industry 라벨 중 finest** 선택(coarse label 공유 entity가 서로 달라질 수 있음 — 정상).
- 결과: 라벨 169/185, **entity 1,468/1,636(90%)·tCO2-가중 99.3%**. unmatched 2.

### 2) 좌표·주소 — Kakao + GIR sjoin + ETS_MasterList override
- 기존 `ets_facility_master.csv`의 Kakao 좌표(1,445/1,636) 재사용 + 결측 191 재시도(0 신규=명칭 no_match).
  WGS84→EPSG:5179→`municipal_gir_2024` sjoin→SIG_CD(5자리)/CTPRVN_CD.
- **ETS_MasterList override (검증에서 발견한 핵심 개선)**: `공장KSIC매칭_설계_v2.xlsx` sheet3의 **20개 명명
  대형 site + 시군구**("좌표 수동확정" 지시)를 미사용했었음 → 13개사 적용. site명 Kakao 키워드 지오코딩 →
  sjoin이 authoritative 시군구와 일치하면 정밀점, 불일치/모호(울산 남구)면 **해당 시군구 centroid** + 직접 SIG.
  다사업장(포스코·현대제철·쌍용)은 **dominant site**(포항/당진/동해)에 귀속·`Y:masterlist_primary_site` flag.
  **수정 효과**: 현대제철 광양→**당진(44270)**, 한일시멘트 서초→**단양**, 한라시멘트 제주→**강릉**,
  GS칼텍스 남구→**여수**, HD현대오일뱅크 동구→**서산**, SK에너지 노원→**울산 남구**, S-Oil→**울주군** 등.
  coord_source=`masterlist_kakao`(13)/`masterlist_centroid`(2).
- **needs_review 정합**: 모든 designation=업체(회사총량=다사업장 HQ근사)는 name_match 무관하게 `Y:업체_HQ_approx`
  (검증 지적: 한국중부발전→제주가 name_match=1.0이라 flag 누락됐던 문제). MasterList 확정 site는 예외.

## 산출 (raw 보존·processed 별도)
- `processed/ets_facility_master.csv` — +5 KSIC 컬럼(ksic_code/name/level/method/conf) + MasterList 좌표 갱신.
- `processed/ets_statement_enriched_ts.csv` — **d 채움**: entity×year 10,329행에 좌표·주소·SIG_CD·CTPRVN_CD·업종코드.
- `validation/ets_ksic_resolution.csv`(185 라벨 audit)·`ets_enrich_report.txt`(count+**tCO2-가중** coverage).
- 스냅샷 `results/ets_facility_v0.4_20260622_entity-enrichment-coords-address-ksic/`(+MANIFEST.sha256).

## 검증 (adversarial workflow, 4 lens + synthesis, 5 agents)
verdict **pass_with_caveats**. 독립 재확인: GHG 보존 0/10,329 불일치(sum 6,062,106,833 정확)·sjoin 0/1,436 불일치·
KSIC 0/185 코드 부재·zero-fill 0·leading-zero 보존. **발견→수정 반영**: (a) ETS_MasterList 미사용[HIGH]→override 구현,
(b) 보고서 emission-weighted 부재[HIGH]→추가, (c) 업체 needs_review 누락[MED]→전체 업체 flag, (d) 매핑가능 umbrella
unmatched[MED]→coarse_label_map. **문서화(미수정)**: 공장등록현황 부재→업체 95.7% tCO2 HQ근사 한계; 포스코퓨처엠=
원자료 라벨오류 승계(2331); (entity,year) 중복 826행→join키 (entity,year,designation).

## 한계 (정직)
- 업체(tCO2 95.7%) 다사업장은 MasterList 13개사 외 long tail이 HQ/명칭 근사 — kakao_lowconf 22.4% tCO2 placement 불확실.
  지도화 시 **저신뢰 placement layer 분리**(보고서 명시). 결측은 데이터없음(0-fill 금지).
- 업종코드는 명칭 기반(공장관리번호 site-match 아님); factory_ksic_sector/coarse_label_map은 중분류 proxy(conf 0.6/0.5).
- 개선여지: 공장등록현황 확보 시 site 실주소·공장관리번호 매칭; 석화 NCC(LG화학·여천NCC·금호석화 등) 다단지 분해.
