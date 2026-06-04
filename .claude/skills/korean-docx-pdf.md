---
name: korean-docx-pdf
description: Generate Korean-language documents (.docx) with proper 맑은 고딕 font tagging, then convert to PDF via LibreOffice headless. ReportLab + NotoSansCJK TTC combination is FORBIDDEN due to known compatibility failures. Use whenever producing Korean tables/figures/reports for the paper (note the canonical draft is HWP — export tables/figures as docx/PNG for insertion).
---

# 한국어 docx → PDF 산출 절차

> CLAUDE.md §outputs 5.3: "ReportLab + NotoSansCJK TTC 조합은 금지 (호환성 실패 이력)."
> 본 프로젝트 정본 논문은 **HWP**(`paper/본문/carbon_budget_map_v0.3.hwp`) — 표·그림은 docx/PNG로 산출 후 HWP에 삽입.

## 1. 표준 경로

```
python-docx (맑은 고딕, eastAsia 폰트 태깅) → LibreOffice headless 변환
```

절대 금지:
- ❌ ReportLab + CJK 폰트 (TTC 임베딩 실패)
- ❌ wkhtmltopdf / pdfkit (한국어 폰트 fallback 깨짐)

## 2. python-docx — 맑은 고딕 + eastAsia 태깅

```python
from docx import Document
from docx.oxml.ns import qn
from docx.shared import Pt

doc = Document()

def set_korean_font(run, size_pt=11):
    run.font.name = "맑은 고딕"
    rFonts = run._element.rPr.rFonts          # eastAsia 태깅이 핵심
    rFonts.set(qn('w:eastAsia'), '맑은 고딕')
    rFonts.set(qn('w:ascii'), '맑은 고딕')
    rFonts.set(qn('w:hAnsi'), '맑은 고딕')
    run.font.size = Pt(size_pt)

p = doc.add_paragraph()
set_korean_font(p.add_run("한국어 본문 텍스트"))
doc.save("output.docx")
```

핵심: `<w:rFonts w:eastAsia="맑은 고딕"/>` 태그가 docx XML에 들어가야 한국어에 맑은 고딕 적용됨.

## 3. LibreOffice headless 변환

```bash
libreoffice --headless --convert-to pdf output.docx --outdir ./
```

## 4. 검증 체크리스트

- [ ] 한국어 글자가 맑은 고딕으로 렌더링됨 (네모박스 없음)
- [ ] 표·헤더·페이지 번호 정상
- [ ] 영문·숫자 혼용 시에도 한국어 폰트 유지

## 5. 한국어 학술 산출물 추가 권고

- 인용 양식: KCI 표준 또는 APA
- 표 캡션: "표 1." / 그림 캡션: "그림 1." (지도는 출처·연도·vintage·단위·CRS 캡션 필수)
- 참고문헌은 한국어 → 영문 순 정렬

## 6. 지도(matplotlib) 한국어 폰트

```python
import matplotlib.pyplot as plt
plt.rcParams['font.family'] = 'Malgun Gothic'   # 맑은 고딕
plt.rcParams['axes.unicode_minus'] = False       # 음수 부호 깨짐 방지 (순배출 음수 주의)
```

## 7. 실패 시 대안

- docx 직접 전달 (사용자가 Word/HWP에서 PDF 저장)
- pandoc 시도 (CJK는 별도 옵션)

## 참조
- CLAUDE.md §outputs 5.3
- python-docx: https://python-docx.readthedocs.io/
