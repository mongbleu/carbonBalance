---
name: carbon-preprocess
description: CarbonBalance 원본 데이터 전처리 — 데이터셋명을 인자로 받아 스펙(Prompt-Data-Preprocess.xlsx)대로 Python 스크립트를 생성·즉시 실행 (first→second→집계). 단위·CRS·코드는 GIR/methodology 규칙 강제.
argument-hint: <데이터셋명> — 지역온실가스인벤토리_광역 | 지역온실가스인벤토리_기초 | 전력통계_회사별발전량 | 집단에너지편람 | 공장등록통계 | 세분류토지피복도
disable-model-invocation: true
allowed-tools: Bash(python *), Bash(python3 *), Bash(pip *), Bash(pip3 *), Read, Write, Edit, Glob
---

CarbonBalance 원본 데이터를 **스펙대로** 전처리한다. 인자(`$ARGUMENTS`)로 받은 데이터셋 1종을 first→second→(필요 시)집계까지 처리하고 결과를 검증·보고한다.

## 0. 경로

| 항목 | 경로 |
|---|---|
| Raw 루트 | `data/raw/` |
| 스펙 파일 | `data/raw/Prompt-Data-Preprocess.xlsx` (시트 `instruction`) ⚠ 스펙 표의 meta 경로가 `E:\CarbonBalance\Prompt-...`로 적혀 있으나 **실제 위치는 `data/raw/`** |
| 1단계 출력 | `data/processed/first/` |
| 2단계 출력 | `data/processed/second/` |
| 최종(ALL_*) | `data/processed/` |
| 생성 스크립트 | `scripts/preprocess/<slug>_stage1.py`, `_stage2.py` |
| 경계(GIR 정본) | `data/raw/boundaries/metro_gir_2024.shp`(CTPRVN_CD·17), `municipal_gir_2024.shp`(SIG_CD·229), `data/boundary2024/dongri_2024.shp`(DR_CD·18,816, SIG_CD/CTPRVN_CD 보유) |

## 1. 대상 데이터셋 → slug (스크립트/중간파일 영문 키)

| `$ARGUMENTS` | slug | 역할 | 연도 | 특이사항 |
|---|---|---|---|---|
| 지역온실가스인벤토리_광역 | `ghg_metro` | **라벨**(광역) | 2010–2023 | geocode 불필요. `{시도}_광역(vkt/연료)` 시트 |
| 지역온실가스인벤토리_기초 | `ghg_basic` | **라벨**(기초) | 2010–2023 | 동일 원자료의 시군구 시트 |
| 전력통계_회사별발전량 | `elec_epsis` | 피처 `energy` | 2001–2024 | **geocode**(주소→XY) |
| 집단에너지편람 | `comen_kiea` | 피처 `energy` | 2012–2024 | **PDF 추출**(pdfplumber) + geocode, Gcal→MWh |
| 공장등록통계 | `factory` | 피처(공업 proxy) | 2011–2025 | **geocode** + 업종→IPCC 재분류 (오래 걸림) |
| 세분류토지피복도 | `landcover` | 피처(토지피복) | **2022·2023** | **구현 완료** — `scripts/landcover/preprocess_landcover.py`. 원천=`G:/세분류YYYY`(EPSG:5186), `dongri_2024` 대표점 공간조인→4단위, geocode 불필요 |

> ⚠ **명명 충돌 주의**: 스펙은 **Municipal=광역(시도)**, **Basic=기초(시군구)**. 반면 우리 `data/processed/municipal_*.xlsx`는 *기초*를 뜻함(CLAUDE.md). 출력 파일은 **스펙 명명(Municipal=광역)** 을 그대로 따른다.

## 2. 실행 절차

1. **스펙 로드**: `instruction` 시트에서 해당 행의 `preprocess_1` / `first_output` / `preprocess_2` / `second_output` / `Final_output`을 읽어 그대로 따른다.
2. **원자료 먼저 검사** (가정 금지): 대상 파일을 열어 시트/헤더/단위 셀/컬럼을 실제로 확인한 뒤 파싱 로직을 정한다. (한글 깨짐 방지: 점검 출력은 UTF-8 파일로 덤프해 Read)
3. **Stage 1** 스크립트 작성·실행 → `first/`에 스펙 `first_output` 파일명으로 저장. (long-form)
4. **Stage 2** 스크립트 작성·실행 → `second/`에 스펙 `second_output` 파일명으로 저장. (라벨/피처: 영문 컬럼, geocode·집계)
5. **집계 단위**: 피처 데이터(elec/comen/factory/landcover)는 **Municipal/Basic/EMD/LI 4단위 모두** 산출. 라벨 데이터(ghg_*)는 스펙대로 Municipal/Basic만.
6. **검증 출력**(아래 §4) 후 무엇을 만들었는지 요약 보고.

