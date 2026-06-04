---
name: excel-edit-safety
description: Safe procedure for editing Excel sheets (.xlsx) via openpyxl — row number verification, backup, lock-file handling, atomic edits. Use whenever modifying multiple cells in an Excel file, especially the large regional GHG workbooks (수십 MB) or after a previous round of editing when row offsets are unfamiliar.
---

# Excel 편집 안전 절차

> 교훈(이식): 대형 xlsx 편집 시 row 번호 오인으로 엉뚱한 행에 값을 쓰거나 행을 중복 삭제하는 사고가 잦다. 본 프로젝트의 지역 통계 xlsx는 수 MB~수십 MB·수만 행 → 더욱 위험. 본 skill은 그 실수를 막기 위한 표준 절차.

## 1. 시작 전 — 항상 백업

```bash
cp target.xlsx target.backup_$(date +%Y%m%d).xlsx
```

- 백업 파일명에 날짜 포함. 같은 날 여러 번이면 timestamp 추가 (`_HHMM`)
- 대형 파일은 백업 시간이 걸림 — 인내. 백업 없이 작업 금지

## 2. Row 번호 실측 — 시각적 카운팅 금지

`ws.iter_rows()` 출력을 시각적으로 세지 말 것. 빈 행이 포함/제외되어 offset이 어긋난다.

```python
for r in range(1, ws.max_row + 1):
    name = ws.cell(row=r, column=KEY_COL).value
    if name:
        print(f"R{r}: {name}")
```

- 변경 대상 row 번호를 **수정 직전에** 한 번 더 확인
- header row 위치를 명시적으로 알아둘 것
- ⚠ long-format(수만 행) 파일은 행 단위 편집보다 **pandas로 읽어 필터·변환 후 새 파일로 저장**이 안전 (in-place 셀 편집 지양)

## 3. Lock 파일 처리

Excel/GIS가 파일을 열어두면 `~$filename.xlsx`(Excel) 또는 `*.lock`(GIS) 생성.

```bash
ls -la "~\$target.xlsx" 2>&1 | head -2
```

- Lock 존재 시 **사용자에게 닫기 요청**. 백그라운드 EXCEL.EXE/ArcGIS 프로세스 잔존 가능 → 작업관리자 확인 안내
- FUSE/네트워크 드라이브에서 `rm`이 "Operation not permitted" 가능 — 강제 삭제 금지

## 4. 변경 적용 — Atomic Block

```python
wb = openpyxl.load_workbook(path)
ws.cell(row=R, column=C).value = new_value
# ... 모든 변경 한 번에
wb.save(path)  # PermissionError 가능
```

- 변경 후 즉시 verify (다시 load → 값 재확인)
- PermissionError 시 변경 내용을 별도 변수에 보존 후 retry

## 5. Verification 단계

```python
for r in modified_rows:
    print(f"R{r}: {ws.cell(row=r, column=KEY_COL).value}")

seen = {}
for r in range(...):
    name = ws.cell(row=r, column=KEY_COL).value
    if name: seen.setdefault(name, []).append(r)
dups = {k: v for k, v in seen.items() if len(v) > 1}
```

- 의도하지 않은 중복·삭제·shift 없는지 확인
- 행 삭제 시 max_row가 자동 축소되지 않을 수 있음(openpyxl) — 값 기반 확인

## 6. 실패 시 즉시 복원

```bash
cp target.backup_YYYYMMDD.xlsx target.xlsx
```

- 잘못 적용 발견 시 **추가 작업 전에** 백업 복원. 부분 정정보다 완전 복원 후 재시작이 안전

## 7. 흔한 실패 패턴

- **시각적 row 카운팅** → 빈 행 offset 오인
- **delete_rows 후 max_row 잔존**
- **Lock 파일 무시하고 write** → PermissionError + 작업 손실
- **백업 안 만들고 작업** → 회복 불가
- **수만 행 long-format을 셀 단위 편집** → 느림·오류 → pandas 변환 권장
