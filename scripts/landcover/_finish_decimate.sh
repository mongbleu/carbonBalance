#!/usr/bin/env bash
# 2020/2021 land-cover via DECIMATED read (process the 1 m EPSG:5186 raster at 5 m in one
# pass — no warp). 5m matches 1m within ~0.05% (validated). Then fix_class_names + 2nd-stage.
set -u
cd /e/Yuujeong/CarbonBalance
source scripts/landcover/_env.sh
L=data/processed/landcover; SRC=data/interim/lc_src
FIN="$L/_finish_decimate.log"
say(){ echo "[$(date +%T)] $*" | tee -a "$FIN"; }
rm -f "$L"/*_2020_TEST.csv "$L"/*_2020_TEST.txt "$L/_test5m.log" 2>/dev/null

for y in 2020 2021; do
  say "pipeline ${y} (1m raster, decimate 5 -> 5m) ..."
  "$GEOPY" scripts/landcover/preprocess_landcover_raster.py "$y" \
      "$SRC/LC${y}_withborder.tif" --decimate 5 > "$L/_run_${y}.log" 2>&1
  echo "EXIT_${y}=$?" >> "$L/_run_${y}.log"
  say "  ${y} pipeline rc=$(grep -o 'EXIT_'"${y}"'=[0-9]*' "$L/_run_${y}.log" | tail -1) -> fix_class_names"
  "$GEOPY" scripts/landcover/fix_class_names.py "$y" >> "$L/_run_${y}.log" 2>&1
  say "  ${y} done; coverage: $(grep -o 'coverage Sigma_land/admin: [0-9.]*%' "$L/_run_${y}.log" | tail -1)"
done

say "second-stage landuse reclassification (all years) ..."
"$GEOPY" scripts/landcover/apply_landuse_reclass.py > "$L/_landuse_reclass.log" 2>&1 \
  && say "  reclass done" || say "  reclass FAILED (see _landuse_reclass.log)"
say "ALL DECIMATE FINISH DONE"
