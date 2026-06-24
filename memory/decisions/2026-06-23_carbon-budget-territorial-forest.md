# 결정 로그 — 탄소수지 정본 재계산 + 첫 탄소수지지도 (Track A, 2026-06-23)

> 사용자 `Go`(Track A 진행 승인) → 핵심 회계·검증 체인 + 탄소수지지도 골격.
> 스냅샷 `results/budget_v0.1_20260623_territorial-forest/`.

## 검증 결과 (정본 회계)
- ✅ **단위 확정 = Gg CO₂eq** (=kt=천 t). 국가 인벤토리(2006) 요약시트 헤더 "kt CO2-eq"로 확정. (TASKS 단위확정 종결)
- ✅ **광역↔기초 reconcile**: Σ(기초)==광역, **238 (시도×연도) × 총배출/순배출/흡수 전부 |diff|≈0**(max 6.9e-14%). 정본 스케일 정합 완벽. 표 `validation/reconciliation_metro_vs_sigungu.csv`.
- ⚠ **순배출 정의 불일치 발견**: 정본 `순배출량` 컬럼 ≠ `총배출−LULUC산림지`. 정본 순배출은 **더 넓은 LULUCF 흡수**를 뺀 값(gap median 7.9% of 총배출, 산림흡수의 ~1.59배, corr 0.95).
- ⚠ **직접/간접 구조**: 정본 `연료 구분`=직접/간접(에너지 연료 아님). 2023 Σ시도 **직접 674,624 Gg(≈국가 영토총량)** + 간접(전력 Scope2) 267,375 = 합 941,999. 직접만 국가 정합.
- ⏸ **Σ시도↔국가 총량 정확 대조(Task #6)**: 국가 인벤토리 요약시트 레이아웃 복잡(연도 헤더 7행, 상단 블록 별도) → 정밀 파싱 보류. 직접 Σ=674.6 Mt가 국가 영토총량 스케일과 정합함은 확인.

## 사용자 결정 (2건, §3.1/§3.2 게이트)
1. **순배출 = 총배출 − 흡수(LULUCF 산림지)로 재계산** (정본 순배출량 컬럼 미사용). → **프로젝트 정의 고수** → CLAUDE.md §2.1 변경 불필요. 정본 컬럼과 ~7.9% 차이는 논문 한계점에 명시.
2. **배출 기준 = 직접(territorial)만** — IPCC 영토기반, 국가 인벤토리 정합. 간접(전력 소비배분)은 제외.

## 산정 (build_carbon_budget.py)
- `gross_terr_Gg` = 총배출량 직접.  `removal_forest_Gg` = LULUC-산림지(직접에 전량, 간접=0).  `net_terr_Gg` = gross + removal(음수).
- **항등식 구성상 정확**(max|resid|=0).
- 이름→코드 크로스워크: 광역 17/17(CTP2NAME). 기초 **229/229**(세종시→36110·대구 군위군→경북 47720 alias; 17 "기타"=2023 gross 0, 정당 제외). 미매칭 잔여 0.43%(대부분 0).
- **2023 Σ시도: gross 674,624 / removal −41,042 / net 633,582 Gg**. net<0 시도 없음.
- top net 2023(Gg): 충남 137,352 · 전남 87,236 · 경기 84,424 · 강원 51,470(흡수 최대 −10,317).
- 산출 `data/processed/budget/budget_{metro,municipal}_ts.csv`(+`_unmatched.csv`), 1990… 실제 **2010–2023**(14yr).

## 탄소수지지도 (map_carbon_budget.py, geo-ml3 렌더)
8종 PNG(300dpi, `output/maps/budget_*_2023.png`):
- 총배출(gross)·산림흡수(removal) × 광역/기초 = sequential(YlOrRd / Greens, |흡수|).
- 순배출(net) × 광역/기초 = **diverging RdBu_r 0기준**(흡수우세 파랑/배출우세 빨강).
- **면적당 순배출**(net/km²) × 광역/기초 = 규모효과 분리(outputs §4.2 "면적당" 충족).
- 기초 순배출: 강원 산간·농촌 흡수우세(파랑), 당진·포항·광양·여수 배출우세(빨강).

## 환경/이슈
- ⚠ 지도 렌더는 **geo-ml3**(geo-cbh matplotlib Agg 크래시). 경계 `make_valid()`. (ets_map 결정과 동일)
- ⚠ U+2212(−) 글자는 Malgun Gothic 미지원(□) → 제목/캡션 ASCII '-' 사용.
- geo-cbh에서 pandas `.corr()` 등 일부 native 연산도 크래시 → 분석은 pivot CSV로 export 후 geo-ml3에서.

## 잔여 / NEXT
- **Task #6 국가총량 정확 대조**: 인벤토리 요약시트 정밀 파싱(inventory-data-curator) → Σ직접 vs 국가 영토총량 ±% (validation §3.1).
- **1인당 정규화 지도**: MOIS 인구 PDF 파싱 필요(현재 면적당만 제공).
- **시계열(2010–2023)**: 추세·증감률·급변 구간(§2.9).
- 정본 순배출량(전체 LULUCF) vs 본 재계산(산림지) 차이를 robustness 비교로 논문에 수록(§5.2).
- ETS site map(보완 산업레이어)과 본 탄소수지지도(영토기반 정본) 관계 논문에 기술.
