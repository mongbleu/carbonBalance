"""Build landuse_reclass.csv: 토지피복 세분류 L3 코드 → 사용자 최종 분류(7종 + other).

User's final classes (emission-proxy land use):
  urban area | Port | Railroad | Road | Environmental treatment facility | rice paddy | ranch and farm
Everything else (forest, fields/orchards, grass, wetland, bare, water, 미분류) -> 'other'
(explicit, not dropped — methodology §2.8; forest sits in 'other' here because this is the
emission-proxy land-use scheme, distinct from the LULUCF forest-sink accounting).

Covers all L3 codes seen across both years' LUTs. Reproduces the spirit of the old V6
TrimFeature/CleanFeature mapping but renamed to the user's English labels.
"""
from pathlib import Path
import pandas as pd

OUT = Path("E:/Yuujeong/CarbonBalance/data/processed/landcover")

# explicit L3 -> final class (English). Anything not listed -> 'other'.
MAP = {
    # urban area = 시가화/건조지역 except the broken-out infra (port/rail/road/env-facility)
    111: "urban area", 112: "urban area", 121: "urban area", 131: "urban area",
    132: "urban area", 141: "urban area", 151: "urban area", 155: "urban area",
    162: "urban area", 163: "urban area",
    152: "Port",
    153: "Railroad",
    154: "Road",
    161: "Environmental treatment facility",
    211: "rice paddy", 212: "rice paddy",
    251: "ranch and farm",
    311: "forest", 321: "forest", 331: "forest",   # 활엽수림·침엽수림·혼효림 (LULUCF 산림지)
}
ORDER = ["urban area", "Port", "Railroad", "Road",
         "Environmental treatment facility", "rice paddy", "ranch and farm",
         "forest", "other"]

# union of both years' class tables (covers all codes incl. year-specific & 미분류)
luts = [pd.read_csv(OUT / f"lc_class_lut_{y}.csv", dtype=str) for y in ("2022", "2023")]
lut = (pd.concat(luts, ignore_index=True)
       .drop_duplicates("L3_CODE").copy())
lut["L3i"] = lut["L3_CODE"].astype(int)
lut = lut.sort_values("L3i")

lut["reclass_en"] = lut["L3i"].map(MAP).fillna("other")
# column name for downstream pivot (VALUE_<class>), matching old model style
slug = {"urban area": "urban", "Port": "port", "Railroad": "rail", "Road": "road",
        "Environmental treatment facility": "envfac", "rice paddy": "paddy",
        "ranch and farm": "ranchfarm", "forest": "forest", "other": "other"}
lut["value_col"] = "VALUE_" + lut["reclass_en"].map(slug)

out = lut[["L3_CODE", "L3_NAME", "L1_CODE", "L1_NAME", "reclass_en", "value_col"]]
out.to_csv(OUT / "landuse_reclass.csv", index=False, encoding="utf-8-sig")

print("wrote", OUT / "landuse_reclass.csv", f"({len(out)} L3 codes)")
print("\nclass -> original 세분류 (L3_NAME):")
for c in ORDER:
    sub = out[out["reclass_en"] == c]
    names = " · ".join(f"{r.L3_CODE} {r.L3_NAME}" for r in sub.itertuples())
    print(f"  [{c}]  {names}")

# sanity: area captured per class (2023 national)
area = pd.read_csv(OUT / "lc_area_sido_2023.csv", dtype={"L3_CODE": str})
area["reclass_en"] = area["L3_CODE"].astype(int).map(MAP).fillna("other")
tot = area.groupby("reclass_en")["area_ha"].sum().reindex(ORDER)
print("\n2023 national area_ha by final class:")
for c in ORDER:
    print(f"  {c:36s} {tot[c]:>12,.0f} ha")
print(f"  {'TOTAL':36s} {tot.sum():>12,.0f} ha")
