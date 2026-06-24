# 2026-06-22 — 다사업장 업체 실주소 발견 + 생산앵커 tCO2 배분 (공장등록현황, v0.5)

## 목표 (사용자 /goal)
"tackle the multi site then validation until all the real sites' addresses are discovered. 먼저 site location
발견 계획을 보고할 것." → 다사업장 업체(706 ent=96% tCO2)의 **실제 사업장 주소 발견** + (사용자 선택) 회사 tCO2를
사업장에 **면적 배분**. 결정: ① 발견 소스 계획 선보고, ② area-weighted split, ③ 검증한 heavy emitter는
production-anchor(area proxy가 고로/fab에서 오배치 — 사용자 확인 후 hybrid).

## 데이터 발견 (사용자: "이미 폴더에 있음")
**`D:/emission/CarbonEmission/MyProject57/MyProject57.gdb`** → `c{2019,2020,2021}_allFactory_XYTableToPoint`
(공장등록현황 전국, **2021=202,184 공장**). 속성: Name(회사명)·Address(실주소)·Category+Category_Code(KSIC)·
**제조시설면적**·Long/Lat. → CSV export `data/raw/others/factory_registry/factory_points_{2019,2021}.csv`.
⚠ **Long/Lat 부정확**: 202k 중 114,833행(57%)이 좌표 중복(원 ArcGIS XYTableToPoint 지오코딩 실패→기본/중복점,
예 당진·울산 현대제철이 모두 광주 광산구 좌표). **Address가 신뢰 필드** → SIG는 주소 파싱으로.

## 방법 (`scripts/preprocess/allocate_factory_emissions.py`)
1. **매칭**: canon(ETS 회사명) vs 공장 Name, **KSIC 중분류(code[:2]) gate**(포스코 43 name-hit→9 steel만; 건설/ICT 제거)
   + **longest-ETS-canon-wins**(공장은 最특정 ETS사 귀속 — 케이씨씨[KCC]≠케이씨[KC] 분리). **611사→1,581 사업장**.
2. **SIG**: **주소 텍스트 파싱**(시도→GIR CTPRVN[강원42·전북45·제주50], 시군구명; 세종 단일·천안시서북구 concat 처리).
   1,577/1,581 해소. 공장 Long/Lat은 주소-SIG와 sjoin 일치 시만 사용(1,206), 불일치 375는 **시군구 centroid**.
3. **배분(HYBRID)**: 비-heavy 제조사=**면적 share**(`tCO2_site=tCO2_co×면적/Σ면적`). heavy(철강·시멘트·정유,
   ETS_MasterList)=**명시 capacity share/생산 시군구**(renorm): 포스코 포항0.50/광양0.50·**현대제철 당진0.82**/인천0.10/
   포항0.08·쌍용 동해0.62/영월0.38·단일클링커=1.0(레미콘 제외)·정유 complex=1.0. method=production_anchored/factory_area_share.
   **보존 정확**(max|Σsite−co|=0.0 tCO2).

## 결과 (검증된 heavy emitter, 2023)
포스코 광양36/포항36 Mt(50/50 ✓)·**현대제철 당진24 Mt(82%)**/인천3/포항2(고로 dominant ✓)·쌍용 동해6.7/영월4.1·
한일시멘트 단양 100%(레미콘 0). 2023 top 시군구: 포항39·광양38·당진27·여수14·울산남구12·단양10·서산10 Mt(중공업 입지 정합).
coverage: 611사·1,581 site, 매칭 업체 289/706, **배분 tCO2 2,639 M / 6,035 M(matched-entity의 43.7%)**.

## 한계 (정직)
- **면적 ≠ CO2**(고로·반도체 fab은 면적 대비 배출 큼) → heavy는 capacity-anchor로 회피, **비-heavy(삼성전자·SK
  하이닉스·디스플레이 등)는 area proxy 잔존**(documented). capacity share(50/50·82/10/8 등)=공개 능력 추정·flag.
- **짧은 사명 prefix(케이씨=KC ≤3자)**는 동일 prefix 소형공장 over-match 가능(KCC는 longest-canon 분리됨);
  low_conf review·배출 영향 작음.
- 공장 vintage=2021 고정(ETS 2015–24). 공장관리번호 부재→회사명 매칭. 미매칭 업체=master HQ근사 유지(본 산출 제외).
- **전환/발전(212 Mt)·폐기물·비제조 업체는 공장매칭 대상 아님** → 별도 EPSIS 발전소(Elec_points 54·배분 v0.3)·registry.

