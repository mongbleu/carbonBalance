# 공간 지도화 규칙 (Geospatial Rules)

> CLAUDE.md에서 분리. 탄소수지지도(choropleth) 산출의 CRS·조인·분류·범례 표준.

## G.1 경계도 정본

| scope | shapefile | 조인키 | 레코드 |
|---|---|---|---|
| 광역 | `data/raw/boundaries/metro_gir_2024.shp` | `CTPRVN_CD` (2자리 시도코드) | 17 |
| 기초 | `data/raw/boundaries/municipal_gir_2024.shp` | `SIG_CD` (5자리 시군구코드) | 229 |

- dbf에 이미 다수 탄소수지 속성(총배출량·순배출량·흡수·LULUCF 등)이 들어있다 — **새 산정값과 dbf 기존값의 정합을 먼저 대조**(validation §3)한 뒤 사용. 어느 쪽이 정본인지 명시.
- `.shp`에는 `.shx`·`.dbf`·`.prj` 동반 필수. `.lock` 파일은 GIS가 열어둔 흔적 — 쓰기 전 닫기 확인. (구 stale lock은 `.migration/stale_locks/`로 격리됨)

## G.2 CRS / 투영

- **CRS 확정**: GIR 2024 경계는 **EPSG:5179** (Korea 2000 / Unified CS, UTM-K; TM lon₀ 127.5, lat₀ 38, scale 0.9996, FE 1,000,000, FN 2,000,000). `.prj`로 확인 완료. 다른 경계도 사용 시 .prj 재확인.
- 면적·거리 계산은 **투영좌표(평면)** 에서. `area_ha` 속성이 있으면 단위 확인 후 우선 사용.
- 웹/범용 표시가 필요하면 EPSG:4326(경위도) 또는 3857로 **재투영본을 별도** 생성(원본 CRS 보존).
- 광역·기초는 **동일 CRS**로 통일 후 조인·렌더.

## G.3 조인 키 정합 — MUST

- 조인 전 양쪽 코드의 형식 통일: **문자열(zero-padding 보존)** 권장. `CTPRVN_CD`는 2자리, `SIG_CD`는 5자리 — 정수 변환 시 앞자리 0 손실 주의.
- 조인 후 **매칭률 리포트**: 매칭/미매칭 행 수와 미매칭 코드 목록. 미매칭은 0이 아니라 **"데이터 없음"** 으로 처리.
- 시군구 경계·코드 변경(통합·분리) 연도가 데이터 연도와 다르면 mapping table로 정합.

## G.4 분류(classification)·범례

- 방식: quantile / equal-interval / natural-breaks(Jenks) 중 선택 — **무엇을·왜 썼는지와 구간 경계값을 범례·캡션에 명시**.
- **순배출**: 양/음 공존 → **발산형(diverging) 팔레트, 0 기준** (예: RdBu_r, 흡수 우세=파랑·배출 우세=빨강).
- **총배출·흡수(절대)**: sequential 팔레트 (예: viridis / YlOrRd).
- 광역·기초 비교 지도는 **동일 분류 논리·동일 색 스케일**(또는 차이를 캡션에 명시).
- 공백 폴리곤: 회색 + hatch + 범례 "데이터 없음", 0과 시각적 구분.

## G.5 렌더링·산출

- 한국어 폰트: **맑은 고딕**(`Malgun Gothic`), fallback NanumGothic. DPI 300, `bbox_inches='tight'`.
- 필수 요소: 제목·범례(단위·분류·구간)·스케일바·방위·출처/연도/vintage 캡션.
- 산출: PNG(정적) + 재현 스크립트(geopandas/matplotlib). 필요 시 GeoPackage/GeoJSON(조인 결과 보존).
- 절차·코드 템플릿: `.claude/skills/geospatial-choropleth.md`.
