"""Inspect a land-cover File GDB: layers, fields, CRS, feature count, sample rows.

Used to (1) learn the 세분류 classification schema and (2) verify the 2023 folder
actually holds 2023 data (its GDBs are named LC2022_*.gdb — suspicious).
"""
import sys
import pyogrio
import geopandas as gpd

gdb = sys.argv[1]
print("=" * 70)
print("GDB:", gdb)
layers = pyogrio.list_layers(gdb)
print("layers (name, geomtype):")
for name, geom in layers:
    print(f"   {name!r:40s} {geom}")

# Inspect first layer in detail
lyr = layers[0][0]
info = pyogrio.read_info(gdb, layer=lyr)
print("\n--- layer:", lyr, "---")
print("CRS:", info["crs"])
print("features:", info["features"])
print("fields:", list(info["fields"]))
print("dtypes:", list(info["dtypes"]))

# Sample a few rows (no geometry to keep it light)
sample = gpd.read_file(gdb, layer=lyr, rows=5)
import pandas as pd
pd.set_option("display.max_columns", None, "display.width", 200)
print("\n--- sample (5 rows, non-geom cols) ---")
print(sample.drop(columns=sample.geometry.name).to_string())
