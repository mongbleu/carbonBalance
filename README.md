# CarbonBalance

Classifying South Korean regions by their **carbon balance** — subnational greenhouse-gas
emissions, LULUCF forest removals, and **net carbon budget** — and mapping the result.
Combines an emissions/removals inventory pipeline with multilevel clustering of em-dong (읍면동)
units, on GIR administrative boundaries.

This repository merges the **analysis** (code + data) and the **paper writing** workspace.
Only the analysis (code + data) is published to GitHub; `paper/` is kept local (git-ignored).

## Layout

```
.
├── src/                  analysis code
│   ├── *.ipynb           archived research notebooks (clustering · mapping)
│   └── emission_model/   clean rebuilt Ridge emission-downscaling model (utils.py + 01/02/03 notebooks)
├── data/                 inputs (Korean filenames kept; notebooks reference them)
│   ├── *.xlsx,*.csv,*_BLG.shp   balance tables, cleaned emd, boundary shapefiles
│   ├── boundary2024/ boundary2025/
│   ├── raw/             GHG inventory & GIR-2024 boundaries (regional_ghg_2025, national_inventory, boundaries)
│   └── processed/       canonical long-format budget tables (metro / municipal)
├── output/               generated artifacts
│   ├── figures/          PNG figures
│   ├── results/          clustered CSV + shapefiles (large .shp git-ignored)
│   └── maps/             interactive HTML maps (git-ignored, ~0.6 GB each)
├── model/ notebooks/     (placeholders)
├── tests/  scripts/      smoke tests · migration/reorg utilities
├── .claude/  memory/     Claude Code agent team + project knowledge
├── env.yaml             conda env `myenv` (full ML + geo stack via conda-forge)
├── pyproject.toml  requirements.txt  Makefile
└── paper/                ✋ writing workspace — git-ignored, KR/EN
    ├── 본문/             manuscript (HWP drafts)
    ├── figure/           paper figures
    ├── key_results/      key result tables/exports
    └── references/       reference material (MOIS admin/population, literature)
```

## Setup

```bash
conda env create -f env.yaml          # creates the 'myenv' env (ML + geo stack)
conda activate carbonBalance
# (pip-only fallback for deps: pip install -r requirements.txt — gdal/rasterio may need system libs)
git lfs install                        # data is tracked via Git LFS (.gitattributes)

# emission-downscaling model: run src/emission_model/01 → 02 → 03 (see its README)
```

## Data & methods

- **Net budget**: `net = gross − removals(LULUCF forest)`; removals negative.
- **Units**: Gg CO₂eq (= kt). *Source-value unit to be verified.*
- **CRS**: GIR-2024 boundaries are **EPSG:5179** (Korea 2000 / UTM-K); confirmed from `.prj`.
- Inventory provenance & the original↔English filename map: `data/README.md`.

## Notes

- `paper/`, `archive/`, large derived outputs (`output/maps/`, big `output/results/*.shp`) are git-ignored.
- Notebooks use relative `data/...` paths (run with the repo root as working directory).
- A Claude Code agent team lives in `.claude/` (see `.claude/CLAUDE.md`).
- This project merges the former `E:\3_Code\carbonBalance` (analysis) and
  `E:\5_개인연구\탄소수지논문` (writing); merge manifest in `.migration/merge_manifest.csv`.
