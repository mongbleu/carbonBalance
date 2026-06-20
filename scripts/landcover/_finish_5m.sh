#!/usr/bin/env bash
# Finisher: wait for the gpkg-2024 run to end, then (on freed resources, no contention)
# warp LC2020/LC2021 -> 5m, run the raster pipeline, fix_class_names, and the 2nd-stage
# landuse reclassification for all years. Sequential = reliable.
set -u
cd /e/Yuujeong/CarbonBalance
source scripts/landcover/_env.sh
WARP="/c/Users/user/anaconda3/envs/geo-cbh/Library/bin/gdalwarp.exe"
L=data/processed/landcover
SRC=data/interim/lc_src
FIN="$L/_finish_5m.log"
say(){ echo "[$(date +%T)] $*" | tee -a "$FIN"; }

say "waiting for gpkg-2024 to finish ..."
until grep -qE 'EXIT_2024|] DONE' "$L/_run_2024.log" 2>/dev/null; do sleep 15; done
say "gpkg-2024 finished -> fix_class_names 2024"
"$GEOPY" scripts/landcover/fix_class_names.py 2024 >> "$L/_run_2024.log" 2>&1 && say "  2024 fixed" || say "  2024 fix FAILED"

for y in 2020 2021; do
  say "warp LC${y} -> 5m near ..."
  "$WARP" -overwrite -tr 5 5 -r near -srcnodata 65535 -dstnodata 65535 \
    -co TILED=YES -co COMPRESS=LZW -co BIGTIFF=YES -multi -wo NUM_THREADS=ALL_CPUS \
    "$SRC/LC${y}_withborder.tif" "$SRC/LC${y}_5m.tif" > "$L/_warp_${y}.log" 2>&1
  say "  warp ${y} rc=$? size=$(stat -c %s "$SRC/LC${y}_5m.tif" 2>/dev/null)"
  say "pipeline ${y} (5m) ..."
  "$GEOPY" scripts/landcover/preprocess_landcover_raster.py "$y" "$SRC/LC${y}_5m.tif" > "$L/_run_${y}.log" 2>&1
  echo "EXIT_${y}=$?" >> "$L/_run_${y}.log"
  say "  pipeline ${y} done -> fix_class_names ${y}"
  "$GEOPY" scripts/landcover/fix_class_names.py "$y" >> "$L/_run_${y}.log" 2>&1
done

say "second-stage landuse reclassification (all years) ..."
"$GEOPY" scripts/landcover/apply_landuse_reclass.py > "$L/_landuse_reclass.log" 2>&1 && say "  reclass done" || say "  reclass FAILED"
say "ALL FINISH DONE"
