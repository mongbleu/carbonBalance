"""
기초(시군구) 탄소수지 지도 — 최신 결과(net_budget_by_sig) 기반 코로플레스.

데이터  : output/emission_model/net_budget_by_sig.csv  (balance = pred_total - sink, t CO2eq)
경계도  : data/raw/boundaries/municipal_gir_2024.shp   (GIR 2024, EPSG:5179, 229 polygons)

색상 규칙 (사용자 지정):
  - 탄소수지 <= 0   -> 파랑 (순흡수 / net sink)
  - 탄소수지 >  0   -> 연노랑→빨강 (YlOrRd) 분위(quantile) 구간

집계 정합 (geospatial §G.3, methodology §2.6):
  CSV는 250개 코드(일반구 분리), 경계도는 229개 폴리곤(일반구를 시 단위 단일 폴리곤으로 통합).
  경계에 없는 21개 일반구 코드를 소속 시의 대표 코드((code//10)*10+1)로 remap 후 balance 합산.
  -> 229/229 매칭, 미매칭 0, 총합 보존(검증 출력).

산출 : output/maps/carbon_balance_sigungu_2024.png  (+ 조인결과 GeoPackage)
"""
from pathlib import Path
import numpy as np
import pandas as pd
import geopandas as gpd
import matplotlib as mpl
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import matplotlib.patheffects as pe
from matplotlib.colors import to_hex

# ---- paths -----------------------------------------------------------------
ROOT = Path(__file__).resolve().parents[1]
CSV  = ROOT / "output/emission_model/net_budget_by_sig.csv"
SHP  = ROOT / "data/raw/boundaries/municipal_gir_2024.shp"
OUTPNG = ROOT / "output/maps/carbon_balance_sigungu_2024.png"
OUTGPKG = ROOT / "output/maps/carbon_balance_sigungu_2024.gpkg"
OUTPNG.parent.mkdir(parents=True, exist_ok=True)

# ---- Korean font (geospatial §G.5) -----------------------------------------
mpl.rcParams["font.family"] = "Malgun Gothic"
mpl.rcParams["axes.unicode_minus"] = False

# ---- load ------------------------------------------------------------------
gdf = gpd.read_file(SHP, encoding="cp949")          # EPSG:5179, SIG_KOR_NM city-level
csv = pd.read_csv(CSV)
bset = set(gdf["Code_sig"].astype(int))

# ---- aggregate orphan 일반구 -> 시 대표 코드 -------------------------------
def map_code(c):
    return c if c in bset else (c // 10) * 10 + 1
csv["map_code"] = csv["Code_sig"].astype(int).map(map_code)
agg = csv.groupby("map_code", as_index=False).agg(
    pred_total=("pred_total", "sum"), sink=("sink", "sum"), balance=("balance", "sum"))

m = gdf.merge(agg, left_on="Code_sig", right_on="map_code", how="left")

# ---- match / conservation report -------------------------------------------
n_nan = int(m["balance"].isna().sum())
print(f"[join] polygons={len(m)}  matched={len(m)-n_nan}  unmatched(NaN)={n_nan}")
print(f"[conserve] csv total balance={csv['balance'].sum():,.1f}  "
      f"mapped total={agg['balance'].sum():,.1f}  "
      f"diff={csv['balance'].sum()-agg['balance'].sum():.6f}")

# ---- unit: t CO2eq -> Gg CO2eq (= kt, project canonical §2.5) ---------------
m["balance_gg"] = m["balance"] / 1_000.0

# ---- classification --------------------------------------------------------
neg = m["balance_gg"] <= 0
pos_vals = m.loc[~neg, "balance_gg"].to_numpy()
N_POS = 6                                            # quantile classes for positives
qs = np.quantile(pos_vals, np.linspace(0, 1, N_POS + 1))
qs[0], qs[-1] = pos_vals.min(), pos_vals.max()
qs = np.unique(qs)
ylord = plt.colormaps["YlOrRd"]
pos_colors = [to_hex(ylord(x)) for x in np.linspace(0.06, 1.0, len(qs) - 1)]
BLUE = "#3b6fb5"                                     # <=0 net sink
NODATA = "#bdbdbd"

def color_for(v):
    if pd.isna(v):
        return NODATA
    if v <= 0:
        return BLUE
    k = np.searchsorted(qs, v, side="right") - 1
    k = min(max(k, 0), len(pos_colors) - 1)
    return pos_colors[k]

m["color"] = m["balance_gg"].map(color_for)

# ---- plot ------------------------------------------------------------------
fig, ax = plt.subplots(figsize=(13.5, 16), dpi=300)
m.plot(ax=ax, color=m["color"], edgecolor="white", linewidth=0.25)
ax.set_axis_off()

# region labels (Korean) at representative point, with white halo
rp = m.geometry.representative_point()
halo = [pe.withStroke(linewidth=1.4, foreground="white")]
for x, y, name in zip(rp.x, rp.y, m["SIG_KOR_NM"]):
    ax.text(x, y, name, fontsize=5.0, ha="center", va="center",
            color="#1a1a1a", path_effects=halo, clip_on=True)

# title / caption
ax.set_title("기초지자체(시군구) 탄소수지 지도\nCarbon Balance by Municipality",
             fontsize=20, fontweight="bold", pad=14)
def fmt(v):
    return f"{v:,.0f}"
cap = (
    f"단위: Gg CO₂eq (= kt, 천 t)   |   수지 = 총배출(예측) - 흡수(sink)   |   "
    f"분류: 양수 분위(quantile) {len(pos_colors)}구간 + 0 이하 단일색\n"
    f"경계: GIR 2024 시군구(EPSG:5179, n={len(m)})   |   출처: output/emission_model/net_budget_by_sig.csv   |   "
    f"일반구는 소속 시로 통합 집계(매칭 {len(m)-n_nan}/{len(m)})"
)
ax.annotate(cap, xy=(0.5, -0.005), xycoords="axes fraction", ha="center", va="top",
            fontsize=8.5, color="#444444")

# legend: blue (<=0) + YlOrRd quantile bins
handles = [mpatches.Patch(facecolor=BLUE, edgecolor="#888", label="≤ 0  (순흡수 / net sink)")]
for i, c in enumerate(pos_colors):
    lo, hi = qs[i], qs[i + 1]
    handles.append(mpatches.Patch(facecolor=c, edgecolor="#888",
                                  label=f"{fmt(lo)} – {fmt(hi)}"))
if n_nan:
    handles.append(mpatches.Patch(facecolor=NODATA, edgecolor="#888", label="데이터 없음"))
leg = ax.legend(handles=handles, title="탄소수지 (Gg CO₂eq)",
                loc="upper left", bbox_to_anchor=(0.0, 1.0),
                fontsize=9, title_fontsize=10, frameon=True, borderpad=0.9)
leg._legend_box.align = "left"

plt.savefig(OUTPNG, bbox_inches="tight", dpi=300, facecolor="white")
print(f"[saved] {OUTPNG}")

# joined result for reproducibility (geospatial §G.5)
m.drop(columns=["color"]).to_file(OUTGPKG, driver="GPKG")
print(f"[saved] {OUTGPKG}")

# quick summary
print(f"[summary] <=0 polygons: {int(neg.sum())}  | quantile edges (Gg): "
      + ", ".join(fmt(q) for q in qs))
