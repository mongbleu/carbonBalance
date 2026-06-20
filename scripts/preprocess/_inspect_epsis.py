# -*- coding: utf-8 -*-
"""Inspect EPSIS 회사별 발전량 CSVs — encoding, columns, head, unique companies."""
import glob, io, os
import pandas as pd

OUT = io.StringIO()
def w(*a): OUT.write(" ".join(str(x) for x in a) + "\n")

files = sorted(glob.glob("data/raw/EPSIS/*.csv"))
w("FILES:", files)

def read_any(f):
    for enc in ("cp949", "euc-kr", "utf-8-sig", "utf-8"):
        try:
            df = pd.read_csv(f, encoding=enc, header=None, dtype=str)
            return df, enc
        except Exception as e:
            last = e
    raise last

all_companies = set()
for f in files:
    df, enc = read_any(f)
    w("\n" + "=" * 70)
    w("FILE:", os.path.basename(f), "| enc:", enc, "| shape:", df.shape)
    w("--- first 8 rows (raw, all cols) ---")
    for i in range(min(8, len(df))):
        cells = [("" if pd.isna(df.iat[i, j]) else str(df.iat[i, j])) for j in range(df.shape[1])]
        w(f"  r{i}: " + " | ".join(cells))
    w("--- last 3 rows ---")
    for i in range(max(0, len(df) - 3), len(df)):
        cells = [("" if pd.isna(df.iat[i, j]) else str(df.iat[i, j])) for j in range(df.shape[1])]
        w(f"  r{i}: " + " | ".join(cells))
    # heuristically, company names likely in col 0 after header rows
    col0 = [str(df.iat[i, 0]) for i in range(len(df)) if pd.notna(df.iat[i, 0])]
    all_companies.update(col0)

w("\n" + "=" * 70)
w("UNION of col0 values across files (candidate 회사명), count:", len(all_companies))
for c in sorted(all_companies):
    w("  -", c)

open("scripts/preprocess/_inspect_epsis.txt", "w", encoding="utf-8").write(OUT.getvalue())
print("WROTE scripts/preprocess/_inspect_epsis.txt", len(OUT.getvalue()), "chars")
