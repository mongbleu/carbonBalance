# 결정 로그 — ETS site 배출 지도화 (Track B, 2026-06-23)

> 사용자 `recall the previous log and plan the next process` → Track B 선택(ETS site 지도화 통합).
> v0.7 site 배출표(tCO2)를 행정단위로 집계·GIR 경계 조인·choropleth 산출. 스냅샷 `results/ets_map_v0.1_20260623_ets-site-choropleth/`.

## 무엇을 했나
직전 세션의 `ets_site_emissions_ts.csv`(v0.7, entity×site×year, tCO2)를 **탄소수지지도 입력**으로 전환:
1. **행정단위 집계** (`scripts/maps/aggregate_ets_site_to_admin.py`):
   - (SIG_CD, year)·(CTPRVN_CD, year) 합산, **tCO2→Gg(÷1000)** 환산.
   - SIG_CD 결측 566행(company_aggregate 위치 미해소)=**UNASSIGNED 별도 집계·보고**(0 처리·재배분 안 함). 2023 8.29 Mt.
   - **보존 검산 정확**: 2022/2023/2024 raw == SIG+UNASSIGNED, |diff|=0.00 t.
   - 산출 `data/processed/ets_admin/ets_{sig,metro}_emissions_ts.csv`·`ets_unassigned_report.csv`.
2. **GIR 경계 조인 + choropleth** (`map_ets_site_choropleth.py`):
   - municipal_gir_2024(229)·metro_gir_2024(17). SIG_CD zero-pad str 정합.
   - **매칭 완전**: ETS-2023 193 SIG 전부 경계 매칭(orphan 0). 36 시군구=ETS 사업장 없음(대형 점원 부재, "데이터 없음"과 구분해 회색+범례).
   - sequential YlOrRd, 분위수 k=6, 한글 맑은고딕, 캡션(vintage·단위·ETS subset 한계).
3. **산업집중도(share)** (`ets_share_of_regional.py`·`map_ets_share.py`):
   - 분모=지역 **정본** 총배출(municipal/metro xlsx, Gg, 2023). 이름→SIG_CD 크로스워크(SIG_KOR_NM+CTPRVN_CD).
   - 크로스워크 정본 246→227 매칭(미매칭 19 = 대부분 "기타" 0행 + 부천시 4509 Gg + 군위군[대구↔경북 vintage]).
   - SIG share 191/193, METRO 17/17. **>100% 16 SIG**(포항 117.5% 등)=생산기반(사업장 위치)이 영토기반 인벤토리 초과 → 별색+해치, 캡션 명시, **보정 안 함**.

## 핵심 결정
- **단위 정합**: ETS tCO2 ÷1000 = Gg. 지역 정본도 Gg(종로구 2023=335.5 Gg). 동일 단위 산정.
- **ETS는 지역 총배출의 부분집합** — 대형 점원만. 같다고 단정 금지(보완 산업레이어). 모든 캡션 명시.
- **share>100% 정직 유지**: 생산기반↔영토기반 회계 경계 차이(전력 소비지 배분 등). fudge factor 금지(validation §3.2).
- **세종시 데이터 버그 정정**: upstream v0.7에서 14 entity·124행 `SIG_CD`↔`SIG_KOR_NM` swap+CTPRVN_CD NaN(코드 36110). 집계 단계에서 swap 복구·CTPRVN=SIG_CD[:2] 복원(은폐 안 함).

## 환경 이슈 (중요 — 재현용)
- ⚠ **`geo-cbh` conda env의 matplotlib Agg(래스터) 백엔드가 네이티브 크래시**(빈 figure savefig조차 exit 127). 데이터 작업(pandas/geopandas read·merge)은 정상, **렌더링만 불가**.
- → **지도 렌더는 `geo-ml3` env 사용**(matplotlib PNG OK + geopandas 1.0.1). 래퍼 `scripts/maps/_env_render.sh`(`$RENDERPY`). 데이터 전처리는 기존 `_env.sh`(`$GEOPY`, geo-cbh) 유지.
- ⚠ GIR 경계 13개(municipal)·일부(metro) **invalid geometry** → 렌더 전 `make_valid()` 필수(미적용 시 크래시).
- ⚠ Git Bash `/tmp`는 Windows python.exe가 못 봄 → 출력은 프로젝트 상대경로로.

