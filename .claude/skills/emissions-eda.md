---
name: emissions-eda
description: Reusable EDA pipeline for the carbon-budget data — descriptive stats, time-series trends (1990–2023), regional cross-section distributions, missingness, outliers, per-capita/per-area normalization, and Pearson+Spearman correlation. Produces diagnostic tables + Korean-font figures for the paper's analysis section. Use before accounting reconciliation or mapping.
---

# 배출·수지 EDA — 절차 백본

> eda-statistical-analyzer agent의 procedural skill. 시계열 + 횡단면 진단. 결과물은 data-heavy — DataFrame·figure 반환, 문서 조립은 `korean-docx-pdf` 스킬.

## 0. 언제 호출하는가

표준 워크플로우(`①수집 → ②회계 → ③EDA → ④지도화 → ⑤회귀`)의 **③EDA**. ④지도화에서 이상(공백·급변)이 보이면 본 단계로 회귀.

산출은 매번 `versioning.py snapshot`으로 버전 보존(§outputs 5.3).

## 1. 진입점 — 로드 & pivot

```python
import pandas as pd
df = pd.read_excel("data/processed/metro_emissions_removals_net_by_fuel.xlsx")
# long → 분석용 wide
piv = df.pivot_table(index=['시도','연도'], columns='지표', values='값', aggfunc='sum').reset_index()
```

단위 확인 필수(methodology §2.5).

## 2. 결측·커버리지

```python
miss = df.pivot_table(index='시도', columns='연도', values='값', aggfunc='count')  # 연도공백 map
```

- 결측 연도·미수집 부문·미매칭 시군구 명시. **임의 내삽 금지**(methodology §2.8).

## 3. 시계열 추세 (1990–2023)

```python
for ind in ['총배출량','순배출량','흡수']:
    sub = piv.pivot(index='연도', columns='시도', values=ind)
    sub.plot()   # 시도별 라인
nat = piv.groupby('연도')[['총배출량','순배출량','흡수']].sum()   # 전국 합계
yoy = nat.pct_change()*100   # 증감률
```

- 급변 구간(level shift)은 **지침 vintage 전환 vs 실제 변화** 구분 권고.

## 4. 횡단면 분포 — 절대 vs 정규화

| 정규화 | 식 | 출처 |
|---|---|---|
| 절대 | 값 | — |
| 1인당 | 값 ÷ 인구 | MOIS 2024 현황 |
| 면적당 | 값 ÷ 면적(ha) | shapefile `area_ha` |

- 박스플롯·순위 bar (각 정규화별). 절대값은 인구·면적 큰 지역 dominate → 정규화 병행 필수.

## 5. 상관 — Pearson + Spearman 병행

```python
from scipy.stats import pearsonr, spearmanr
# 부문 간·배출↔흡수, 연도 고정 횡단면
p = piv_year.corr(method='pearson'); s = piv_year.corr(method='spearman')
nonlin = (p - s).abs() >= 0.15   # 비선형성 flag (methodology §2.9)
```

## 6. 이상치

```python
# IQR per (시도) 시계열 또는 per (연도) 횡단면
q1,q3 = s.quantile(.25), s.quantile(.75); iqr=q3-q1
outliers = (s < q1-1.5*iqr) | (s > q3+1.5*iqr)
```

- 데이터 오류 vs 실제 현상 구분 권고.

## 7. 시각화 — Korean-font aware

```python
import matplotlib.pyplot as plt
plt.rcParams['font.family']='Malgun Gothic'; plt.rcParams['axes.unicode_minus']=False  # 순배출 음수 주의
fig.savefig("results/<tag>/eda/figures/...png", dpi=300, bbox_inches='tight')
```

- 발산형(순배출)·sequential(절대) 팔레트 구분. 색맹 친화(viridis, RdBu_r).

## 8. 최소 EDA 체크리스트 (any dataset)

1. `_eda_statistics.xlsx` (null·skew·min/max/mean/median, 연도별·시도별)
2. 연도×시도 missingness map
3. 시계열 추세 그림 (시도별 + 전국) + 증감률
4. 분포·순위 그림 (절대·1인당·면적당)
5. `_correlation_analysis.xlsx` (pearson·spearman·diff_flags)
6. 이상치·급변 구간 표
7. `interpretation_notes.md` — 패턴 중심, 결론 아닌 신호

## 9. 출력물 보고 원칙

- 결론보다 **패턴**. 의사결정은 carbon-accounting-designer/사용자로 위임.
- 모든 임계값·결측률·단위·정규화 기준 명시(재현성). 한국어 해석 노트는 `korean-docx-pdf`로 변환.

## 참조
- `rules/methodology.md` §2.7–2.9 (정규화·상관)
- `.claude/agents/eda-statistical-analyzer.md`
