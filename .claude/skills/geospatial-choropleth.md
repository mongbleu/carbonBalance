---
name: geospatial-choropleth
description: Join carbon-budget tables to GIR boundary shapefiles and render the 탄소수지지도 (choropleth maps) at 광역 (CTPRVN_CD) and 기초 (SIG_CD) scales using geopandas + matplotlib. Covers CRS handling via .prj, administrative-code key matching, missing-polygon diagnosis, classification schemes, diverging palette for net budget, and Korean-font rendering. Use whenever producing maps.
---

# 탄소수지 코로플레스 지도화 절차

> geospatial-mapping-specialist agent의 procedural skill. 조인 정합·CRS 통일·발산형 표현이 본질.

## 0. 시작 전 확인
- 경계도: `data/raw/boundaries/metro_gir_2024.shp`(키 `CTPRVN_CD`, 17 features) / `municipal_gir_2024.shp`(키 `SIG_CD`, 229) — CRS EPSG:5179
- 입력 표: 검산·정합 통과한 산정 결과만(carbon-budget-accounting). 단위·정규화 확정.
- `.shp` 동반파일(.shx/.dbf/.prj) + `.lock` 부재 확인(excel-edit-safety §3)

## 1. 로드 + CRS 확인 (추정 금지)

```python
import geopandas as gpd
gdf = gpd.read_file("data/raw/boundaries/metro_gir_2024.shp")   # cp949 인코딩 이슈 시 encoding='cp949'
print(gdf.crs)              # 확정: EPSG:5179 (Korea 2000 / UTM-K). 또는 carbon_budget.config.CRS
print(gdf.columns.tolist()) # 'CTPRVN_CD','CTP_KOR_NM','area_ha' 등 확인
```

- 면적·거리 계산은 투영좌표에서. 웹표시는 `gdf.to_crs(4326)` 별도본(원본 보존).
- 광역·기초 **동일 CRS** 통일 후 작업.

## 2. 조인 키 정합 (MUST)

```python
gdf['CTPRVN_CD'] = gdf['CTPRVN_CD'].astype(str).str.zfill(2)   # 앞자리 0 보존
tbl['CTPRVN_CD'] = tbl['CTPRVN_CD'].astype(str).str.zfill(2)
m = gdf.merge(tbl, on='CTPRVN_CD', how='left')
miss = m[m['값'].isna()]['CTPRVN_CD'].tolist()   # 미매칭 = '데이터 없음', 0 아님
print(f"매칭 {len(m)-len(miss)}/{len(m)}, 미매칭: {miss}")
```

- 기초는 `SIG_CD` 5자리 `.zfill(5)`. 시군구 통합·분리 연도 차이는 mapping table로 정합.
- dbf 기존 탄소수지 속성과 **신규 산정값을 대조**(validation §3) 후 어느 쪽이 정본인지 명시.

## 3. 분류(classification) — 명시 필수

```python
import mapclassify as mc
# 순배출(양/음): 발산형, 0 기준. 절대(총배출·흡수): sequential
scheme = mc.Quantiles(m['순배출량'].dropna(), k=5)   # 또는 NaturalBreaks(Jenks)/EqualInterval
bins = scheme.bins   # 캡션·범례에 기록
```

- 방식·구간·k를 캡션에 기록. 광역·기초 비교 지도는 동일 분류 논리(또는 차이 명시).

## 4. 렌더 — 발산형/sequential + 한국어

```python
import matplotlib.pyplot as plt
plt.rcParams['font.family']='Malgun Gothic'; plt.rcParams['axes.unicode_minus']=False

fig, ax = plt.subplots(figsize=(8,10))
m.plot(column='순배출량', cmap='RdBu_r', scheme='Quantiles', k=5,
       legend=True, ax=ax, edgecolor='0.5', linewidth=0.3,
       missing_kwds={'color':'lightgrey','hatch':'///','label':'데이터 없음'},
       legend_kwds={'title':'순배출 (Gg CO₂eq)'})
ax.set_title("2023년 광역 탄소수지(순배출) 지도")
ax.set_axis_off()
# 출처·연도·vintage·CRS·분류 캡션 추가
fig.savefig("results/<tag>/maps/choropleth_광역_순배출_v3.png", dpi=300, bbox_inches='tight')
```

- **순배출=RdBu_r 0기준**(흡수우세 파랑/배출우세 빨강), 총배출·흡수=viridis/YlOrRd.
- `axes.unicode_minus=False` — 순배출 음수 표기 깨짐 방지.
- 필수 요소: 제목·범례(단위·분류·구간)·스케일바·방위·출처/연도/vintage 캡션.

## 5. 검증 — 지도 ↔ 표 합계

- 지도화한 값의 합계가 표 합계와 일치하는지 점검 (조인 손실·중복 없음). 불일치 시 ②조인으로 회귀.

## 6. 산출물

- 조인 매칭 리포트 (scope × 코드 × 매칭/미매칭)
- 코로플레스 PNG (광역·기초; 총배출/흡수/순배출, 필요 시 연도별·1인당·면적당)
- 분류·범례 정의 표 (방식·구간·팔레트·CRS·단위)
- 재현 스크립트 + (선택) GeoPackage/GeoJSON(조인 결과)

## 7. 흔한 실패 패턴

- **CRS 추정** → 좌표 어긋남 (반드시 .prj 확인)
- **코드 정수 변환** → 앞자리 0 손실 → 미매칭
- **미매칭을 0으로** → 가짜 저배출 지역
- **순배출에 sequential 팔레트** → 양/음 구분 상실 (발산형 0기준 써야)
- **음수 부호 깨짐** (`unicode_minus`)
- **광역·기초 분류 불일치** → 비교 왜곡

## 참조
- `rules/geospatial.md` (CRS·조인·분류·범례), `rules/outputs.md` §4 (지도 무결성)
- `.claude/skills/carbon-budget-accounting.md` (입력), `.claude/skills/korean-docx-pdf.md` (캡션·삽입)
- `.claude/agents/geospatial-mapping-specialist.md`
- geopandas: https://geopandas.org/ · mapclassify(분류)
