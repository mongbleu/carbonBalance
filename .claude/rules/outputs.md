# 산출물 원칙 (Outputs Rules)

> CLAUDE.md에서 분리. 지도(§4)와 논문(§5) 산출물의 통합 원칙.

## §4 Outcome — 탄소수지지도 (Map Rules)

### 4.1 지도 무결성 — 절대 원칙
- 지도에 표시되는 값은 **검산·정합 통과한 산정 결과**만(methodology §2.2, validation §3). 미검증 값 지도화 금지.
- 분류·구간·CRS·단위·vintage를 **캡션/범례에 빠짐없이 명시**.
- 공백(데이터 없음)을 0으로 칠하지 않는다.

### 4.2 불확실성·한계 동반 표시 — MUST
- 단일 지도만 제시 금지. 다음을 함께 제공:
  - 절대 + 1인당(또는 면적당) 최소 2종 (규모 효과 분리)
  - 데이터 공백 지역 표기
  - 지역 Σ ↔ 국가 총량 정합도(검증 결과) 각주

### 4.3 이중 스케일 공개
- 광역(시도)·기초(시군구) 지도를 함께 제공해 스케일 의존성을 드러낸다.
- 총배출 / 흡수 / 순배출을 분리 표현해 협력·정책 유형(배출 우세 / 흡수 우세)을 판별 가능하게.

## §5 Outcome — 논문 (Paper Rules)

정본 초안: `paper/본문/carbon_budget_map_v0.3.hwp`.

### 5.1 Publication-ready 기준 — MUST
논문에는 다음을 **빠짐없이 명시**:

1. **회계 프레임워크**: 순배출=총배출−흡수 정의, 부문 경계, 흡수원 범위(LULUCF 산림지)의 정당화
2. **데이터 출처·vintage**: 지역 통계·국가 인벤토리 출처·연도·지침('96/'06)·단위
3. **정합화 방법**: 광역↔기초 reconciliation, 지역 Σ↔국가 총량 대조 결과
4. **정규화·지도화 방법**: 1인당/면적당, 분류 방식·구간, CRS, 팔레트 — 수식·파라미터 수준 명시
5. **시계열 분석**: 1990–2023 추세·증감률·급변 구간 해석
6. **한계점**: 데이터 공백·시군구 경계 변경·지침 vintage 차이·흡수원 범위 제한·downscaling 가정

### 5.2 Robustness 증거 — MUST
- 단일 분류·단일 정규화 결과만으로 결론 도출 금지. 분류 방식·정규화 기준 변경에 대한 결과 안정성을 보고.
- 지역 Σ↔국가 총량 정합도를 강건성 신호로 보고.

### 5.3 재현성
- 원자료·전처리 코드·산정·지도 생성 코드 보존.
- **버전 관리 (MUST)**: 정규화 데이터·산정 결과·지도는 **enhancement step 마다 불변 스냅샷** 보존, 덮어쓰기 금지 — 버전 간 비교로 강건성·개선효과 추적. `python versioning.py snapshot <tag> "<note>" --files ...` → `results/<tag>/`(파일+SHA256+MANIFEST.json) + `results/CHANGELOG.md`. tag = `v<N.M>_<YYYYMMDD>_<slug>` (정의·지침·집계 변경=major, 데이터·정규화 변경=minor).
- **수집과 전처리가 동시에 일어나는 경우 raw 데이터와 가공 결과를 둘 다 저장한다 (MUST)**. fetch/파싱 시점에 정규화·단위환산·집계를 함께 하더라도 ① raw 원자료와 ② 가공 결과를 모두 남긴다. 가공본만 저장 금지 — raw가 없으면 변환 가정을 재검증·재현할 수 없다. 상세: `.claude/skills/ghg-inventory-data.md`
- 한국어 docx/PDF: `python-docx`(맑은 고딕, eastAsia 폰트 태깅) → LibreOffice headless. **ReportLab + NotoSansCJK TTC 조합 금지**(호환성 실패 이력). 상세: `.claude/skills/korean-docx-pdf.md`. (정본 논문은 HWP — 표·그림은 PNG/docx로 산출 후 삽입)
