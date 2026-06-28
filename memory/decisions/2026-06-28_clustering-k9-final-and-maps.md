# 2026-06-28 — 논문용 최종 clustering 모델 확정 (읍면동 k=9 단일레벨 + 시군구 separate) · 유형 지도 · LCE v3.0 연도별 정확도

> 모델 구조 동결(2026-06-27) 이후의 **분석/표현 레이어** 결정. budget 정의·부문경계·집계·단위·경계도 전부 불변.
> 직전 `2026-06-28_clustering-maps-sgis.md`(C5 2-level 재현)에서 **논문용 최종 모델로 전환**한 기록.

---

## 1. C5 2-level → 단일레벨 k=9 로 전환한 이유

직전까지 논문 후보는 **C5 2-level 위계 K-means**(Level-1 거시 5 → 각 내부 Level-2 → combined 19)였다. 이를 지도화하려다 두 제약에 부딪힘:

- 사용자 요구 = **읍면동·시군구 유형 지도 + legend 1~9** (유형명은 사용자가 직접 labeling).
- C5 combined **19유형은 legend·색 구분 과다**, C5 L1 **5유형은 너무 거침**.
- 그래서 **단일레벨 KMeans k=9**로 재군집(클러스터는 별도 분석 레이어이므로 구조 자유, 모델 동결과 무관).

추가로 **산림 독점 문제**: 표준화(StandardScaler) + 단일 KMeans는 면적 65%를 차지하는 균질 산악 산림을 한 덩어리로 묶어 **단일유형이 면적 64.7%** → 지도가 주황 일색(지역 차별성 소실). C5가 다양해 보였던 건 2단계로 산림을 하위분할했기 때문.
→ **해법: QuantileTransformer(uniform)** 로 피처를 균등분포화 → 극단 점원(발전소) 압축 + 산림 내부의 농경·취락·배출 변이 확대 → **산림이 배출강도별 5개 하위유형으로 자연 분화, 최대 단일유형 면적 64.7%→47.4%**, 지도 다양성 확보.

## 2. 읍면동 최종 모델 (Level-2, 미시) — 본 9유형

- **알고리즘**: 단일레벨 `KMeans(n_clusters=9, random_state=42, n_init=20)`.
- **전처리**: `QuantileTransformer(output_distribution="uniform", n_quantiles=min(1000,n), random_state=42)`.
- **입력변수 = 18개** = C5 입력변수 전체(L1 ∪ L2). 구체:
  - 토지피복 비율 9: `ratio_{urban,forest,paddy,ranchfarm,road,rail,port,envfac,other}` (각 = VALUE_class / area_ha_total)
  - 산업·에너지 3: `energy_dens`(log1p(energy_mwh/area)), `has_energy`(0/1), `manufac_dens`(log1p(제조시설면적/area))
  - 인구·건축 2: `pop_dense_f`(log1p pop_dense), `house_dense_f`(log1p house_dense)
  - 배출/흡수/수지 4: `balance_ha`(면적당 순배출), `emission_ha_f`(log1p), `emission_cap_f`(log1p 1인당), `seq_ha_f`(log1p 면적당 흡수)
- **유형 번호**: emission_ha **오름차순으로 1..9 안정 재라벨**(1=저배출 자연 → 9=고배출 도심/산업). 사용자 labeling 지원용 프로파일표(`emd9_profile`) 동봉.
- **결과**: 9유형 크기 461·818·533·290·804·752·360·725·320. 대표성격: 2=고산림(forest 0.70, 면적 47%) / 3·4·5·7=산림-농경·전이·농경·산림내거점 / 6=준도시 / 8=도심(urban 0.62) / 9=고배출 도심·산업(emission_ha 1715) / 1=저배출 도시근교.
- **검증지표**: silhouette **0.184**, Davies-Bouldin 1.741, Calinski-Harabasz 767.8.
  - ⚠ **정직 보고(§3.2)**: k-sweep에서 silhouette는 k=2~3(0.24~0.25)이 최고, k=9는 0.184. 즉 **k=9는 통계적 최적이 아니라 9유형 지도 표현을 위한 의도적 granularity 선택**. sweep 전체가 검증 excel에 그대로 보존돼 논문 방법/한계에 투명 기술 가능.

## 3. 시군구 분류 — 두 방식 (둘 다 보존, 논문=separate)

- **(A) dominant**: 각 시군구를 내부 **면적우세 읍면동 유형**으로 색칠. 읍면동과 9유형 색·legend 공유(일관성·1회 labeling). 실제 8/9유형 발현.
- **(B) separate** ★**논문 채택**: 시군구를 9유형 **면적구성비(9차원)** 벡터로 `StandardScaler` 후 `KMeans` 별도 군집. **silhouette 최적 k=9**(2~9 탐색, 단조 개선). 시군구 고유 구성특성 반영.
- **검증지표(시군구 구성비 공간에서 평가)**: separate sil **0.447** / DB **0.725** / CH **118.7** > dominant sil 0.411 / DB 0.787 / CH 91.8 → **세 지표 모두 separate 우수 = 논문 채택 정량 근거**.
- 비교 리포트: `data/processed/budget/_validation/clustering_k9_map_comparison.md`.