## 산출 (raw 보존)
`processed/ets_factory_sites.csv`(1,581 site)·`ets_factory_allocated_ts.csv`(11,588 entity×site×year)·
`validation/ets_factory_match_review.csv`·`ets_factory_alloc_report.txt`(tCO2-가중·LIMITS). raw export
`factory_registry/factory_points_{2019,2021}.csv`. 스냅샷 `results/ets_facility_v0.5_20260622_*`.
검증: adversarial 3-lens workflow(match+SIG·alloc·completeness). 빌드 중 4 bug 자체수정(SIG 위치오정렬·
좌표 데이터버그·area proxy 오배치·short-prefix over-match). **검증이 2 bug 추가 발견→수정**:
(1) **affiliate over-match**[HIGH] — prefix-containment가 케이씨→케이씨생명과학·에스엘→에스엘바이오닉스·녹십자→
녹십자홀딩스·포스코→포스코엠텍 등 별개법인 116 site(110 Mt) 오귀속 → **exact co_stem 매칭**(MARK로 법인명 추출,
prefix 폐기; 케이씨 0·에스엘 1·녹십자 3으로 정정). (2) **refinery 영한 명칭 갭**[HIGH/FAIL→fix] — ETS canon
(s-oil·에스케이에너지·지에스칼텍스) vs 등록부(에쓰-오일·SK에너지·GS칼텍스) 알파벳 불일치로 S-Oil 9.5·SK 7.1 Mt
누락·**GS칼텍스 8.5 Mt가 여수 아닌 인천중구 lube공장에 오배치** → **ALIAS 크로스워크**(s-oil↔에쓰오일·에스케이에너지
↔sk에너지·지에스칼텍스↔gs칼텍스)로 정정: 여수 15→**23 Mt**·S-Oil→울주·SK→울산남구·GS→여수. +세종 trailing-comma·
청원군→청주시 vintage·fallback 하드플래그. 재검증: 보존 정확·heavy 정합·affiliate 0·matched **635사·1,559 site·
2,798 Mt(46%)**. SOLID 확인(검증): 보존 machine-precision·cement(한일 단양1.0·레미콘0)·steel(포스코50/50·현대제철
82/10/8)·비-heavy area(삼성·SK하이닉스·LG 입지 정합).

## Phase A.2 — 통합 site-level 배출표 (v0.6, 완료)
`scripts/preprocess/build_ets_site_emissions.py` → `ets_site_emissions_ts.csv`(17,030행). 3 site_type 통합:
**factory**(산업, 11,584; 공장등록현황 area/capacity anchor) + **power**(전환, 402; EPSIS 발전량 share v0.3, 47 발전소
이미 SIG 부여) + **company_aggregate**(5,044; HQ근사·미발견 = 폐기물·수송·건물·집단에너지·한수원 등). 보존 max|Σ−co|=0.1 t
(v0.3 발전 반올림). **REAL-SITE coverage = 전체 ETS 배출의 80%**(cumulative 4,855/6,034 Mt; factory 2,799+power 2,056;
2023 461/576=80%·2024 443/550=81%), aggregate 20%(1,179 Mt). **2023 top 시군구(factory+power): 당진50.7·광양39.6·
포항39.4·여수25.5·울산남구21.9·태안21.0·보령19.6·영흥(옹진)18.0·하동11.9** — 실제 한국 산업 탄소지도. 스냅샷 v0.6.
⚠집단에너지(comen_Basic-2018_2024.csv 시군구별 가용) 미반영 = 다음. 한수원=화석발전소 無(원자력).

## Phase A.2+ — 잔여 발견 완료 (v0.7, 90%)
`build_ets_site_emissions.py` 확장 — 잔여 aggregate를 3분류로: **district_energy**(집단에너지 comen
`comen_address_review.csv` operator→GIR 시군구; 47사 298 Mt, 한국지역난방→고양·한화에너지→여수·GS파워→부천·
한화토탈에너지스→서산 등; multi-site=rep site flag) + **facility_single**(사업장 단일 filer 597사 77 Mt, master
Kakao 좌표=실사이트) + **company_aggregate**(본질적 분산). +factory **NCC 영한/rename ALIAS**(여천엔씨씨→여천ncc·
에스케이지오센트릭/종합화학→sk종합화학·포스코퓨처엠→포스코케미칼; +74 Mt, 639사·1,578 site).
**SITE-RESOLVED = cumulative 88%·2023 89%·2024 90%**(factory 2,873+power 2,056+district 301+facility 63 Mt),
aggregate 12→10%. 2023 top 시군구 당진50.9·포항39.8·광양39.7·여수32.0·울산남구23.8 Mt. 스냅샷 v0.7.
**잔여 ~10% = 본질적 미발견**(단일 실사이트 부재): 한수원(원자력 무연소)·한국철도공사/항공사(분산 fleet)·
롯데쇼핑/이마트/홈플러스(다점포 소매)·서울/부산시(분산 폐기물소각)·일부 IPP(포스코인터내셔널·SK E&S·GS E&R,
EPSIS/comen 미수록)·HD현대케미칼(대산 NCC, 등록부 JV명). → 단일 시군구 귀속 불가, aggregate 정직 유지.

## 남은 (선택)
- IPP(포스코인터내셔널·SK E&S·GS E&R) 발전소 수기 위치·분산 폐기물/소매 시군구 분할(데이터 추가 필요). short-prefix low_conf 수작업.
