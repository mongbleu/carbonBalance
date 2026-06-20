# 지역 탄소수지 지도화 최신 동향 (2020–2026)

**Subnational carbon-budget accounting, downscaling, LULUCF integration, and operational carbon-map platforms — a state-of-the-art review for the Korean 광역/기초 carbon-budget mapping study**

작성일: 2026-06-20 · 작성: 자동 심층조사(deep-research) 결과의 수동 종합

---

## 0. 조사 방법과 신뢰도 고지 (MUST 먼저 읽기)

본 보고서는 자동 심층조사 하니스(deep-research)로 5개 검색 각도 → 21개 1차 자료 수집 → 99개 주장 추출 → **3표 적대적 검증(2/3 이상 반박 시 폐기)**을 거쳐 도출했다.

- **검증 통과(독립 2~3표 확정) 11개 주장**만을 본문의 사실 근거로 사용했다.
- 자동 **종합(synthesis) 단계와 25개 중 14개 주장의 검증 투표가 API 세션 한도로 중단**되어, 그 14개는 "반박"이 아니라 **미검증(기권)** 상태다. 따라서 본 종합은 검증 통과분(11개)만으로 사람이 직접 작성했고, 미검증 자료는 §6에 **후속 확인 대상**으로 분리 표기한다(은폐·추정 금지 원칙, validation-signals §3.4).
- 모든 인용은 §7 APA 참고문헌과 대응한다.

---

## 1. 행정구역 단위 배출–흡수 회계와 코로플레스 지도화

- 국가 기후·에너지 계획을 **개별 기초지자체(municipality) 단위로 공간 분해**하는 것은 지역 단위 기후행동 전략 수립을 가능하게 하는 핵심 단계로 정립되었다(Patil et al., 2024). 이는 본 연구의 광역·기초 이중 스케일 접근의 국제적 정당화 근거가 된다.
- 행정단위 귀속을 위한 **표준 경계 체계**로 GADM(예: v4.1, ADM_1~ADM_5)이 국제 비교연구에서 사용되며, Yu et al.(2026)은 이를 통해 G20의 **5,972개 도시·116개 지역(region)**을 2000–2020 시계열로 산출했다 — 본 연구의 시도(CTPRVN)·시군구(SIG) 단위 회계와 직접 대응되는 구조다(Yu et al., 2026).
- 시사점: 본 연구가 GIR 경계(시도 17, 시군구 229)를 정본으로 고정하고 **Σ기초 = 광역**을 reconcile하는 설계는, 국제 연구가 GADM에 귀속하는 방식과 동일 계열이되 **국가 인벤토리 정합 검증을 명시적으로 결합**한다는 점에서 차별성이 있다.

## 2. 국가 인벤토리의 지역 다운스케일링 (proxy·ML·geostatistical)

- 공간 분해 방법은 **(a) proxy-data 기반, (b) 기계학습(ML) 모형, (c) 지구통계(geostatistical)** 세 계열이 가장 핵심으로 정리된다(Patil et al., 2024).
- **Proxy 선택의 위험(본 연구에 직접 경고)**: 야간조도(nightlight) 기반 다운스케일링은 도시 스케일에서 **체계적 편향**을 낳는다. ODIAC는 개도국 도시를 과대추정(케이프타운 +148%, 상파울루 +43%, 베이징 +40%)하고, 난방배출이 조도에 안 잡히는 한랭 북미도시를 과소추정(맨해튼 −62%, 뉴욕 −45%, 워싱턴 D.C. −42%, 광역토론토 −33%)했다(Chen et al., 2020). → **단일 조도 proxy는 부적절**하며, 부문별 proxy 혼합·ML이 권장된다.
- 그럼에도 격자 다운스케일 산출물은 **일부 도시에서 1차 근사로 유효**하다: ODIAC는 상하이·델리에서 지역 인벤토리와 <10%, 14개 도시 중 7개에서 <30% 일치(방콕·상하이·델리·도쿄·파리권·런던권·LA)했다(Chen et al., 2020).
- **ML 다운스케일링**의 최신 사례로 Yu et al.(2026)은 격자 인벤토리·사회경제 proxy로 **AutoGluon(자동화 ML 앙상블)**을 학습해 행정단위 배출을 추정했다 — 본 연구의 emission-downscaling 모델(그룹 K-fold, src/emission_model/)과 같은 계보다(Yu et al., 2026).
- **운영 데이터셋의 기준 해상도**: EDGAR v8.0은 국가 총량을 전구 0.1°×0.1°(적도 ~10 km) 격자로 분해한다(Crippa et al., 2024). 시군구·읍면동 단위로 내려가려면 EDGAR 격자만으로는 부족하며 더 미세한 proxy/경계조인이 필요함을 시사한다.

