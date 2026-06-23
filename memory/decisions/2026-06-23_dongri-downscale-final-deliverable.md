# 결정 로그 — ★최종 결과물★ dongri 탄소수지 다운스케일 (2026-06-23)

> 사용자 재확인: **"dongri 예측 → aggregate 가 내 연구의 최종 결과물"**. budget v0.1·ets_map은 이 모델의 입력/검증/맥락.
> 스냅샷 `results/dongri_budget_v0.1_20260623_downscale-final/`.

## 설계 (사용자 결정)
- **재학습**: 9분류 토지피복 + budget v0.1 gross(영토·직접)를 target. (V6 구스키마 재사용 아님)
- **흡수 = 연구실 `sum_grid_c`**(municipal_gir_2024 dbf, 시군구, tCO2, ≥0, 전국 42.9 Mt), **모든 연도 동일(상수)** 적용. dongri로 **산림면적 배분, 2방식 비교**.
- dongri net = 다운스케일 gross − 배분 흡수.

## 파이프라인 (scripts/budget/)
1. **흡수 배분** `allocate_forest_removal_to_dongri.py`: sum_grid_c → dongri 산림면적 배분.
   - ⚠ **9분류 VALUE_forest == LULUCF 산림지 L1=300**(정의상 동일, 5,804,971 ha, 검증 True) → 면적 소스 단일.
   - 의미있는 "2방식" = 배분식: **M1**(시군구 내 정규화, sum_grid_c 시군구 총량 정확보존, max|diff|=0) vs **M2**(전국 균일원단위 7.392 tCO2/ha, 시군구 비보존). 둘 다 전국 −42.9 Mt 보존. M1·M2 상관 0.96, |diff| median 140 tCO2.
2. **gross 다운스케일** `build_gross_downscale.py`: Landuse_Basic(229 시군구) 9분류(산림제외 8종) per-area → budget gross. Ridge(α=0.1, positive). **mass-preserving 캘리브레이션**: dongri 예측을 시군구 budget gross로 정규화 → 시군구 총량 정확보존(|diff|=0), 모델은 시군구 *내부* 분포만 결정(dasymetric).
   - 계수: urban 1.32(지배)·road 0.32·port 0.30·other 0.26·rail/envfac 미미·paddy/ranchfarm 0.
   - ⚠ **공간 CV(CTPRVN 5-fold) R² = −0.55±0.68, in-sample 0.04** — 토지피복-only 회귀는 시군구 배출밀도 거의 설명 못함(2026-06-19 C1 교훈 재확인). 캘리브레이션이 총량 보존하므로 산출물은 견고하나, **시군구 내부 분포 불확실성은 §한계 명시 필수**.
3. **조립·지도** `build_dongri_budget_and_map.py`: net = gross_cal + removal. dongri 탄소수지 + choropleth(net diverging, gross/removal sequential).

## 결과 (2023)
- **dongri 18,810** (geometry 매칭 18,810/18,816). 전국합 gross 674,624 / 흡수 −42,908 / **net 631,716 Gg**.
- **순흡수 동리(net<0) 3,044개**(M1) — 강원 산간 등, **동리 단위에서만 드러나는 흡수 핫스팟**.
- 집계 검증: |Σdongri gross − budget gross| = **0.0000 Gg**(시군구 정합 정확). 흡수 M1 시군구 == sum_grid_c.
- dongri 배출 top: 광양 금호동(광양제철)·당진 통정리(현대제철)·옹진 영흥(화력) — 실제 점원 정합.

## 산출물
| 파일 | 내용 |
|---|---|
| `data/processed/budget/dongri_carbon_budget.csv` | **★최종★ 18,810 동리 × {gross_cal, removal_m1/m2, net_m1/m2} (tCO2)** |
| `dongri_gross_downscaled.csv` · `dongri_removal_forest.csv` | 중간 산출(gross 다운스케일 / 흡수 배분 2방식) |
| `output/maps/dongri_{net,gross,removal}_2023.png` | 동리 탄소수지지도(최소단위 choropleth) |
| 스냅샷 | `results/dongri_budget_v0.1_20260623_downscale-final/`(+validation report) |

## 한계 / NEXT
- ⚠ **gross 다운스케일 R²<0**: 토지피복-only로는 시군구 내부 분포 약함. 개선안: **ETS site(ets_dongri_emissions) 점원을 직접 앵커/피처로 추가**(산업 dongri 정밀화), 인구·에너지 dongri 피처 확보, 비선형 모델.
- ⚠ 흡수 sum_grid_c(42.9 Mt) vs budget LULUC산림지(41.0 Mt) ~4.5% 차이 — 두 흡수 추정 모델 차이(논문 robustness §5.2).
- dongri net 지도 가독성: 분포 극단편중 → symlog/분위수 diverging 노름 개선 여지.
- 시계열(2020–2024 토지피복 가용)·1인당, emd 집계 지도.
- ⚠ 렌더 geo-ml3, U+2212 회피, PYTHONIOENCODING=utf-8(cp949 콘솔 한글 print).
