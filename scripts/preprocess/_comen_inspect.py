# -*- coding: utf-8 -*-
"""Inspect ONE comen PDF: page count + per-page table dump to a UTF-8 file."""
import sys, glob, os
from pathlib import Path
import pdfplumber

OUT = Path("scripts/preprocess")
RAW = "data/raw/CommunityEnergy"

def dump(pdf_path, out_path, max_pages=None):
    lines = []
    with pdfplumber.open(pdf_path) as pdf:
        n = len(pdf.pages)
        lines.append(f"FILE: {os.path.basename(pdf_path)}  pages={n}")
        rng = range(n) if max_pages is None else range(min(n, max_pages))
        for i in rng:
            pg = pdf.pages[i]
            tables = pg.extract_tables()
            txt = (pg.extract_text() or "")
            head = " | ".join(txt.split("\n")[:2])[:160]
            lines.append(f"\n===== PAGE {i+1}/{n}  tables={len(tables)}  text_head: {head}")
            for ti, t in enumerate(tables):
                lines.append(f"  -- table {ti}: rows={len(t)} cols={len(t[0]) if t else 0}")
                for r in t[:8]:
                    cells = [("" if c is None else str(c).replace("\n"," ")) for c in r]
                    lines.append("     " + " | ".join(cells)[:240])
    out_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"wrote {out_path}  ({len(lines)} lines)")

if __name__ == "__main__":
    target = sys.argv[1] if len(sys.argv) > 1 else "2025_2024"
    maxp = int(sys.argv[2]) if len(sys.argv) > 2 else None
    files = sorted(glob.glob(os.path.join(RAW, "*.pdf")))
    pdf = [f for f in files if target in os.path.basename(f)][0]
    dump(pdf, OUT / f"_comen_dump_{target}.txt", maxp)