## 3. LULUCF / 산림 흡수원의 순배출 지도 통합

- **한국 사례(직접 적용 가능)**: Choi et al.(2023)은 **지적도(cadastral map)**를 1차 자료로 한 필지 기반 **토지이용변화(LUC) 행렬**을 구성해, 한국 정주지(settlements) LULUCF 인벤토리를 공간 비명시적 **IPCC Approach 1 → 공간 명시적 Approach 3**로 격상했다. 500 m×500 m 격자 39,390개 중 32,071개에 wall-to-wall+표본 결합을 적용했다(Choi et al., 2023).
- 결과는 **17개 시도로 분해**되어 정주지 전환 배출 15년간 18.94 MtCO₂(연 1.26), 이 중 **산림→정주지 전환이 16.39 MtCO₂(연 1.09)로 지배적**, 배출밀도는 세종시 최고(7.59 tCO₂/ha)였다(Choi et al., 2023). → 본 연구의 **흡수(LULUCF 산림지) 항과 토지피복 proxy**를 공간 명시적으로 다룰 방법론적 선례.
- 한국의 LULUCF 흡수원 추정에 **위성·공간정보(예: SPOT/Landsat, LiDAR) 활용 확대** 필요성이 국내 문헌에서 제기되고 있다(Jung et al., 2024).
- 시사점: 본 연구가 흡수를 음(−)의 기여로 두고 **순배출 = 총배출 − 흡수**를 발산형 코로플레스로 표현하는 설계는 국제·국내의 gross/removal/net 분해 흐름과 정합한다. 다만 흡수원의 **공간 명시성(Approach 3 수준)**을 어디까지 확보하는지가 정밀도의 관건이다.

## 4. 운영 carbon-map 플랫폼·도구

| 플랫폼 | 성격 | 본 연구 관련성 |
|---|---|---|
| **EDGAR v8.0** | 국가→0.1° 격자 전구 GHG (Crippa et al., 2024) | 부문별 proxy 분해의 표준 참조; 국가 총량 대조 보조 |
| **ODIAC** | CDIAC 국가통계→1 km(점원 CARMA + DMSP 야간조도) (Chen et al., 2020) | 격자 다운스케일·proxy 편향의 교훈 |
| **Climate TRACE** | 자산·점원 단위 독립 배출 인벤토리 (Climate TRACE, 2024) | 발전·산업 점원 위치기반 배출 — 본 연구 EPSIS/공장 proxy와 보완 |
| **GIR 지역 온실가스 통계** | 국가 인벤토리 + 17개 시도 지역통계 (온실가스종합정보센터, n.d.) | 본 연구의 라벨·정합 검증 정본 |
| **탄소공간지도(carbonmap.kr)** | 국내 탄소 공간정보 지도 플랫폼 (탄소공간지도, n.d.) | 국내 선행 플랫폼 — 본 연구의 위치 설정·차별화 대상 |

- 본 연구의 차별점: 위 플랫폼들이 주로 **배출(또는 격자) 중심**인 데 비해, 본 연구는 **광역+기초 이중 스케일에서 총배출·흡수·순배출(탄소수지) 코로플레스 + 국가 인벤토리 정합 검증**을 함께 제공한다.

## 5. 본 연구(광역/기초 탄소수지 지도)에 대한 격차·권고

1. **proxy 편향 회피**: 단일 야간조도 proxy 지양(Chen et al., 2020). 본 연구의 부문별 proxy(전력=EPSIS 발전량, 공업=공장 제조시설면적, 토지=피복) 혼합 + ML(그룹 K-fold)은 올바른 방향. proxy–배출 상관이 국가→기초로 내려갈 때 약화되는지 진단 필요.
2. **흡수원 공간 명시성**: 흡수(산림지)를 Approach 1/Tier 1에 머무르지 말고, 지적도·토지피복 기반 공간 명시적(Approach 3 계열) 처리로 격상 검토(Choi et al., 2023; Jung et al., 2024).
3. **교차 스케일 일관성**: 국제 격자 산출물(EDGAR)은 인벤토리와 다를 수 있음(Crippa et al., 2024). 본 연구의 Σ기초=광역, 지역Σ↔국가총량 정합은 강건성 신호로 적극 보고.
4. **순배출 3분해 표준화**: gross/removal/net 분리 표기를 유지(국제 산림플럭스 연구 흐름과 정합).
5. **플랫폼 포지셔닝**: GIR 지역통계·탄소공간지도 대비 본 연구의 신규성(이중 스케일 탄소수지 + 정합 검증 + 재현 스크립트)을 논문 서론에서 명시.