## 4. 유형 지도 (figure)

- 팔레트: **CARTO Geyser 발산형 9색**(anchor `#008080 #70a494 #b4c8a8 #f6edbd #edbb8a #de8a5a #ca562c` → 9색 보간). 유형번호=emission_ha 오름차순이라 **저배출 자연·산림·농경=청록/녹색, 고배출 도심·산업=주황/적색**으로 의미 매칭. 배출/수지(OrRd/RdBu_r)와 **다른 colormap**. (참조 팔레트 차트 `paper/figure/color_palette_map.svg`. ⚠초기 Tableau-10 질적팔레트→사용자 지시로 Geyser 전환.)
- 양식: 배출/수지 지도와 동일(제목없음·N방위·스케일바·EPSG:5179·make_valid).
- **2026-06-28 사용자 추가 지시**: 지도에서 **legend 제거**, **막대그래프(유형별 비율)를 지도와 별도 figure로 생성**, 그래프 수치는 **excel로도 저장**(사용자 직접 디자인). → 지도 `output/maps/map_cluster_{emd,sigungu_dominant,sigungu_separate}_2023.png`(legend·inset 제거), 그래프 `output/figures/bar_cluster_*_2023.png`, 수치 `output/figures/cluster_type_proportions_2023.xlsx`.

## 5. 산출물

| 파일 | 내용 |
|---|---|
| `output/figures/clustering_2023_k9.xlsx` | emd_clusters·sigungu_class·emd9_profile·sig_separate_profile |
| `output/figures/clustering_2023_validity_metrics.xlsx` | summary(3모델 sil/DB/CH)·ksweep_L2_emd·ksweep_L1_sigungu |
| `output/maps/map_cluster_{emd,sigungu_dominant,sigungu_separate}_2023.png` | 유형 지도(legend 제거본) |
| `output/figures/bar_cluster_*_2023.png` + `cluster_type_proportions_2023.xlsx` | 유형별 비율 그래프 + 수치 |
| 코드 | `scripts/budget/build_clustering_2023_k9.py`(군집·검증) · `build_map_clustering_2023.py`(지도·그래프) (pythoncore-3.14) |

## 6. (동일 세션) LCE v3.0 2019–2023 연도별 정확도 excel

- `data/processed/budget/_validation/lce_v3_accuracy_2019_2023.xlsx` (시트: README·metrics_perarea·metrics_total·totals_national·data_sigungu).
- **배출=LCE pred / 흡수=dongri removal_m1(sum_grid_c, 연도불변) / 수지=배출+흡수** vs **GIR(budget_municipal_ts)**, 시군구·시도, 단위면적당 + 절대총량 각각 R²·RMSE·MAE.
- 교차검증: 시군구 배출 **절대총량 R²(2019 0.579·2020 0.610·2021 0.582·2022 0.482·2023 0.481)** = LCE allyears 보고치와 정확 일치. 흡수 total R² 0.65~0.87(공간패턴 양호). 단위면적당 R²는 더 낮고(2021 음수=소면적 고밀도시구 energy proxy 과대) 정직 보고.
- 코드 `scripts/budget/build_lce_v3_accuracy_2019_2023.py`.

## 7. 불변 / 한계

- 클러스터·지도·정확도표는 **별도 분석/표현 레이어** — budget 정의·집계·단위·경계 불변, 정본 재생성 불요.
- 한계: 읍면동 k=9 silhouette 낮음(granularity 선택) · 건물=주택수 · 2019 예측=2020 proxy · 흡수 예측 연도불변.
- **프로세스**: 최종 모델 확정 시 항상 새 결정 로그 생성 + memory/context markdown 갱신(사용자 지시, [[clustering-final-model-k9]] · feedback).

## 8. 마무리 (팔레트 전환 · 스냅샷 · 커밋)

- **팔레트 전환**: 사용자 검토 결과 초기 Tableau-10 질적팔레트 → **CARTO Geyser**(§4) 확정. 지도·막대·excel hex 동기화 재렌더.
- **스냅샷**: `results/clustering_k9_20260628_final-typology/`(16파일 + `MANIFEST.sha256`) — 지도/그래프/xlsx/스크립트/결정로그 불변 보존. carbon_maps와 동일하게 스냅샷 dir은 gitignore(로컬 기록; 원본은 output/figures·scripts로 추적).
- **커밋/푸시**: 브랜치 `clustering-k9-final-typology`(main이 default라 분기), 커밋 `7150eac`(14파일, xlsx LFS), `origin` push 완료. ⚠`gh` CLI 미설치로 PR 자동생성 불가 → 수동(`github.com/mongbleu/carbonBalance/pull/new/clustering-k9-final-typology`). `output/maps` PNG·`paper/` 노트는 프로젝트 gitignore(로컬 보관, 재현=scripts).
