"""PostToolUse Bash hook — python 실행 후 data/*.xlsx long-format 스키마 점검.

이 프로젝트는 한글 헤더 long-format이 정본(영문화 강제 안 함).
점검 목적은 반대 — 흔한 실수 방지:
  (1) 단위(unit) 정보 부재  → methodology §2.5 단위 혼용 위험
  (2) long-format 키 컬럼(값/연도) 부재 → 스키마 깨짐
의도된 wide-format/예외는 ALLOWED_FILES 화이트리스트.
"""
import json, sys, time
from pathlib import Path

ALLOWED_FILES = set()   # 예외 파일명(점검 제외) 등록용

# long-format 키 컬럼 후보
VALUE_COLS = {"값", "value"}
YEAR_COLS = {"연도", "year"}
UNIT_HINTS = {"unit", "단위"}

def is_str(s):
    return isinstance(s, str)

try:
    data = json.load(sys.stdin)
except Exception:
    sys.exit(0)

cmd = (data.get("tool_input") or {}).get("command", "") or ""
if "python" not in cmd:
    sys.exit(0)

try:
    import openpyxl
except ImportError:
    sys.exit(0)

data_dir = Path("data")
if not data_dir.exists():
    sys.exit(0)

now = time.time()
warnings = []
for xlsx in data_dir.glob("*.xlsx"):
    if xlsx.name.startswith("_") or xlsx.name in ALLOWED_FILES:
        continue
    try:
        if now - xlsx.stat().st_mtime > 90:   # 최근 90초 내 수정분만
            continue
    except OSError:
        continue
    try:
        wb = openpyxl.load_workbook(xlsx, read_only=True, data_only=True)
        ws = wb.worksheets[0]
        row1 = next(ws.iter_rows(min_row=1, max_row=1, values_only=True), None)
        wb.close()
        if not row1:
            continue
        headers = {str(h).strip().lower() for h in row1 if is_str(h)}
        headers_raw = {str(h).strip() for h in row1 if is_str(h)}
        issues = []
        if not (VALUE_COLS & headers_raw):
            issues.append("값/value 컬럼 없음")
        if not (YEAR_COLS & headers_raw):
            issues.append("연도/year 컬럼 없음")
        if not any(any(h in c for h in UNIT_HINTS) for c in headers):
            issues.append("단위(unit) 컬럼 없음 → §2.5 단위 명시 권장(_metadata 또는 컬럼)")
        if issues:
            warnings.append(f"{xlsx.name}: " + " · ".join(issues))
    except Exception:
        continue

if warnings:
    msg = (
        "[data schema] data/*.xlsx 점검 (long-format·단위 권장):\n  "
        + "\n  ".join(warnings)
        + "\n의도된 예외면 .claude/hooks/check_data_schema.py의 ALLOWED_FILES에 추가."
    )
    sys.stdout.buffer.write(json.dumps({"systemMessage": msg}, ensure_ascii=False).encode("utf-8"))