## 6. 추가로 식별된 (미검증) 관련 자료 — 후속 확인 대상

아래는 본 조사에서 **수집되었으나 세션 한도로 검증 투표가 완료되지 못한** 자료다(사실로 인용하지 않음; 후속 확인 권장).

- 한국 기초지자체 탄소수지(배출−흡수) 산정·스케일 의존성, EGU 2024 초록 — https://ui.adsabs.harvard.edu/abs/2024EGUGA..2616948J/abstract
- 한국 시군구 GHG 다운스케일링에 야간조도 proxy + 시계열 군집 — https://www.sciencedirect.com/science/article/abs/pii/S2210670726004117
- 1 km 격자 인류기원 CO₂ 인벤토리(에너지밸런스+GIS, 하이브리드 proxy) — https://www.tandfonline.com/doi/full/10.1080/10095020.2024.2425182
- 전구 산림 탄소플럭스 30 m 지도(gross/removal/net 분해), Harris et al. (2021), *Nature Climate Change* — https://www.nature.com/articles/s41558-020-00976-6
- top-down 배출 다운스케일링 proxy 방법론 리뷰 — https://link.springer.com/article/10.1007/s13762-024-05490-2
- SNU 관측기반 온실가스 공간정보지도 구축 플랫폼(탄소공간지도 관련) — https://planning.snu.ac.kr/project/...
- 국내 KCI/DBpia 지역 배출 관련 문헌 — kci.go.kr ART001950467 / dbpia NODE07591064

---

## 7. References (APA 7th)

Chen, J., Zhao, F., Zeng, N., & Oda, T. (2020). Comparing a global high-resolution downscaled fossil fuel CO₂ emission dataset to local inventory-based estimates over 14 global cities. *Carbon Balance and Management, 15*, 9. https://doi.org/10.1186/s13021-020-00146-3

Choi, S.-E., Hong, S., Song, C., Kim, J., Kim, W., Ha, R., & Lee, W.-K. (2023). Construction of land-use change matrix and estimation of greenhouse gas inventory focusing on settlements in South Korea. *Carbon Balance and Management, 18*, 4. https://doi.org/10.1186/s13021-023-00223-3

Climate TRACE. (2024). *Climate TRACE: Independent greenhouse gas emissions inventory* [Data set]. Retrieved June 20, 2026, from https://climatetrace.org/data

Crippa, M., Guizzardi, D., Pagani, F., Schiavina, M., Melchiorri, M., Pisoni, E., Graziosi, F., Muntean, M., Maes, J., Dijkstra, L., Van Damme, M., Clarisse, L., & Coheur, P.-F. (2024). Insights into the spatial distribution of global, national, and subnational greenhouse gas emissions in the Emissions Database for Global Atmospheric Research (EDGAR v8.0). *Earth System Science Data, 16*, 2811–2830. https://doi.org/10.5194/essd-16-2811-2024

Jung, J.-A., Cho, Y., Lee, S., & Lee, M.-J. (2024). Actions to expand the use of geospatial data and satellite imagery for improved estimation of carbon sinks in the LULUCF sector. *Korean Journal of Remote Sensing, 40*(2), 203–217. https://doi.org/10.7780/kjrs.2024.40.2.7

Patil, S., Pflugradt, N., Weinand, J. M., Stolten, D., & Kropp, J. (2024). A systematic review of spatial disaggregation methods for climate action planning. *Energy and AI, 17*, 100386. https://doi.org/10.1016/j.egyai.2024.100386

Yu, Y., Wang, X., Manya, D., & Hsu, A. (2026). Machine learning estimates for G20 subnational urban GHG emissions from 2000–2020. *Scientific Data, 13*, 487. https://doi.org/10.1038/s41597-026-06691-9

온실가스종합정보센터 [Greenhouse Gas Inventory and Research Center of Korea]. (n.d.). *국가 온실가스 인벤토리 및 지역 온실가스 통계* [National greenhouse gas inventory and regional GHG statistics]. Retrieved June 20, 2026, from https://www.gir.go.kr

탄소공간지도 [Carbon Spatial Map]. (n.d.). *탄소공간지도 시스템* [Carbon spatial map system]. Retrieved June 20, 2026, from https://www.carbonmap.kr
