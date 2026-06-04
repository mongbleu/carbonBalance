# 2026-06-04 — 두 워크스페이스 병합 → E:\CarbonBalance

## 결정
분석(코드+데이터)과 논문 작성(writing)을 한 디렉토리로 병합. 출처:
- `E:\3_Code\carbonBalance` — 실제 분석(노트북·데이터·결과, git 이력 보유)
- `E:\5_개인연구\탄소수지논문` — 논문 작성(원고·참고문헌·그림) + 이전에 정리한 인벤토리 데이터·`.claude` 에이전트팀

대상: **`E:\CarbonBalance`** (사용자 선택). 분석만 GitHub 푸시, `paper/`는 로컬(git-ignored).

## 구조 (general package: src/data/output + paper)
- `src/` — 노트북 6종 + `carbon_budget/` 패키지
- `data/` — carbonBalance 입력(한글 파일명 유지: 노트북이 참조) + `data/raw/`·`data/processed/`(탄소수지논문 인벤토리·GIR2024·가공 정본, 경로 보존)
- `output/` — `figures/`·`results/`(클러스터 csv·shp)·`maps/`(HTML, git-ignored)
- `paper/` — `본문/`(HWP)·`figure/`·`key_results/`·`references/`(+ study_presentation.pptx). git-ignored, KR/EN 허용
- `.claude/`·`memory/`·`tests/`·`scripts/`·`archive/`(legacy, git-ignored)
- 루트: `README.md`·`environment.yml`(=myenv_clean.yml)·`pyproject.toml`(src layout)·`requirements.txt`·`.gitignore`·`.gitattributes`(LFS)

## 사용자 제약 반영
1. python = general package 구조(src/data/output) ✓
2. paper 디렉토리 = 본문·figure·key_results·references ✓
3. 분석 폴더·파일 영문(파일명은 노트북 호환 위해 유지, 폴더 영문) / 논문 관련 KR·EN 허용 ✓

## 실행·검증
- copy(원본 보존) → `scripts/migrate_merge.py`, 349 파일·2.98 GB. 매니페스트 `.migration/merge_manifest.csv`
- 검증 `scripts/verify_merge.py`: 344/345 size-match, 0 mismatch (1 false-positive = myenv_clean.yml→environment.yml rename). 대용량 HTML(598/593 MB)·result shp(57 MB) byte 일치 확인
- 패키지 import OK, `carbon_budget.config.ROOT == E:\CarbonBalance`, 모든 data/paper/output 경로 resolve

## 결정 사항 (사용자 확인)
- 신규 디렉토리명 = CarbonBalance / 분석파일 영문폴더+파일명 유지 / 대용량 derived(HTML·result shp) 로컬보관·git-ignore / **git 신규 시작**(carbonBalance 882 MB .git 미승계)

## 잔여
- **원본 2개 폴더 삭제 예정**(사용자 step 3). 세션 cwd가 `탄소수지논문`이라 삭제 후 **새 디렉토리에서 Claude 재실행 필요**.
- 단위(Gg CO₂eq 추정) 미확정. 노트북 데이터 경로 호환은 repo root 실행 전제.
- git 미초기화 — `git lfs install` → `git init` 후 push.
