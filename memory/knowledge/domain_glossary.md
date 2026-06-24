# 도메인 용어 (declarative)

> 탄소수지·인벤토리·지도화 핵심 용어. 모든 agent 공통 참조.

| 용어 | 정의 |
|---|---|
| **탄소수지 (carbon budget)** | 행정구역 단위 배출–흡수 균형. 본 연구 핵심 회계 단위 |
| **총배출 (gross emissions)** | 부문(에너지·IPPU·농업·폐기물) 배출 합. 부호 + |
| **흡수 (removals)** | LULUCF 산림지 등 흡수원의 CO₂ 제거. 순배출 산정 시 부호 − |
| **순배출 (net)** | `총배출 − 흡수`. 본 연구 정본 산식. 음수면 흡수 우세 |
| **LULUCF** | Land Use, Land-Use Change and Forestry. 본 연구 흡수원 정본 = 산림지(forest land) |
| **'96 지침 / '06 지침** | IPCC 1996 / 2006 국가 인벤토리 산정지침. 경계·방법 상이 → 혼용 금지 |
| **vintage** | 데이터의 산정지침·발표 시점. 같은 산정에서 통일 |
| **Gg CO₂eq** | 기가그램 CO₂환산 = kt = 1,000 t. 본 연구 정본 단위(확정 필요) |
| **광역 / 기초** | 광역=시·도(17), 기초=시·군·구. 조인키 `CTPRVN_CD`/`SIG_CD` |
| **reconciliation** | Σ(기초)↔광역, 지역Σ↔국가총량 정합 맞춤 |
| **choropleth** | 행정구역을 값에 따라 색칠하는 주제도 (=탄소수지지도) |
| **CRS** | 좌표참조계. GIR 경계는 한국 평면좌표(.prj로 확정) |
| **diverging palette** | 양/음 발산형 색표(순배출 0기준). cf. sequential(절대값) |
| **GIR** | 온실가스종합정보센터 (Greenhouse Gas Inventory & Research Center). 경계도·인벤토리 출처 |
| **NIR** | National Inventory Report. 국가 인벤토리 보고서 |
| **K-ETS / 명세서 배출량** | 한국 배출권거래제. 명세서배출량=할당대상업체가 보고·검증한 시설별 배출(`ets_statement_ts_*`). 전국 ~520–624 Mt/년 |
| **업체 / 사업장** | K-ETS 보고 단위. **업체**=company(법인 총량, bulk), **사업장**=site(개별 사업장). 동일 법인이 양쪽 보고 가능 → 합산 시 이중계산 주의 |
| **EPSIS** | 전력통계정보시스템. 회사별 발전량 원천(`data/raw/EPSIS/`). 발전소 좌표 지오코딩 대상 |
| **세분류 토지피복도** | 환경부 Level-3 토지피복(41+ 클래스). L1 대분류(100 시가화~700 수역)·L2 중분류·L3 세분류. 원 CRS EPSG:5186 |
| **decimated read** | `gdal ReadAsArray(buf_xsize=block/D)`로 고해상 래스터를 D배 저해상 1-pass 처리. 1 m→5 m 시 CPU 25× 절감, 면적오차 <0.05%(행정단위) |
| **Kakao geocoding** | Kakao Local API 키워드/주소검색→WGS84(4326). 주소 부재 명칭검색은 불확실(업체=본사 근사)→`needs_review` 플래그 |
