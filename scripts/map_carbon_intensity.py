"""
탄소수지 집약도(carbon intensity, t CO₂eq/ha) 지도 — 시군구 + 읍면동.
범례 분류 방법 비교본: 등량(Quantile) vs 로그변환+등간격(Log+EqualInterval).

집약도 = 탄소수지(balance) / 폴리곤 기하면적(EPSG:5179, m²/1e4=ha).
색상(사용자 지정): <=0 파랑(순흡수) / >0 연노랑→빨강(YlOrRd).
  -> 분류는 '양수값'에만 적용(부호 규칙 보존). ≤0은 항상 단일 파랑.
라벨: 시군구=전 지역 한글명 / 읍면동=순흡수(<=0) 지역만.

산출: output/maps/carbon_intensity_{sigungu,emd}_{quantile,logequal}_2024.png (+ gpkg 1회)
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
(ROOT / "output/maps").mkdir(parents=True, exist_ok=True)
mpl.rcParams["font.family"] = "Malgun Gothic"
mpl.rcParams["axes.unicode_minus"] = False

BLUE, NODATA = "#3b6fb5", "#d9d9d9"
YLORD = plt.colormaps["YlOrRd"]
fmt = lambda v: f"{v:,.1f}"

METHOD_NAME = {"quantile": "등량(Quantile)", "logequal": "로그변환+등간격(Log+EqualInterval)"}


def classify(method, v, n=6):
    """양수값 v를 method로 n구간화. 반환: 경계 qs, 색 colors, 라벨, 캡션설명."""
    vmin, vmax = float(v.min()), float(v.max())
    if method == "quantile":
        qs = np.unique(np.quantile(v, np.linspace(0, 1, n + 1)))
        desc = f"등량(Quantile) {len(qs)-1}구간 — 구간별 지역 수 동일"
    elif method == "logequal":
        edges = np.linspace(np.log10(v[v > 0].min()), np.log10(vmax), n + 1)
        qs = np.unique(10.0 ** edges)
        desc = f"로그변환 후 등간격 {len(qs)-1}구간 — log10 균등분할"
    else:
        raise ValueError(method)
    qs = qs.astype(float)
    qs[0], qs[-1] = vmin, vmax
    labels = [f"{fmt(qs[i])} – {fmt(qs[i+1])}" for i in range(len(qs) - 1)]
    colors = [to_hex(YLORD(x)) for x in np.linspace(0.06, 1.0, len(qs) - 1)]
    return qs, colors, labels, desc


def color_fn(qs, colors):
    def f(v):
        if pd.isna(v):
            return NODATA
        if v <= 0:
            return BLUE
        k = min(max(np.searchsorted(qs, v, side="right") - 1, 0), len(colors) - 1)
        return colors[k]
    return f


def render(m, icol, name_col, label_mask, method, title, outpng, outgpkg, cap_extra):
    pos = m.loc[(m[icol] > 0) & m[icol].notna(), icol].to_numpy()
    qs, colors, bin_labels, desc = classify(method, pos)
    m = m.copy()
    m["_color"] = m[icol].map(color_fn(qs, colors))
    n_nan = int(m[icol].isna().sum())
    n_sink = int(((m[icol] <= 0) & m[icol].notna()).sum())

    fig, ax = plt.subplots(figsize=(13.5, 16.3), dpi=300)
    m.plot(ax=ax, color=m["_color"], edgecolor="white", linewidth=0.1)
    ax.set_axis_off()

    lab = m[label_mask]
    rp = lab.geometry.representative_point()
    halo = [pe.withStroke(linewidth=1.2, foreground="white")]
    fs = 5.0 if len(lab) < 300 else 4.2
    for x, y, nm in zip(rp.x, rp.y, lab[name_col]):
        ax.text(x, y, nm, fontsize=fs, ha="center", va="center",
                color="#0b2545", path_effects=halo, clip_on=True)

    ax.set_title(title, fontsize=18.5, fontweight="bold", pad=12)
    cap = (f"단위: t CO₂eq/ha   |   집약도 = 탄소수지 / 기하면적(ha, EPSG:5179)   |   "
           f"분류: {desc} + 0 이하 단일색(파랑)\n" + cap_extra)
    ax.annotate(cap, xy=(0.5, -0.004), xycoords="axes fraction", ha="center", va="top",
                fontsize=8.5, color="#444444")

    handles = [mpatches.Patch(facecolor=BLUE, edgecolor="#888",
                              label=f"≤ 0  (순흡수 / net sink, n={n_sink})")]
    for c, lbl in zip(colors, bin_labels):
        handles.append(mpatches.Patch(facecolor=c, edgecolor="#888", label=lbl))
    if n_nan:
        handles.append(mpatches.Patch(facecolor=NODATA, edgecolor="#888",
                                      label=f"데이터 없음 (n={n_nan})"))
    leg = ax.legend(handles=handles, title=f"집약도 (t CO₂eq/ha) — {METHOD_NAME[method]}",
                    loc="upper left", bbox_to_anchor=(0.0, 1.0), fontsize=9,
                    title_fontsize=10, frameon=True, borderpad=0.9)
    leg._legend_box.align = "left"

    plt.savefig(outpng, bbox_inches="tight", dpi=300, facecolor="white")
    if outgpkg is not None:
        m.drop(columns=["_color"]).to_file(outgpkg, driver="GPKG")
    print(f"[saved] {outpng.name}  bins(t/ha)= " + ", ".join(fmt(q) for q in qs))
    plt.close(fig)


# ---------------------------------------------------------------- build tables
def build_sigungu():
    g = gpd.read_file(ROOT / "data/raw/boundaries/municipal_gir_2024.shp", encoding="cp949")
    csv = pd.read_csv(ROOT / "output/emission_model/net_budget_by_sig.csv")
    bset = set(g["Code_sig"].astype(int))
    csv["mc"] = csv["Code_sig"].astype(int).map(lambda c: c if c in bset else (c // 10) * 10 + 1)
    agg = csv.groupby("mc", as_index=False)["balance"].sum()
    m = g.merge(agg, left_on="Code_sig", right_on="mc", how="left")
    m["area_ha"] = m.geometry.area / 1e4
    m["intensity"] = m["balance"] / m["area_ha"]
    return m


def build_emd():
    em = pd.read_csv(ROOT / "output/emission_model/emd_pred.csv")[["Code", "Code_sig", "pred_total", "Population"]]
    li = pd.read_csv(ROOT / "output/emission_model/li_pred.csv")[["Code", "pred_total", "Population"]]
    be = pd.read_excel(ROOT / "data/emission_model/balance_emd.xlsx")[["Code", "EMD_KOR_NM", "SUM"]]
    bl = pd.read_excel(ROOT / "data/emission_model/balance_li.xlsx")[["Code", "SUM"]]
    sp = pd.read_csv(ROOT / "output/emission_model/sig_pred.csv")[["Code", "Population"]] \
        .rename(columns={"Code": "Code_sig", "Population": "pop_true"})
    em = em.merge(be[["Code", "SUM"]].rename(columns={"SUM": "sink"}), on="Code", how="left")
    li = li.merge(bl.rename(columns={"SUM": "sink"}), on="Code", how="left")
    em["sink"] = em["sink"].fillna(0); li["sink"] = li["sink"].fillna(0)
    em["bal"] = em["pred_total"] - em["sink"]; li["bal"] = li["pred_total"] - li["sink"]

    # 인구(근사): li 인구를 모(母)읍면동(8자리)으로 roll-up해 em에 합산 -> 시군구 실제총량(sig_pred)에 재배분
    li_pop = li.assign(Code8=li["Code"].astype("int64") // 100).groupby("Code8")["Population"].sum()
    em["pop_raw"] = em["Population"] + em["Code"].astype("int64").map(li_pop).fillna(0)
    em = em.merge(sp, on="Code_sig", how="left")
    sig_raw = em.groupby("Code_sig")["pop_raw"].transform("sum")
    em["pop_adj"] = em["pop_raw"] * em["pop_true"] / sig_raw.replace(0, np.nan)

    li["Code"] = li["Code"].astype("int64") // 100
    em_part = em[["Code", "bal", "pop_adj"]]
    li_part = li[["Code", "bal"]].assign(pop_adj=0.0)
    comb = pd.concat([em_part, li_part], ignore_index=True)
    comb["Code"] = comb["Code"].astype("int64")
    comb = comb.groupby("Code", as_index=False)[["bal", "pop_adj"]].sum()

    def repair(s):
        try:
            return s.encode("cp1252").decode("cp949")
        except Exception:
            return s
    name_old = dict(zip(be["Code"].astype("int64"), be["EMD_KOR_NM"].map(repair)))
    comb["name"] = comb["Code"].map(name_old)

    def tf(c):
        s = str(c)
        if s.startswith("42"): return int("51" + s[2:])
        if s.startswith("45"): return int("52" + s[2:])
        if s.startswith("47720"): return int("27720" + s[5:])
        return c
    comb["mc"] = comb["Code"].map(tf)

    g = gpd.read_file(ROOT / "data/boundary2024/emd.shp", encoding="cp949")
    g["EMD_CD"] = g["EMD_CD"].astype("int64")
    shp = set(g["EMD_CD"])
    matched = set(comb["mc"]) & shp
    resid_b = g[~g["EMD_CD"].isin(matched)].copy()
    resid_b["sido"] = resid_b["EMD_CD"] // 1_000_000
    name2cd = {}
    for sido, sub in resid_b.groupby("sido"):
        vc = sub["EMD_KOR_NM"].value_counts()
        for _, r in sub.iterrows():
            if vc[r["EMD_KOR_NM"]] == 1:
                name2cd[(sido, r["EMD_KOR_NM"])] = r["EMD_CD"]
    comb["jc"] = comb.apply(
        lambda r: r["mc"] if r["mc"] in shp else name2cd.get((int(str(r["mc"])[:2]), r["name"]), r["mc"]),
        axis=1)
    agg = comb.groupby("jc", as_index=False)[["bal", "pop_adj"]].sum()
    m = g.merge(agg, left_on="EMD_CD", right_on="jc", how="left")
    m["area_ha"] = m.geometry.area / 1e4
    m["intensity"] = m["bal"] / m["area_ha"]
    return m


if __name__ == "__main__":
    msig = build_sigungu()
    memd = build_emd()
    print(f"[sigungu] matched={int(msig['intensity'].notna().sum())}/{len(msig)}")
    print(f"[emd] matched={int(memd['intensity'].notna().sum())}/{len(memd)} "
          f"no-data={int(memd['intensity'].isna().sum())}")

    # 최종 확정: 등량(Quantile) 분류, 정본 파일명 (덮어쓰기)
    method = "quantile"
    render(
        msig, "intensity", "SIG_KOR_NM", msig["intensity"].notna(), method,
        "기초지자체(시군구) 탄소수지 집약도 지도\nCarbon Balance Intensity by Municipality (t CO₂eq/ha)",
        ROOT / "output/maps/carbon_intensity_sigungu_2024.png",
        ROOT / "output/maps/carbon_intensity_sigungu_2024.gpkg",
        f"경계: GIR 2024 시군구(n={len(msig)})  |  수지 출처: net_budget_by_sig.csv  |  분모: 폴리곤 기하면적",
    )
    render(
        memd, "intensity", "EMD_KOR_NM", (memd["intensity"] <= 0) & memd["intensity"].notna(), method,
        "읍면동 탄소수지 집약도 지도 — 순흡수(≤0) 지역명 표기\n"
        "Carbon Balance Intensity by Eup·Myeon·Dong (t CO₂eq/ha)",
        ROOT / "output/maps/carbon_intensity_emd_2024.png",
        ROOT / "output/maps/carbon_intensity_emd_2024.gpkg",
        f"경계: 2024 읍면동(n={len(memd)})  |  배출 emd_pred+li_pred, 흡수 balance_emd/li  |  분모: 폴리곤 기하면적",
    )
