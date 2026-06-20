# -*- coding: utf-8 -*-
"""Verify: within each metric block, operator 번호 restarts at 1 per section.
   Dump the sequence of (번호 of first/last data row) for each per-operator production table."""
import glob, os, re
import pdfplumber

RAW="data/raw/CommunityEnergy"

def is_op_table(t):
    if not t or not t[0]: return False
    if str(t[0][0]).strip()!="번호": return False
    head=" ".join(" ".join(str(c) for c in (r or []) if c) for r in t[:3])
    return "생산량" in head

def metric_of(t):
    head=" ".join(" ".join(str(c) for c in (r or []) if c) for r in t[:3])
    if "전기생산량" in head: return "E"
    if "열생산량" in head: return "H"
    return "?"

def data_rows(t):
    """rows whose first cell is an integer 번호."""
    out=[]
    for r in t:
        c0=str(r[0]).strip() if r and r[0] is not None else ""
        if re.fullmatch(r"\d+", c0):
            out.append(int(c0))
    return out

out=[]
for f in sorted(glob.glob(os.path.join(RAW,"*.pdf"))):
    yr=re.search(r"_(\d{4})통계",os.path.basename(f)).group(1)
    if yr=="2021": out.append(f"YR {yr} CID-skip"); continue
    out.append("="*40+f" YR {yr}")
    with pdfplumber.open(f) as pdf:
        for i,pg in enumerate(pdf.pages):
            if i+1>85: break
            for ti,t in enumerate(pg.extract_tables() or []):
                if is_op_table(t):
                    nums=data_rows(t)
                    if nums:
                        out.append(f"  p{i+1}t{ti} {metric_of(t)} 번호 {nums[0]}..{nums[-1]} (n={len(nums)})")
open("scripts/preprocess/_comen_numtest.txt","w",encoding="utf-8").write("\n".join(out))
print("done", len(out), "lines")
