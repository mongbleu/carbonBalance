"""Merge carbonBalance (analysis) + 탄소수지논문 (writing) → E:\\CarbonBalance.

COPIES into the new directory (originals untouched) so the result can be verified
before the originals are deleted. English top-level folders; data filenames kept as-is
(notebooks reference them). Excludes .git, caches, stale locks, prior migration artifacts.

Run:  python scripts/migrate_merge.py
"""
from __future__ import annotations

import csv
import shutil
from pathlib import Path

C = Path(r"E:\3_Code\carbonBalance")          # analysis source
P = Path(r"E:\5_개인연구\탄소수지논문")          # writing source (already partly organized)
DST = Path(r"E:\CarbonBalance")               # new merged repo

IGNORE = shutil.ignore_patterns(
    ".git", "__pycache__", ".ipynb_checkpoints", ".migration", "*.sr.lock", "~$*"
)

manifest: list[tuple[str, str, str]] = []


def _tally(path: Path) -> tuple[int, int]:
    if path.is_file():
        return 1, path.stat().st_size
    n = b = 0
    for p in path.rglob("*"):
        if p.is_file():
            n += 1
            b += p.stat().st_size
    return n, b


def copy_file(src: Path, dst_dir: Path) -> None:
    if not src.exists():
        manifest.append((str(src), str(dst_dir), "MISSING"))
        return
    dst_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst_dir / src.name)
    manifest.append((str(src), str(dst_dir / src.name), "FILE"))


def copy_glob(src_dir: Path, pattern: str, dst_dir: Path) -> None:
    for f in sorted(src_dir.glob(pattern)):
        if f.is_file():
            copy_file(f, dst_dir)


def copy_tree(src: Path, dst: Path) -> None:
    if not src.exists():
        manifest.append((str(src), str(dst), "MISSING_DIR"))
        return
    shutil.copytree(src, dst, ignore=IGNORE, dirs_exist_ok=True)
    n, b = _tally(dst)
    manifest.append((str(src), str(dst), f"TREE n={n} bytes={b}"))


def main() -> None:
    DST.mkdir(parents=True, exist_ok=True)

    # ---- ANALYSIS: from carbonBalance ----
    # notebooks → src/ ; loose outputs in src/ → output/{figures,maps} ; loose csv → data/
    copy_glob(C / "src", "*.ipynb", DST / "src")
    copy_glob(C / "src", "*.png", DST / "output" / "figures")
    copy_glob(C / "src", "*.html", DST / "output" / "maps")
    copy_glob(C / "src", "*.csv", DST / "data")
    # data (flat files + boundary2024/2025) → data/  (Korean filenames kept)
    copy_tree(C / "data", DST / "data")
    # result → output/results ; fig → output/figures
    copy_tree(C / "result", DST / "output" / "results")
    copy_tree(C / "fig", DST / "output" / "figures")
    # conda env → environment.yml
    copy_file(C / "myenv_clean.yml", DST)
    if (DST / "myenv_clean.yml").exists():
        (DST / "myenv_clean.yml").rename(DST / "environment.yml")

    # ---- ANALYSIS DATA from 탄소수지논문 (preserve raw/ + processed/ substructure) ----
    copy_tree(P / "data" / "raw", DST / "data" / "raw")
    copy_tree(P / "data" / "processed", DST / "data" / "processed")
    copy_file(P / "data" / "README.md", DST / "data")

    # ---- python package skeleton → src/carbon_budget ----
    copy_tree(P / "carbon_budget", DST / "src" / "carbon_budget")

    # ---- WRITING → paper/ (KR/EN ok) ----
    copy_glob(P / "reports" / "manuscript", "*.hwp", DST / "paper" / "본문")
    copy_file(P / "reports" / "study_presentation.pptx", DST / "paper")
    copy_tree(P / "references", DST / "paper" / "references")
    for sub in ("figure", "key_results"):
        (DST / "paper" / sub).mkdir(parents=True, exist_ok=True)
        (DST / "paper" / sub / ".gitkeep").touch()

    # ---- INFRA ----
    copy_tree(P / ".claude", DST / ".claude")
    copy_tree(P / "memory", DST / "memory")
    copy_tree(P / "tests", DST / "tests")
    copy_tree(P / "archive", DST / "archive")      # legacy (git-ignored)
    copy_file(P / "TASKS.md", DST)
    copy_file(P / "Makefile", DST)
    # carry this migration script + the earlier reorg script for provenance
    copy_glob(P / "scripts", "*.py", DST / "scripts")

    # ---- placeholders ----
    for d in ["data/interim", "output/models", "notebooks"]:
        (DST / d).mkdir(parents=True, exist_ok=True)
        (DST / d / ".gitkeep").touch()

    # ---- manifest ----
    mdir = DST / ".migration"
    mdir.mkdir(exist_ok=True)
    with (mdir / "merge_manifest.csv").open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["src", "dst", "status"])
        w.writerows(manifest)

    n, b = _tally(DST)
    print(f"DST = {DST}")
    print(f"total copied: {n} files, {b/1e9:.2f} GB")
    for s in manifest:
        if "MISSING" in s[2]:
            print("  !!", s)


if __name__ == "__main__":
    main()
