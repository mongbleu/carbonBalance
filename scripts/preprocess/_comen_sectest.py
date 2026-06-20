# -*- coding: utf-8 -*-
import glob, os, re
import pdfplumber
RAW="data/raw/CommunityEnergy"
SEC_PATTERNS = [
    ("region", r"지역냉난방\s*부문"), ("region", r"\(2\)\s*지역냉난방"),
    ("industrial", r"산업단지\s*부문"), ("industrial", r"\(3\)\s*산업단지"),
    ("parallel", r"병행\s*부문"), ("parallel", r"\(4\)[^\n]*병행"),
]
out=[]
for f in sorted(glob.glob(os.path.join(RAW,"*.pdf"))):
    yr=re.search(r"_(\d{4})통계",os.path.basename(f)).group(1)
    if yr=="2021":
        out.append(f"YR {yr} (CID — skip text test)"); continue
    out.append("="*45+f" YR {yr}")
    with pdfplumber.open(f) as pdf:
        for i,pg in enumerate(pdf.pages):
            txt=pg.extract_text() or ""
            if "생산량" not in txt: continue
            tabs=pg.extract_tables() or []
            isop=any((t and str(t[0][0])=="번호" and any("생산량" in " ".join(str(c) for c in (r or []) if c) for r in t[:3])) for t in tabs)
            if not isop: continue
            sects=set()
            for sec,pat in SEC_PATTERNS:
                if re.search(pat,txt): sects.add(sec)
            metric="E" if "전기생산량" in txt else ("H" if "열생산량" in txt else "?")
            L2=txt.split("\n")[1][:32] if len(txt.split("\n"))>1 else ""
            out.append(f"  p{i+1} {metric} sect={sorted(sects) or '0'}  L2={L2!r}")
open("scripts/preprocess/_comen_sectest.txt","w",encoding="utf-8").write("\n".join(out))
print("done")
