"""PreToolUse Write|Edit hook — results/v*_*/ 불변 스냅샷(§outputs 5.3) 보호."""
import json, sys, re

try:
    data = json.load(sys.stdin)
except Exception:
    sys.exit(0)

fp = (data.get("tool_input") or {}).get("file_path", "") or ""
fp_norm = fp.replace("\\", "/")

if not re.search(r"(?:^|/)results/v\d+\.\d+_\d{8}_[^/]+/", fp_norm):
    sys.exit(0)

reason = (
    "§outputs 5.3 immutable snapshot 보호: results/v*_*/ 폴더는 수정 금지. "
    "변경이 필요하면 versioning.py로 새 버전 폴더(v<N.M+1>_<YYYYMMDD>_<slug>) snapshot 생성. "
    "(snapshot 직후 정정 등 예외는 사용자 승인 후 일시 해제)"
)
sys.stdout.buffer.write(json.dumps({
    "hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "deny",
        "permissionDecisionReason": reason,
    }
}, ensure_ascii=False).encode("utf-8"))
