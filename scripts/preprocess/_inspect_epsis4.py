# -*- coding: utf-8 -*-
"""2024 over-count diagnosis: dump the 신재생및기타 block (cols 11,12) full rows for
the 2024 file, and compare Σ(원자력 block) vs nuclear-named rows leaking into 신재생.
Also check what '한국수력원자력 KHNP' rows look like in 2024 (the export artifact)."""
import csv

f = "data/raw/EPSIS/HOME_발전·판매_발전량_회사별_2024.csv"
OUT = "scripts/preprocess/_inspect_epsis4.txt"
lines = []
def p(*a): lines.append(" ".join(str(x) for x in a))

with open(f, encoding="cp949", newline="") as fh:
    rows = list(csv.reader(fh))

def clean(s): return (s or "").replace("\x00","").strip().strip('"').strip()

company=None
p("ALL 2024 rows: col0 | (9)원자plant=(10)원자gen | (11)신재plant=(12)신재gen")
for r in rows[2:]:
    if len(r) < 14: r = r + [""]*(14-len(r))
    c0 = clean(r[0])
    if c0: company=c0
    p9, g9 = clean(r[9]), clean(r[10])
    p11, g11 = clean(r[11]), clean(r[12])
    if p9 or p11:
        p(f"  {company!r:30} | 원자: {p9!r:14}={g9:>16} | 신재: {p11!r:14}={g11:>16}")

with open(OUT, "w", encoding="utf-8") as fh:
    fh.write("\n".join(lines))
print("wrote", OUT)