## 2023 결과 (face validity)
- 절대 top SIG(Gg): 당진 51,032·포항 41,751·광양 40,371·여수 35,657·울산남구 27,989 — 기존 중공업/발전 허브 정합.
- 광역 집중도: 울산 85.1%·충남 71.2%(절대 최대 116,992 Gg)·전남 71.1%·경북 76.9% — 산업도 우세.

## 산출물
| 파일 | 내용 |
|---|---|
| `data/processed/ets_admin/ets_sig_emissions_ts.csv` | SIG_CD×year ETS 배출(tCO2·Gg·n_sites·n_entities), 195 SIG×10yr |
| `data/processed/ets_admin/ets_metro_emissions_ts.csv` | CTPRVN_CD×year, 17 시도×10yr |
| `data/processed/ets_admin/ets_unassigned_report.csv` | SIG_CD 결측(UNASSIGNED) year×site_type |
| `data/processed/ets_admin/ets_share_{sig,metro}_2023.csv` | ETS÷정본 총배출 비중 |
| `output/maps/ets_site_emissions_{sigungu,metro}_2023.png` | 절대 배출 choropleth |
| `output/maps/ets_share_of_total_{sigungu,metro}_2023.png` | 산업집중도 choropleth |
| 스냅샷 | `results/ets_map_v0.1_20260623_ets-site-choropleth/`(코드4+csv5+png4+MANIFEST) |

## 추가 (ets_map v0.2) — EMD·동리 집계 + site point.shp
사용자 요청 `emd, dongli 단위로도 집계 필요, site의 point.shp 파일도 필요`.
- **방법** (`scripts/maps/aggregate_ets_site_to_emd_dongri.py`): site lon/lat(WGS84)→포인트 GDF→5179→`dongri_2024`(18,816) **point-within-polygon sjoin**(within 실패 2건 nearest≤2km 보정)→DR_CD·EMD(=DR_CD[:8]+'00') 롤업.
- **좌표 가용**: 고유 site 2,175 중 **1,971 좌표보유**(factory·power·facility_single·company_aggregate 일부). **district_energy 399 전부 좌표無**(comen 시군구 단위) → EMD/DR UNASSIGNED.
- **sjoin 1,969/1,971**. ⚠factory 좌표 57% 부정확 우려 → **sjoin-SIG vs 주소기반 SIG_CD 일치율 99.6%** 검증 → 부정확은 거의 SIG 내부 jitter, EMD/DR 귀속 신뢰 가능(보고).
- **2023 보존 정확**(|diff|=0.00). EMD/DR UNASSIGNED 2023 = district_energy 35.6 + company_aggregate 7.0 + power 2.4(조인실패 2건) Mt.
- **산출**: `ets_emd_emissions_ts.csv`(848 읍면동×yr)·`ets_dongri_emissions_ts.csv`(1,029 동리×yr, TYPE 동/리)·`ets_emd_dongri_unassigned.csv`·**`ets_sites_point.shp`(1,971 포인트, EPSG:5179, +DR_CD·EMD_CD·t2022/23/24·alloc·SIG_sjoin)**. 스냅샷 `results/ets_map_v0.2_20260623_emd-dongri-and-points/`.
- EMD 2023 top(Gg): 광양 광영동 37,603·포항 청림동 36,020·당진 송악읍 29,840 — 산업 읍면동 정합.
- ⚠ EMD/DR choropleth는 미작성(18k 단위 밀도) — 필요 시 별도. point.shp encoding=utf-8(.cpg 동반).

## 잔여 / NEXT
- **기초 share 미매칭 2 SIG**(부천·군위) 크로스워크 보강 — Track A "ETS↔지역 인벤토리 연계"로 통합.
- **dbf 총배출(tonnes, SIG_CD키, 다른 vintage 692 Mt) vs 정본 xlsx(Gg, 942,000) 차이 규명** — 별도 reconcile(어느 쪽 정본·연도·경계).
- 시계열 지도(2015–2024)·1인당/면적당 정규화 지도(옵션).
- ⚠ ETS site map은 **산업 점원 보완 레이어** — 본 논문 핵심 탄소수지지도(총배출−흡수 순배출, 정본 기반)는 Track A 회계·검증 후 별도 산출.
