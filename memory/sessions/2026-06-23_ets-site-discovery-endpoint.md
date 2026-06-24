# 세션 endpoint — ETS 시설/사업장 실주소 발견 (2026-06-22~23)

> **RESUME 지점**. 재시작 후 이 파일 + `memory/decisions/2026-06-22_*` 2건 + changelog 상단 4행만 읽으면 이어서 진행 가능.
> 모든 작업 commit·push 완료(branch `gis`, HEAD `dd371ef`). git clean.

## 무엇을 했나 (이번 세션, v0.4 → v0.7)
ETS 명세서 `d`(`ets_statement_ts_2015_2024.csv`, 회사/업체 단위·주소좌표 無)를 **사업장(site) 단위 실주소·좌표·
업종코드**로 보강하고, 회사 tCO2를 실제 site에 배분. 사용자 2개 요청 thread:
1. `/carbon-preprocess` — d에 좌표·주소·업종코드(KSIC) 채우기 (공장-KSIC 매칭표+Kakao). → **v0.4**
2. `/goal` — 다사업장 발견→검증, all real sites 발견. → **v0.5(공장)·v0.6(통합)·v0.7(집단에너지+facility_single+NCC)**

## 현재 정본 산출 (definitive outputs)
| 파일 | 내용 |
|---|---|
| **`data/raw/others/ets_assoc/processed/ets_site_emissions_ts.csv`** | **★통합 site-level 배출 정본(v0.7)**. 17,112행 entity×site×year. site_type 5종(factory·power·district_energy·facility_single·company_aggregate)+SIG_CD·SIG_KOR_NM·CTPRVN_CD·lon·lat·tCO2_site·alloc_method. **SITE-RESOLVED 88%(cum)·89%(2023)·90%(2024)** |
| `ets_factory_{sites,allocated_ts}.csv` | 산업 639사→1,578 공장 site (공장등록현황) |
| `ets_facility_master.csv` | 1,636 entity + 업종코드(KSIC) + 좌표 (v0.4 보강) |
| `ets_statement_enriched_ts.csv` | d 전체 행 + 좌표·주소·KSIC |
| `validation/ets_site_coverage_report.txt` | coverage(tCO2-가중)+irreducible 잔여 breakdown |

재현 스크립트(conda `geo-cbh`, `source scripts/landcover/_env.sh; "$GEOPY" <script>`):
`enrich_ets_entity_db.py`(v0.4) → `allocate_factory_emissions.py`(v0.5) → `allocate_power_emissions.py`(v0.3, 기존) →
`build_ets_site_emissions.py`(v0.6/0.7 통합). 스냅샷 `results/ets_facility_v0.{4,5,6,7}_*`.

## 핵심 결정·발견 (재확인 불필요)
- **공장등록현황 = `D:/emission/.../MyProject57.gdb` c2021_allFactory** (202k 공장). 사용자 "이미 폴더에 있음".
- ⚠ **공장 Long/Lat 57% 중복좌표(부정확) → SIG는 Address 파싱**(GIR CTPRVN: 강원42·전북45·제주50).
- 매칭 = **exact co_stem + 영한 ALIAS + KSIC 중분류 gate**(prefix 폐기 — affiliate 오매칭 방지).
- 배분 HYBRID: heavy(철강·시멘트·정유)=명시 capacity share/생산 시군구(현대제철 당진82%·포스코 50/50); 비-heavy=면적.
- **adversarial 검증 workflow가 2 bug 발견·수정**: affiliate over-match(케이씨→케이씨생명과학)·refinery 영한갭(GS칼텍스→여수).
- 보존 정확(공장 0.0·통합 0.1 t[발전 반올림]).

## 잔여 (NEXT — 우선순위)
1. **(선택) 잔여 10% 분산배출**: 본질적 미발견 = 한수원(원자력)·철도/항공 fleet·소매 다점포(롯데/이마트)·분산 폐기물·
   일부 IPP(포스코인터내셔널·SK E&S·GS E&R, EPSIS/comen 미수록). → 단일 시군구 귀속 불가(데이터 추가 필요). aggregate 정직 유지.
2. **ETS site → 지역 인벤토리/지도화 연계**: `ets_site_emissions_ts.csv`(tCO2)를 SIG_CD로 지역통계(Gg)와 정합·지도화. ⚠단위 tCO2↔Gg.
3. (별건 TASKS) 단위 확정·Σ시도↔국가 인벤토리 정합·광역↔기초 reconcile·순배출 검산·토지피복 산림지→LULUCF.

## TASKS.md / changelog 동기화 상태
TASKS.md·changelog.md·references.md·data_sources.md·decisions 2건 모두 이번 세션 반영 완료.