> **ALL_* 병합은 데이터셋별 단계가 아니다**: `ALL_{Municipal,Basic,EMD,LI}` = 모든 소스의 per-scale 표를 조인하는 **교차-데이터셋 최종 단계**. 6종이 모두 second/까지 끝난 뒤 별도로 수행한다(이 커맨드 단독 실행 시에는 해당 데이터셋의 first/second까지만).

## 3. 불변 규칙 (MUST — 위반 시 정지·보고)

- **단위**: 합산 전 통일. 변환계수와 함께 기록. **원자료 단위 셀을 반드시 확인**(methodology §2.5) 후 변환 — 하드코딩 금지.
  - GHG: 원자료 **`Gg CO2eq`** 확인됨 → t = **×1,000**. (스펙의 "Gt to ton"은 Gg 오타) · 에너지: Gcal→MWh **×1.163** · 면적: m²→ha **÷10,000**
- **CRS / 좌표**: 경계는 **EPSG:5179**(UTM-K). geocode 산출 점은 EPSG:4326(WGS84)으로 만들되, **경계 공간조인 전 5179로 재투영**해 면적/조인을 평면좌표에서 수행.
- **행정코드 = GIR 기준**(메모리 원칙): 광역=`CTPRVN_CD`(2자리 문자열), 기초=`SIG_CD`(5자리, zero-pad 보존). 이름→코드는 GIR 경계 dbf에서 매핑. vintage 충돌은 GIR로 정합. EMD/LI는 `dongri_2024`(DR_CD 10자리) 사용.
- **GHG 라벨**: 스펙대로 **(vkt) 표준 · 직접(Direct) 배출만**, 지표=총배출량·순배출량. 검산 `순=총−흡수`(흡수≥0인데 순>총이면 부호오류→정지, methodology §2.2). first_output(long-form)에는 직접·간접 모두 포함.
- **EMD+LI 이중계산 방지**: 읍면동이 이미 전국 타일링 → emd+li 합산 시 리-부모 읍/면 제거(`src/emission_model/utils.py:fine_partition` 로직). per-scale 표 단독엔 영향 없음, 합산/모델 입력 시 필수.
- **원본+가공 동시 보존**(outputs §5.3): raw 원자료는 보존, first/second 가공본을 별도 저장. 가공본만 저장 금지.
- **미매칭 = 「데이터 없음」**: 0으로 채우지 않는다. 조인 후 매칭/미매칭 행 수와 미매칭 코드 목록 리포트. `기타`·미상 지역은 미분류로 분리.
- **국가 총량에 억지 보정 금지**(validation-signals §3.2): 차이는 규명·문서화 대상.

## 4. 검증 출력 (각 단계 후)

- 출력 파일 **존재 + row/column count + 연도 범위 + 단위**.
- 조인 데이터셋: **매칭률**(matched/total, 미매칭 코드 목록).
- 라벨/배출: **검산**(총−흡수=순 셀 일치 여부), 가능하면 **face validity** — 전국 Σ vs 국가 인벤토리(`data/raw/national_inventory/…ipcc2006.xlsx`) 또는 기존 가공본(`data/processed/metro_emissions_removals_net_by_fuel.xlsx`, 단 이쪽은 `Gg`·연료·직접/간접)과 대조(±5%).
- 결측 연도·부문·미매칭 비율 명시(methodology §2.8).

## 5. 데이터셋별 메모 (착수 전 확인)

