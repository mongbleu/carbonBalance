# -*- coding: utf-8 -*-
"""Deep inspection of EPSIS CSVs — dump EVERY distinct plant cell per fuel block,
all 신재생 sub-types, all company values, and the 총계/계 structure.
Output: UTF-8 file to Read (console mangles Korean to CP949).
"""
import glob, os
import pandas as pd

RAW = "data/raw/EPSIS"
OUT = "scripts/preprocess/_inspect_epsis2.txt"

# col index layout (verified from _inspect_epsis.txt):
# c0=회사, (1,2)(3,4)(5,6)(7,8)(9,10)(11,12)=(plant,gen) blocks, c13=총계
BLOCKS = {
    "수력": (1, 2),
    "석탄화력": (3, 4),
    "유류및가스화력": (5, 6),
    "내연력복합화력": (7, 8),
    "원자력": (9, 10),
    "신재생및기타": (11, 12),
}

lines = []
def p(*a):
    lines.append(" ".join(str(x) for x in a))

for f in sorted(glob.glob(os.path.join(RAW, "*.csv"))):
    df = pd.read_csv(f, encoding="cp949", header=None, dtype=str)
    p("=" * 70)
    p("FILE:", os.path.basename(f), "shape:", df.shape)
    p("  header row0:", " | ".join(str(x) for x in df.iloc[0].tolist()))
    p("  header row1:", " | ".join(str(x) for x in df.iloc[1].tolist()))
    body = df.iloc[2:].copy()
    # forward fill company in col0
    body[0] = body[0].ffill()
    p("  distinct col0 (회사명):")
    for v in body[0].dropna().unique():
        p("     ", repr(v))
    # per block, dump every distinct plant cell (non-empty, non-nan)
    for name, (pc, gc) in BLOCKS.items():
        vals = body[pc].dropna().map(lambda s: str(s).strip())
        vals = [v for v in vals if v and v.lower() != "nan" and v != '""']
        distinct = sorted(set(vals))
        p(f"  --- block {name} (plant col {pc}) distinct plant cells [{len(distinct)}] ---")
        for v in distinct:
            p("       ", repr(v))
    # rows where company is 타사/합계/소계 etc — what plant cells do they have?
    p("  --- rows with aggregate company names ---")
    for _, r in body.iterrows():
        c0 = str(r[0]).strip()
        if any(k in c0 for k in ["타사", "Others", "합계", "Total", "Subtotal", "자회사"]):
            cells = {name: str(r[pc]).strip() for name, (pc, gc) in BLOCKS.items()}
            p("       ", repr(c0), "->", cells)

with open(OUT, "w", encoding="utf-8") as fh:
    fh.write("\n".join(lines))
print("wrote", OUT)
