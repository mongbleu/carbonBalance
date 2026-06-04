"""PostToolUse Bash hook — 탄소수지 산정/지도 스크립트 실행 후 §outputs 5.3 snapshot 알림."""
import json, sys, re

try:
    data = json.load(sys.stdin)
except Exception:
    sys.exit(0)

cmd = (data.get("tool_input") or {}).get("command", "") or ""
# 산정·정합화·지도화 스크립트 패턴 (필요 시 보강)
pat = r"python\s+[^\s|;&]*(?:net_budget|build_budget|compute_\w+|accounting\w*|reconcile\w*|choropleth\w*|render_\w*map|make_\w*map|build_map\w*)\.py"
if not re.search(pat, cmd, re.IGNORECASE):
    sys.exit(0)

msg = (
    "[§outputs 5.3] 산정/지도 스크립트 실행 감지.\n"
    "결과(순배출·지도)가 변경되었다면 versioning.py로 snapshot 만들기:\n"
    "  python versioning.py snapshot v<N.M>_<YYYYMMDD>_<slug> '<note>' "
    "--files results/<tag>/budget/net_budget_v*.xlsx results/<tag>/maps/*.png <script.py>\n"
    "(변경 없음 / 디버그 실행이면 무시)"
)
sys.stdout.buffer.write(json.dumps({"systemMessage": msg}, ensure_ascii=False).encode("utf-8"))
