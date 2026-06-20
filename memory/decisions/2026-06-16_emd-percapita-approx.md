# 결정: 읍면동 1인당(per-capita)은 "근사치"로 산출 (모델인구 시군구 재배분)

- **일자**: 2026-06-16
- **맥락**: 인터랙티브 지도에 읍면동 1인당 지표 추가 요청.
- **트리거 규칙**: methodology §2.7(1인당 정규화·MOIS 2024 출처), §2.8(무단 imputation/내삽 금지 — 사용자 결정 필요).

## 발견 (핵심)
- **MOIS 2024 인구 PDF**(`paper/references/mois_2024_local_admin_districts_population.pdf`, 449p, 2024.12.31 기준)는 **행정동(行政洞)** 기준이다. 예: `용신동`(=법정 용두동+신설동), `자양제2동`, `전농제1동`. 전국 약 3,500개.
- 본 연구의 **탄소수지·경계도(`data/boundary2024/emd.shp`)·배출데이터(emd_pred)는 법정동(法定洞)** 기준(`11110101=청운동`). 5,066개.
- **행정동 ↔ 법정동은 1:1 매칭 불가**(행정동 1 = 법정동 N). 저장소의 crosswalk(`data/emd_code_crosswalk.csv` 등)는 전부 **법정동 코드 old↔new**용일 뿐 행정동 연계가 아님. 오프라인+디스크 만재로 외부 crosswalk 확보 불가.
- 모델 입력표의 읍면동 인구(emd_pred.Population)는 전국 65.5M, emd+li는 75M로 **국가총량(51.9M) 대비 과대계상** → 그대로 쓰면 부정확.
- 신뢰 가능한 분모는 **sig_pred.Population (전국 51.9M = 국가총량 정합)**, 즉 **시군구 단위에서만 1인당이 엄밀**하다.

## 결정 (사용자 승인 — "근사치로 추가")
- **시군구 1인당**: 엄밀. `balance / sig_pred 인구`. 인터랙티브 시군구 지도 토글에 정식 포함.
- **읍면동 1인당**: **근사치(approximation)**로만 제공. 방법:
  1. 모델 읍면동 인구(emd_pred + li roll-up)를 **시군구 내에서 sig_pred 실제총량에 비례 재배분(rescale)** → 전국합 51,900,154로 정합(검증 통과).
  2. `percap = balance / pop_adj`, 단 `pop_adj > 50명`만 (저인구 동 극단값 방지, 약 200개 동 제외→회색).
- **불확실성**: 시군구 내 재배분 계수 **0.08~3.26**(모델 동단위 인구분포 신뢰도 낮음). 따라서 지도·툴팁·범례·캡션에 **"1인당(근사)" 라벨 + ⚠경고** 강제. 논문/정본 수치로 사용 금지.

## 영향 산출물
- `scripts/map_carbon_intensity.py::build_emd` — `pop_adj`(재배분인구) 운반 추가.
- `scripts/map_interactive.py` — 읍면동 토글에 `1인당(근사)` 추가.
- `output/maps/carbon_map_interactive_{sigungu,emd}.html`.

## 향후 (엄밀화 경로)
- KOSIS **법정동별 주민등록인구** 또는 **행정동↔법정동 crosswalk** 확보 시 근사치를 정식 데이터로 교체.
- 또는 법정동 balance를 행정동으로 dissolve(행정동 경계 필요)하여 MOIS 행정동 인구로 직접 1인당 산출.

관련: [[2026-06-04_merge-into-carbonbalance]]
