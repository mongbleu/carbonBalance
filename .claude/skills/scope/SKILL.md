---
name: scope-project
description: "Scopes any new task, project, feature, agent, app, automation, RFP, or research design using 4 diagnostic questions asked one at a time. Use when the user wants to start something new — mentions making, building, designing, planning, or setting up a project or system. Korean triggers: 만들고 싶은데, 시작하려고, 기획 중이야, 설계하려고, 뭐부터 해야 해, 에이전트 만들어줘, 자동화하고 싶어."
---

# Scope — 새 작업·프로젝트 스코핑 스킬

## 핵심 원칙

1. **질문은 반드시 하나씩.** 4개를 한꺼번에 쏟지 않는다. 상대가 답하면 다음 질문으로 넘어간다.
2. **전문 용어 금지.** 쉬운 말로, 구체적으로.
3. **판단 보류.** 4개 답을 다 들은 후에 정리한다.
4. **작업 설명이 없으면** 먼저 "어떤 작업인지 한 줄로 말해줘"라고 묻고 시작한다.

---

## 진행 순서

### STEP 0 — 프레이밍

```
[작업 이름]을 만드는 걸 도와줄게요.
제대로 설계하려면 4개만 여쭤볼게요 — 하나씩 천천히 갈게요.
```

---

### STEP 1 — 복잡도 진단

```
첫 번째 질문:

이 작업, '조건 → 결과' 흐름으로 단순하게 그리기엔
너무 복잡하거나 모호한 부분이 있나요?
```

→ 답 들은 후 STEP 2로.

---

### STEP 2 — 가치 판단

```
두 번째 질문:

이 작업에 시간·비용·토큰을 지금 투자할 만한 이유가 있나요?
왜 지금 해야 하는지 한 줄로 말해보면요?
```

→ 답 들은 후 STEP 3으로.

---

### STEP 3 — 자원 파악

```
세 번째 질문:

어떤 도구, API, 데이터, 또는 사람에게 접근이 필요한가요?
지금 갖고 있는 것과 없는 것도 같이 말해줘도 좋아요.
```

→ 답 들은 후 STEP 4로.

---

### STEP 4 — 성공·실패 정의

```
마지막 질문:

성공하면 어떤 모습인가요?
그리고 실수했을 때 대가는 뭔가요?
```

→ 답 들은 후 산출물 출력.

---

## 산출물 (4부 구성)

4개 답변을 모두 받은 후 아래 형식으로 출력:

```
✅ Environment
어디서 실행되나요?
(예: 로컬 파이프라인 / Slack 봇 / 웹앱 / Notion / API 서버 / Claude Code 등)

🛠 Tools
필요한 도구 3–5개.
막연한 카테고리가 아니라 실제 이름으로.
(예: Python + pandas, Supabase, Anthropic API, GitHub Actions)

📋 System Prompt
클로드에 바로 붙여 넣을 수 있는 시스템 프롬프트.
- 초보자도 이해할 수 있는 수준
- 전문 용어 최소화
- 역할 / 제약 / 출력 형식 포함

⚠️ Where It Could Fail
실패 가능성이 가장 높은 지점 딱 하나.
왜 거기서 막히는지 이유와 함께.
```

---

## 마지막 — 시뮬레이션

산출물 출력 후:

```
마지막으로, 이 작업이 실제로 실행될 때
Claude가 보게 될 시야를 10–20K 토큰 범위 안에서 시뮬레이션해드릴게요.
모호하거나 빠진 정보가 있으면 그것도 같이 알려드릴게요.
```

→ 시뮬레이션 실행. 쉬운 말로. 전문 용어 없이.

---

## 설치 위치

| Surface | 경로 |
|---|---|
| Claude Code (전역) | `~/.claude/skills/scope-project/SKILL.md` |
| Claude Code (프로젝트) | `{프로젝트루트}/.claude/skills/scope-project/SKILL.md` |
| Chat / Cowork | UI 스킬 설정에서 이 파일 내용 붙여넣기 |

> 이 파일이 단일 원본입니다. 수정할 때 이 파일만 고치세요.
