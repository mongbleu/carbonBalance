"""One-off workspace reorganization → GitHub-ready research layout (English names).

Moves/renames the original Korean-named files into a Cookiecutter-Data-Science
style structure. Fully reversible: writes .migration/manifest.csv and
.migration/undo_reorganize.py. Nothing is deleted or overwritten (existing
targets are skipped).

Run from repo root:  python scripts/reorganize_workspace.py
"""
from __future__ import annotations
import csv
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MIG = ROOT / ".migration"
LOCKS = MIG / "stale_locks"

# 17 시·도 → romanized
REGION = {
    "서울": "seoul", "부산": "busan", "대구": "daegu", "인천": "incheon",
    "광주": "gwangju", "대전": "daejeon", "울산": "ulsan", "세종": "sejong",
    "경기": "gyeonggi", "강원": "gangwon", "충북": "chungbuk", "충남": "chungnam",
    "전북": "jeonbuk", "전남": "jeonnam", "경북": "gyeongbuk", "경남": "gyeongnam",
    "제주": "jeju",
}

# Explicit moves: (src relative to ROOT, dst relative to ROOT)
MOVES: list[tuple[str, str]] = [
    # processed canonical datasets
    ("data/광역_연료기준_전체연도_총배출_순배출_LULUC산림지.xlsx",
     "data/processed/metro_emissions_removals_net_by_fuel.xlsx"),
    ("data/기초_연료기준_전체연도_총배출_순배출_LULUC산림지.xlsx",
     "data/processed/municipal_emissions_removals_net_by_fuel.xlsx"),
    # national inventory (raw)
    ("data/★국가 온실가스 인벤토리(1990_2023)('06지침).xlsx",
     "data/raw/national_inventory/national_ghg_inventory_1990_2023_ipcc2006.xlsx"),
    ("data/★국가 온실가스 인벤토리(1990_2023)('96지침).xlsx",
     "data/raw/national_inventory/national_ghg_inventory_1990_2023_ipcc1996.xlsx"),
    ("data/★국가 온실가스 인벤토리(1990_2023)('96, '06지침).zip",
     "data/raw/national_inventory/national_ghg_inventory_1990_2023_ipcc1996_2006.zip"),
    # regional 2025 zip
    ("data/0. 2025 지역 온실가스 통계.zip",
     "data/raw/regional_ghg_2025/regional_ghg_statistics_2025.zip"),
    # references
    ("ref/[MOIS, 2024]2025년 지방자치단체 행정구역 및 인구 현황.pdf",
     "references/mois_2024_local_admin_districts_population.pdf"),
    # manuscript + presentation
    ("기변-탄소수지지도_v0.3.hwp", "reports/manuscript/carbon_budget_map_v0.3.hwp"),
    ("기변-탄소수지지도_v0.2.hwp", "reports/manuscript/carbon_budget_map_v0.2.hwp"),
    ("study.pptx", "reports/study_presentation.pptx"),
    # archive (legacy)
    ("과거자료/CarbonBalance.zip", "archive/carbon_balance.zip"),
    ("과거자료/output_emi+bal.zip", "archive/output_emi_bal.zip"),
    ("과거자료/output_emi+bal", "archive/output_emi_bal"),
    ("과거자료/탄소수지논문.zip", "archive/carbon_budget_paper.zip"),
    ("과거자료/탄소수지논문", "archive/carbon_budget_paper"),
]

# 17 regional statistics workbooks: "N. 2025 지역 온실가스 통계_<kor>.xlsx"
for src in sorted((ROOT / "data").glob("*. 2025 지역 온실가스 통계_*.xlsx")):
    num = src.name.split(".", 1)[0].zfill(2)
    kor = src.stem.rsplit("_", 1)[-1]
    eng = REGION.get(kor, kor)
    MOVES.append((f"data/{src.name}",
                  f"data/raw/regional_ghg_2025/regional_ghg_2025_{num}_{eng}.xlsx"))

# boundary shapefile companion sets (rename basename, keep companions together)
for oldbase, newbase in [("광역-GIR-2024", "metro_gir_2024"),
                         ("기초-GIR-2024", "municipal_gir_2024")]:
    for comp in sorted(ROOT.glob(f"{oldbase}.*")):
        if ".sr.lock" in comp.name:
            continue  # stale ArcGIS locks handled separately
        newname = comp.name.replace(oldbase, newbase, 1)
        MOVES.append((comp.name, f"data/raw/boundaries/{newname}"))


def main() -> None:
    MIG.mkdir(exist_ok=True)
    LOCKS.mkdir(exist_ok=True)
    rows = []

    # 1) move/rename
    for src_rel, dst_rel in MOVES:
        src, dst = ROOT / src_rel, ROOT / dst_rel
        if not src.exists():
            rows.append((src_rel, dst_rel, "MISSING"))
            continue
        if dst.exists():
            rows.append((src_rel, dst_rel, "SKIPPED_EXISTS"))
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(src), str(dst))
        rows.append((src_rel, dst_rel, "MOVED"))

    # 2) park stale ArcGIS .sr.lock files (reversible, not deleted)
    for lock in sorted(ROOT.glob("*.sr.lock")):
        dst = LOCKS / lock.name
        if dst.exists():
            continue
        shutil.move(str(lock), str(dst))
        rows.append((lock.name, f".migration/stale_locks/{lock.name}", "PARKED_LOCK"))

    # 3) remove now-empty source dirs
    for d in ["ref", "과거자료"]:
        p = ROOT / d
        if p.is_dir() and not any(p.iterdir()):
            p.rmdir()
            rows.append((d + "/", "", "RMDIR_EMPTY"))

    # 4) manifest
    manifest = MIG / "manifest.csv"
    with manifest.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["src", "dst", "status"])
        w.writerows(rows)

    # 5) undo script
    undo = MIG / "undo_reorganize.py"
    undo.write_text(
        '"""Undo workspace reorganization. Run: python .migration/undo_reorganize.py"""\n'
        "import csv, shutil\n"
        "from pathlib import Path\n"
        "ROOT = Path(__file__).resolve().parent.parent\n"
        "rows = list(csv.DictReader((ROOT/'.migration'/'manifest.csv').open(encoding='utf-8-sig')))\n"
        "for r in reversed(rows):\n"
        "    if r['status'] not in ('MOVED','PARKED_LOCK'):\n"
        "        continue\n"
        "    src, dst = ROOT/r['src'], ROOT/r['dst']\n"
        "    if dst.exists() and not src.exists():\n"
        "        src.parent.mkdir(parents=True, exist_ok=True)\n"
        "        shutil.move(str(dst), str(src))\n"
        "        print('restored', r['src'])\n"
        "print('undo complete')\n",
        encoding="utf-8",
    )

    n = {s: sum(1 for *_, st in rows if st == s) for s in
         {"MOVED", "PARKED_LOCK", "SKIPPED_EXISTS", "MISSING", "RMDIR_EMPTY"}}
    print(f"manifest: {manifest}")
    print(f"summary : {n}")
    for src_rel, dst_rel, st in rows:
        if st in ("MISSING", "SKIPPED_EXISTS"):
            print(f"  {st}: {src_rel}")


if __name__ == "__main__":
    main()