- **landcover(세분류토지피복도) — 구현 완료(2026-06-20)**: 원천은 `data/raw/`가 아니라 외장 **`G:/세분류{2022,2023}/{일반,접경}지역/LC*.gdb`**(도엽별 `patch` 레이어, 원CRS **EPSG:5186**). 파이프라인 `scripts/landcover/preprocess_landcover.py <YEAR>`:
  - **first**(세분류 L3 면적): `dongri_2024`(5179→5186 재투영)에 **대표점 공간조인**(GDAL PointOnSurface)→`Shape_Area` 합→4단위 롤업. GDB당 `osgeo.ogr` 단일 open(pyogrio 대비 ≈25×). 외해=UNASSIGNED 별도. 산출 `data/processed/landcover/lc_area_{sido,sigungu,emd,dongri}_{YEAR}.csv`(+`lc_class_lut`·`lc_report`). 커버리지 Σland/admin=100%. 명칭보정 `fix_class_names.py`(접경 공백 L1/L2를 코드위계 L1=L3//100·100로 복원).
  - **second**(사용자 분류, → `data/processed/second/`): `landuse_reclass.csv`(L3→최종분류) 정의 후 `apply_landuse_reclass.py`로 적용→`Landuse_{Municipal,Basic,EMD,Dongri}-{YEAR}.csv`(long)+`_wide.csv`(`VALUE_<class>`, 모델입력형). **최종 분류 9종**: urban area·Port·Railroad·Road·Environmental treatment facility·rice paddy·ranch and farm·**forest(산림 311/321/331, LULUCF 흡수원)**·other. ⚠ 산림은 emission-proxy에선 과거 제외했으나 본 수지 연구는 흡수원이라 **forest 별도 유지**.
  - ⚠ vintage: 2022지도=2021촬영·2023지도=2022촬영(혼용 금지). 2022↔2023 증감은 map edition 차(연차 직접해석 금지). 환경 conda `geo-cbh`(`scripts/landcover/_env.sh`).
- **comen_kiea**: PDF(`data/raw/CommunityEnergy/집단에너지사업편람*.pdf`) → `pdfplumber`로 표 추출(camelot/tabula 미설치). 에너지원 4종(전기/열 × 지역/산업단지) → MWh 합.
- **elec_epsis / factory**: 주소 geocode 필요 → **Kakao Local API**(§6) 사용. 착수 전 `KAKAO_API_KEY` 설정 확인(미설정 시 중단·안내). 원자료에 좌표 컬럼이 있으면 지오코딩 생략. factory는 업종명→IPCC1996 분류(`data/raw/others/IPCC1996_산업분류.xlsx`, `KSIC_11차_세세분류_전체.xlsx`), 매칭 불가 시 "others".
- **ghg_metro / ghg_basic**: 동일 원자료(`data/raw/regional_ghg_2025/regional_ghg_2025_NN_*.xlsx` 17개, 또는 `2025 지역 온실가스 통계.zip`). 시트=`{시도}_{지역}(vkt|연료)`. 헤더 5행 스킵, 좌(직접)/우(간접) 블록은 빈 칸으로 분리. 코드 매핑에 `기타` 미분류 처리.

## 6. 지오코딩 (Kakao Local API)

elec_epsis·factory·comen_kiea의 주소→좌표 변환은 **카카오 로컬 API** 사용. 원자료에 좌표(좌표X/Y)가 이미 있으면 지오코딩 생략.

- **엔드포인트**: `https://dapi.kakao.com/v2/local/search/address.json` (주소검색). 실패 시 keyword 검색(`/v2/local/search/keyword.json`)으로 fallback.
- **API Key**: `os.environ["KAKAO_API_KEY"]` 로 읽을 것 (**하드코딩 금지**). 헤더 `Authorization: KakaoAK {KAKAO_API_KEY}`. 키 미설정 시 즉시 중단·안내.
- **Rate limit**: **초당 10건** → 대량 처리 시 요청마다 `time.sleep(0.1)` 삽입.
- **좌표계**: 응답은 WGS84(경도 x, 위도 y, EPSG:4326). 경계 공간조인 전 **EPSG:5179로 재투영**(§3).
- **캐시 필수**: 동일 주소는 1회만 호출(주소→좌표 캐시를 디스크 저장, 재실행 시 재사용) — 공장 수십만 건 호출량·시간 절감.
- **공용 모듈**: `scripts/preprocess/geocode_kakao.py` (elec/factory/comen 공유).
- **키 발급/설정**: Kakao Developers(https://developers.kakao.com) 앱 → REST API 키. 셸 설정: `$env:KAKAO_API_KEY="<키>"`(현재 PowerShell 세션) 또는 `setx KAKAO_API_KEY "<키>"`(영구, 새 셸 필요).

## 대상: $ARGUMENTS
