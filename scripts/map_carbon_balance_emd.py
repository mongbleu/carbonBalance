"""
읍면동(EMD) 탄소수지 지도 — 최신 결과 기반 코로플레스.

배출(예측): output/emission_model/emd_pred.csv (읍면동) + li_pred.csv (리)  -> pred_total
흡수(sink): data/emission_model/balance_emd.xlsx + balance_li.xlsx        -> SUM
수지       : balance = pred_total - sink   (시군구 net_budget_by_sig.csv를 오차 0으로 재현 검증)
경계       : data/boundary2024/emd.shp  (2024, EPSG:5179, 5066 polygons, EMD_KOR_NM)

리(li)는 모(母)읍면동(코드 앞 8자리)으로 roll-up 하여 읍면동 단위로 합산.

코드 정합 (geospatial §G.3 — 행정구역 코드 개정 mapping):
  - 42xxxxxx -> 51xxxxxx  강원특별자치도(2023)
  - 45xxxxxx -> 52xxxxxx  전북특별자치도(2024)
  - 47720xxx -> 27720xxx  군위군 대구 편입(2023)
  - 부천시 41190(구 폐지) -> 2024 경계 41192/41194/41196(원미/소사/오정구): 한글 동명으로 매칭
  - 잔여 불일치는 한글명(동일 시도 내 유일) 매칭, 그래도 미매칭이면 "데이터 없음"

색상 (사용자 지정): 수지 <= 0 -> 파랑(순흡수) / > 0 -> 연노랑→빨강(YlOrRd) 분위 6구간
라벨 (사용자 지정): 수지 <= 0 인 읍면동만 한글명 표기.

산출: output/maps/carbon_balance_emd_2024.png  (+ GeoPackage)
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

ROOT = Path(__file__).resolve().parents[1]
OUTPNG  = ROOT / "output/maps/carbon_balance_emd_2024.png"
OUTGPKG = ROOT / "output/maps/carbon_balance_emd_2024.gpkg"
OUTPNG.parent.mkdir(parents=True, exist_ok=True)

mpl.rcParams["font.family"] = "Malgun Gothic"
mpl.rcParams["axes.unicode_minus"] = False

# ---------------------------------------------------------------- load + balance
emd = pd.read_csv(ROOT / "output/emission_model/emd_pred.csv")[["Code", "pred_total"]]
li  = pd.read_csv(ROOT / "output/emission_model/li_pred.csv")[["Code", "pred_total"]]
be  = pd.read_excel(ROOT / "data/emission_model/balance_emd.xlsx")[["Code", "EMD_KOR_NM", "SUM"]]
bl  = pd.read_excel(ROOT / "data/emission_model/balance_li.xlsx")[["Code", "SUM"]]

emd = emd.merge(be[["Code", "SUM"]].rename(columns={"SUM": "sink"}), on="Code", how="left")
li  = li.merge(bl.rename(columns={"SUM": "sink"}), on="Code", how="left")
emd["sink"] = emd["sink"].fillna(0)
li["sink"]  = li["sink"].fillna(0)
emd["bal"] = emd["pred_total"] - emd["sink"]
li["bal"]  = li["pred_total"]  - li["sink"]

# li -> parent EMD (first 8 digits), then combine with emd-level rows
li["Code"] = (li["Code"].astype("int64") // 100)
comb = pd.concat([emd[["Code", "pred_total", "sink", "bal"]],
                  li[["Code", "pred_total", "sink", "bal"]]], ignore_index=True)
comb["Code"] = comb["Code"].astype("int64")
comb = comb.groupby("Code", as_index=False)[["pred_total", "sink", "bal"]].sum()

# repaired Korean name for the (old-code) emission side
def repair(s):
    if not isinstance(s, str):
        return s
    try:
        return s.encode("cp1252").decode("cp949")
    except Exception:
        return s
name_old = dict(zip(be["Code"].astype("int64"), be["EMD_KOR_NM"].map(repair)))
comb["name"] = comb["Code"].map(name_old)

# ---------------------------------------------------------------- code reconcile
def tf(c):
    s = str(c)
    if s.startswith("42"):    return int("51" + s[2:])     # 강원
    if s.startswith("45"):    return int("52" + s[2:])     # 전북
    if s.startswith("47720"): return int("27720" + s[5:])  # 군위 -> 대구
    return c
comb["mc"] = comb["Code"].map(tf)

gdf = gpd.read_file(ROOT / "data/boundary2024/emd.shp", encoding="cp949")
gdf["EMD_CD"] = gdf["EMD_CD"].astype("int64")
shp = set(gdf["EMD_CD"])

# name match for residuals (unique Korean name within same 시도)
matched = set(comb["mc"]) & shp
resid_b = gdf[~gdf["EMD_CD"].isin(matched)].copy()
resid_b["sido"] = resid_b["EMD_CD"] // 1_000_000
name2cd = {}                                   # (sido, name) -> boundary EMD_CD  (unique only)
for sido, sub in resid_b.groupby("sido"):
    vc = sub["EMD_KOR_NM"].value_counts()
    for _, r in sub.iterrows():
        if vc[r["EMD_KOR_NM"]] == 1:
            name2cd[(sido, r["EMD_KOR_NM"])] = r["EMD_CD"]

def join_code(row):
    if row["mc"] in shp:
        return row["mc"]
    sido = int(str(row["mc"])[:2])
    return name2cd.get((sido, row["name"]), row["mc"])   # fall back to mc (-> no-data)
comb["join_code"] = comb.apply(join_code, axis=1)

agg = comb.groupby("join_code", as_index=False)[["pred_total", "sink", "bal"]].sum()
m = gdf.merge(agg, left_on="EMD_CD", right_on="join_code", how="left")

# ---------------------------------------------------------------- report
n_nan = int(m["bal"].isna().sum())
print(f"[join] polygons={len(m)}  matched={len(m)-n_nan}  no-data={n_nan}  "
      f"({100*(len(m)-n_nan)/len(m):.1f}% coverage)")
print(f"[conserve] data total balance={comb['bal'].sum():,.1f}  "
      f"mapped(on-boundary) total={m['bal'].sum():,.1f}  "
      f"off-boundary(dropped)={comb['bal'].sum()-m['bal'].sum():,.1f}")

# ---------------------------------------------------------------- unit + classes
m["balance_gg"] = m["bal"] / 1_000.0                        # t -> Gg CO2eq (= kt)
neg = m["balance_gg"] <= 0
pos = m.loc[~neg & m["balance_gg"].notna(), "balance_gg"].to_numpy()
qs = np.unique(np.quantile(pos, np.linspace(0, 1, 7)))
qs[0], qs[-1] = pos.min(), pos.max()
ylord = plt.colormaps["YlOrRd"]
pos_colors = [to_hex(ylord(x)) for x in np.linspace(0.06, 1.0, len(qs) - 1)]
BLUE, NODATA = "#3b6fb5", "#d9d9d9"

def color_for(v):
    if pd.isna(v):       return NODATA
    if v <= 0:           return BLUE
    k = min(max(np.searchsorted(qs, v, side="right") - 1, 0), len(pos_colors) - 1)
    return pos_colors[k]
m["color"] = m["balance_gg"].map(color_for)

n_sink = int((neg & m["balance_gg"].notna()).sum())
print(f"[classes] net-sink(<=0) EMD: {n_sink}  | positive: {int((~neg & m['balance_gg'].notna()).sum())}  | no-data: {n_nan}")

# ---------------------------------------------------------------- plot
fig, ax = plt.subplots(figsize=(14, 16.5), dpi=300)
m.plot(ax=ax, color=m["color"], edgecolor="white", linewidth=0.08)
ax.set_axis_off()

# label ONLY net-sink (<=0) regions, in Korean
sink_df = m[neg & m["balance_gg"].notna()]
rp = sink_df.geometry.representative_point()
halo = [pe.withStroke(linewidth=1.1, foreground="white")]
for x, y, name in zip(rp.x, rp.y, sink_df["EMD_KOR_NM"]):
    ax.text(x, y, name, fontsize=4.2, ha="center", va="center",
            color="#0b2545", path_effects=halo, clip_on=True)

ax.set_title("읍면동 탄소수지 지도 — 순흡수(≤0) 지역명 표기\n"
             "Carbon Balance by Eup·Myeon·Dong (net-sink areas labeled)",
             fontsize=19, fontweight="bold", pad=12)

fmt = lambda v: f"{v:,.0f}"
cap = (
    f"단위: Gg CO₂eq (= kt, 천 t)  |  수지 = 총배출(예측) - 흡수(sink)  |  "
    f"분류: 양수 분위 {len(pos_colors)}구간 + 0 이하 단일색(파랑)\n"
    f"경계: 2024 읍면동(EPSG:5179, n={len(m)})  |  배출 emd_pred+li_pred, 흡수 balance_emd/li  |  "
    f"코드정합 후 매칭 {len(m)-n_nan}/{len(m)} ({n_nan} 데이터없음·회색)  |  순흡수 지역 {n_sink}곳 라벨"
)
ax.annotate(cap, xy=(0.5, -0.004), xycoords="axes fraction", ha="center", va="top",
            fontsize=8.5, color="#444444")

handles = [mpatches.Patch(facecolor=BLUE, edgecolor="#888", label=f"≤ 0  (순흡수 / net sink, n={n_sink})")]
for i, c in enumerate(pos_colors):
    handles.append(mpatches.Patch(facecolor=c, edgecolor="#888",
                                  label=f"{fmt(qs[i])} – {fmt(qs[i+1])}"))
if n_nan:
    handles.append(mpatches.Patch(facecolor=NODATA, edgecolor="#888", label=f"데이터 없음 (n={n_nan})"))
leg = ax.legend(handles=handles, title="탄소수지 (Gg CO₂eq)", loc="upper left",
                bbox_to_anchor=(0.0, 1.0), fontsize=9, title_fontsize=10,
                frameon=True, borderpad=0.9)
leg._legend_box.align = "left"

plt.savefig(OUTPNG, bbox_inches="tight", dpi=300, facecolor="white")
print(f"[saved] {OUTPNG}")
m.drop(columns=["color"]).to_file(OUTGPKG, driver="GPKG")
print(f"[saved] {OUTGPKG}")
print("[bins Gg] " + ", ".join(fmt(q) for q in qs))
