---
name: carbon-budget-accounting
description: Procedure for computing and reviewing the regional carbon budget — net = gross emissions − removals(LULUCF forest), sector/source boundary mapping, IPCC '96 vs '06 guideline reconciliation, unit consistency, and 광역↔기초 spatial-aggregation reconciliation. Use whenever a budget figure is computed or an accounting rule/boundary change is proposed.
---

# 탄소수지 산정·정합성 검토 절차

> carbon-accounting-designer agent의 핵심 procedural skill. 정의·부호·지침·단위·집계의 정합이 본질.

## 0. 시작 전 확인
- 정본 수지 정의: `순배출 = 총배출 − 흡수(LULUCF 산림지)` (rules/methodology §2.1)
- 대상 데이터의 vintage('96/'06)·단위(Gg CO₂eq)·scope(광역/기초)

## 1. 부호·산식 검산 (MUST, 먼저)

```python
# 셀 단위 검산
chk = (df_gross - df_removal_abs)   # 흡수는 절대값으로 빼기
assert np.allclose(chk, df_net, equal_nan=True), "총배출−흡수 ≠ 순배출 → 정지"
# 부호 오류 신호
flag = (df_removal_abs >= 0) & (df_net > df_gross)   # 있으면 부호 뒤집힘
```

- 검산 실패 셀은 리포트 + reconcile 전 사용 금지.

## 2. 부문(source/sink) 경계 매핑

| 항목 | 점검 질문 |
|---|---|
| 부문 분류 | 에너지·IPPU·농업·폐기물·LULUCF가 IPCC 카테고리에 일관 매핑되는가? |
| 흡수원 범위 | 정본=LULUCF 산림지. 농경지·초지·습지 등 포함은 사용자 결정 사항인가? |
| 연료 구분 | "연료 기준" 분해가 부문 합과 정합하는가? (Σ 연료 = 부문 총) |
| 간접배출 | 전력 간접배출 포함/제외가 국가 인벤토리 경계와 같은가? |
| 이중계상 | 같은 배출을 두 부문에서 세지 않는가? |

## 3. 지침 vintage 정합 ('96 ↔ '06)

- 정본 vintage를 하나로 고정 (근거를 changelog 기록).
- 두 vintage 전국 총량 차이를 정량화 → 시계열 단차가 vintage 전환과 일치하는지 표시(validation §3.1-3).
- **혼용 합산 금지** (rules §3.2).

## 4. 단위 통일

- 모든 입력을 Gg CO₂eq로 환산 후 산정. 변환계수 기록. (1 Gg = 1 kt = 1,000 t CO₂eq)
- 단위 컬럼 없는 입력은 산정 전 단위 확정(ghg-inventory-data §0.1).

## 5. 광역↔기초 reconciliation

```python
agg = base.groupby(['CTPRVN_CD','연도','지표'])['값'].sum()   # Σ 기초
diff = (agg - wide.set_index(['CTPRVN_CD','연도','지표'])['값'])
report = diff[diff.abs() / wide_val > tol]   # 허용오차 초과만
```

- `Σ(기초) ≈ 광역` 성립 검증, 초과분은 원인(미분류·기타·경계변경·반올림) 규명 후 reconcile.
- 광역=top-down 정본, 기초=bottom-up. 정합도를 validation 산출에 기록.

## 6. 변경 제안 시 — 옵션 제시 → confirm

- 정의·부호·부문 경계·흡수원 범위·vintage 변경은 **AskUserQuestion으로 옵션 제시**.
- 사용자 confirm 후 적용 + baseline 대비 영향(영향 시도·시군구·연도 수, 순배출 변동) 병렬 보고.
- 변경은 changelog + `memory/decisions/` 기록, 영향 산출물(budget·maps·validation) 동시 갱신.

## 7. 산출물

- 회계 정합성 검토 표 (부문/지표 × 수지 매핑 × vintage × 단위 × 권고)
- `accounting_v*.xlsx`: 부문 경계·'96/'06 매핑·집계 규칙·순배출 산식
- 광역↔기초 reconciliation 표 + 지역Σ↔국가총량 대조 (validation)

## 8. 흔한 실패 패턴

- **흡수 부호 미반전** → 순배출 과대 (검산 §1로 차단)
- **'96/'06 혼용** → 시계열 단차 오해
- **단위 혼용** → 합산 오류
- **Σ기초 ≠ 광역 방치** → 지도 스케일 간 불일치
- **국가 총량 대조 생략** → 체계적 누락·이중계상 미발견

## 참조
- `rules/methodology.md`·`rules/validation-signals.md`
- `.claude/skills/ghg-inventory-data.md` (입력), `.claude/skills/geospatial-choropleth.md` (출력 지도)
- `.claude/agents/carbon-accounting-designer.md`
