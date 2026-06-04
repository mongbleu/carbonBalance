---
description: 이번 세션의 변경사항을 프로젝트 context·memory 파일에 체계적으로 반영 (CLAUDE.md changelog · rules/references · memory/decisions · memory/knowledge · TASKS)
---

이번 세션의 **대화·생성/수정한 파일·내린 결정**을 검토해 아래 프로젝트 context 파일을 체계적으로 갱신하세요.
⚠ 본 프로젝트는 **git 저장소가 아닐 수 있음** → `git diff`/commit 대신 **세션 대화 + 현재 파일 상태**를 근거로 합니다. 추정 금지 — 세션에서 실제 일어난 변경만 기록.

먼저 `.claude/CLAUDE.md`와 `.claude/rules/*`를 로드해 기존 원칙·분할 구조를 확인한 뒤, 변경이 있는 항목만 갱신:

1. **`.claude/rules/changelog.md`** — 이번 세션의 *원칙/방법론 변경*을 1행 추가 (`일자 | 변경 | 근거`). identity·작업원칙(CLAUDE.md §1~3)은 실제로 바뀐 경우에만.
2. **`.claude/rules/references.md`** — 새로 만들거나 이동한 산출물·스크립트·폴더(예: `results/<version_tag>/`, 산정/지도 스크립트, 데이터 버전)를 카탈로그에 반영. `methodology.md`·`validation-signals.md`·`geospatial.md`·`outputs.md`는 해당 원칙이 바뀐 경우만.
3. **`memory/decisions/`** — 이번 세션에 내린 회계·집계·지도화 결정을 `YYYY-MM-DD_<topic>.md`로 기록(또는 기존 로그 갱신). 결정·근거·baseline 대비 영향(순배출 변동·정합도 등)·잔여 약점 포함.
4. **`memory/knowledge/`** — 새로 확립된 declarative 지식이 있을 때만 갱신: 용어→`domain_glossary.md`, 데이터 출처·단위·vintage→`data_sources.md`.
5. **`TASKS.md`** — 완료/신규/변경된 task 반영.

**규칙**
- 간결·일관 유지, 기존 분할 구조(`.claude/rules/`·`memory/`) 보존. 파일이 없으면 그 항목은 건너뜀(임의 생성 금지, 단 `memory/decisions/`의 신규 결정 로그는 생성 가능).
- 수지 정의·부문 경계·지침('96/'06)·집계·단위·경계도에 **critical 변화**가 있었다면, 결과 문서화 버전관리(orchestrator "결과 문서화 ⑤")도 트리거 대상인지 함께 점검 — 해당 시 `results/<version_tag>/{budget,accounting,eda,maps,validation}/` 중 변경분 재생성 필요 여부를 보고(자동 실행은 하지 말고 제안).
- 사용자 개인 auto-memory(`C:\Users\<user>\.claude\projects\...\memory\`)는 **별도 시스템** — 본 명령은 프로젝트 내 파일만 다룸.

마지막에 **무엇을·어디에 갱신했는지 표로 요약 보고**하고, 갱신하지 않은 항목은 그 사유(변경 없음)를 1줄로 명시하세요.