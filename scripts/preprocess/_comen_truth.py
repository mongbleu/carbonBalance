# -*- coding: utf-8 -*-
"""Ground-truth: pull the 부문 summary (계) for 전기/열 자체생산 from each edition,
   plus the 연도별 추이 table (생산량 by 지역난방/산업단지/병행), to validate stage1 sums."""
import glob, os, re
import pdfplumber

RAW="data/raw/CommunityEnergy"
CID={17:"0",18:"1",19:"2",20:"3",21:"4",22:"5",23:"6",24:"7",25:"8",26:"9",13:",",15:".",14:"-",1:""}
def dec(c):
    if c is None: return ""
    return "".join(CID.get(int(m),"?") for m in re.findall(r"\(cid:(\d+)\)",str(c)))
def num(s):
    s=str(s).replace(",","").replace('"',"").strip()
    if s in("","-","--","?"): return None
    try: return float(s)
    except: return None

out=[]
for f in sorted(glob.glob(os.path.join(RAW,"*.pdf"))):
    yr=re.search(r"_(\d{4})통계",os.path.basename(f)).group(1)
    out.append("="*40+f" YR {yr}")
    with pdfplumber.open(f) as pdf:
        for i,pg in enumerate(pdf.pages):
            txt=pg.extract_text() or ""
            cid = txt.count("(cid:")>50
            for tbl in pg.extract_tables() or []:
                if not tbl or not tbl[0]: continue
                head=" ".join(str(c) for c in tbl[0] if c)
                fc=str(tbl[0][0]).strip()
                # 부문 summary tables: firstcol 부문, header has 생산량
                if fc=="부문" and ("열생산량" in head or "전기생산량" in head):
                    met="열" if "열생산량" in head else "전기"
                    # find the '계' row
                    for r in tbl:
                        rc0 = dec(r[0]) if cid else str(r[0] or "")
                        if rc0.strip() in("계","소계","합계"):
                            vals=[num(dec(c) if cid else c) for c in r]
                            vals=[v for v in vals if v is not None]
                            out.append(f"  p{i+1} 부문계 [{met}] 계row vals={vals}")
                            break
                # 연도별 추이: 8 연도별 열생산량, 9 연도별 전기생산량
                if "열생산량(천Gcal)" in head or "전기생산량(천MWh)" in head:
                    met="열추이" if "열생산량" in head else "전기추이"
                    out.append(f"  p{i+1} {met} (연도별 추이표) rows={len(tbl)}")
open("scripts/preprocess/_comen_truth.txt","w",encoding="utf-8").write("\n".join(out))
print("done")
