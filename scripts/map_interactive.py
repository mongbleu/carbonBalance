"""
지역 탄소수지 인터랙티브 GIS (단일 페이지, Leaflet, 설치 불필요 — CDN + 임베드 GeoJSON).

하나의 지도에서:
  - 레이어 switch/overlay: 시군구(229) · 읍면동(5066) · 시군구 경계(참조선) 독립 토글
  - 지표 토글: 수지(Gg CO₂eq) / 집약도(t CO₂eq/ha) / 1인당(t CO₂eq/명)
  - 색상: <=0 파랑(순흡수) / >0 연노랑→빨강(YlOrRd) 등량 6구간 (레벨별 자체 스케일)
  - 호버 툴팁: 지역명 + 세 지표 값. 읍면동 1인당은 '(근사)' 표기.

산출: output/site/index.html (배포 정본) + output/maps/carbon_gis_interactive.html
실행: python scripts/map_interactive.py   (프로젝트 루트에서)
"""
import json
from pathlib import Path
import numpy as np
import pandas as pd
from map_carbon_intensity import build_sigungu, build_emd, classify, BLUE, NODATA

ROOT = Path(__file__).resolve().parents[1]
SIMPLIFY = {"sig": 80, "emd": 150}
METRICS = [["bal_gg", "수지", "Gg CO₂eq"], ["intensity", "집약도", "t CO₂eq/ha"], ["percap", "1인당", "t CO₂eq/명"]]


def metric_colors(values):
    v = values.to_numpy(dtype="float64")
    pos = v[(~np.isnan(v)) & (v > 0)]
    qs, colors, labels, _ = classify("quantile", pos)

    def cf(x):
        if np.isnan(x):
            return NODATA
        if x <= 0:
            return BLUE
        k = min(max(np.searchsorted(qs, x, side="right") - 1, 0), len(colors) - 1)
        return colors[k]
    legend = [["≤ 0 (순흡수)", BLUE]] + [[lab, c] for lab, c in zip(labels, colors)]
    if np.isnan(v).any():
        legend.append(["데이터 없음", NODATA])
    return [cf(x) for x in v], legend


def sigungu_population(m):
    sp = pd.read_csv(ROOT / "output/emission_model/sig_pred.csv")[["Code", "Population"]]
    bset = set(m["Code_sig"].astype(int))
    sp["mc"] = sp["Code"].astype(int).map(lambda c: c if c in bset else (c // 10) * 10 + 1)
    return sp.groupby("mc")["Population"].sum()


def prep_layer(g, namecol, tol):
    """레벨 GeoDataFrame -> (geojson dict, legends dict). 색은 레벨 자체 분포로 등량분류."""
    g = g.copy()
    legends = {}
    for k, _, _ in METRICS:
        cols, leg = metric_colors(g[k])
        g["_c_" + k] = cols
        legends[k] = leg
    g["geometry"] = g.geometry.simplify(tol, preserve_topology=True)
    g = g.to_crs(4326)
    g["nm"] = g[namecol]
    keep = ["nm"] + [k for k, _, _ in METRICS] + ["_c_" + k for k, _, _ in METRICS] + ["geometry"]
    g = g[keep].copy()
    for k, _, _ in METRICS:
        g[k] = g[k].round(1)
    return json.loads(g.to_json(drop_id=True)), legends


HTML = """<!DOCTYPE html><html lang="ko"><head><meta charset="utf-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1"/>
<meta name="robots" content="noindex, nofollow"/>
<title>지역 탄소수지 GIS</title>
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css"/>
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<style>
 html,body,#map{height:100%;margin:0;font-family:'Malgun Gothic','Apple SD Gothic Neo',sans-serif}
 .info{padding:9px 12px;background:rgba(255,255,255,.94);border-radius:7px;box-shadow:0 1px 6px rgba(0,0,0,.3);line-height:1.5}
 .panel{max-width:280px}
 .ttl{font-size:14px;font-weight:bold} .cap{font-size:10.5px;color:#9a5a12;margin:2px 0 7px}
 .grp{margin-top:7px;font-size:12px} .lbl{display:inline-block;width:42px;color:#555;font-weight:600;vertical-align:top}
 .btn{cursor:pointer;padding:2px 9px;margin:1px 2px 1px 0;border:1px solid #888;border-radius:4px;background:#f4f4f4;font-size:12px;display:inline-block}
 .btn.on{background:#3b6fb5;color:#fff;border-color:#3b6fb5}
 .grp label{display:inline-block;margin:1px 7px 1px 0;cursor:pointer}
 .legend{max-height:42vh;overflow:auto} .legend .lt{font-weight:bold;font-size:12.5px;margin-bottom:3px}
 .legend i{width:15px;height:15px;float:left;margin-right:7px;opacity:.95;border:1px solid #999}
</style></head><body><div id="map"></div>
<script>
const SIG=@@SIG@@, EMD=@@EMD@@, LEGSIG=@@LEGSIG@@, LEGEMD=@@LEGEMD@@, METRICS=@@METRICS@@;
let cur=METRICS[0][0];
const map=L.map('map',{preferCanvas:true});
L.tileLayer('https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png',
 {attribution:'&copy; OpenStreetMap, &copy; CARTO · 미보정 모델·읍면동 1인당=근사',subdomains:'abcd',maxZoom:19}).addTo(map);
map.createPane('pSig').style.zIndex=400; map.createPane('pEmd').style.zIndex=410; map.createPane('pBnd').style.zIndex=450;
function colr(f){return f.properties['_c_'+cur];}
function fmtNum(x){return (x===null||x===undefined)?'데이터 없음':x.toLocaleString('ko-KR',{maximumFractionDigits:1});}
function mkTip(approx){return function(f){const p=f.properties;let s='<b>'+p.nm+'</b>';
 for(const m of METRICS){let lb=m[1];if(m[0]==='percap'&&approx)lb+='(근사)';s+='<br>'+lb+': '+fmtNum(p[m[0]])+' '+m[2];}return s;};}
const styleSig=f=>({pane:'pSig',fillColor:colr(f),weight:.5,color:'#fff',fillOpacity:.85});
const styleEmd=f=>({pane:'pEmd',fillColor:colr(f),weight:.15,color:'#fff',fillOpacity:.85});
const sigTip=mkTip(false), emdTip=mkTip(true);
const sigLayer=L.geoJSON(SIG,{pane:'pSig',style:styleSig,onEachFeature:(f,l)=>l.bindTooltip(sigTip(f),{sticky:true})});
const emdLayer=L.geoJSON(EMD,{pane:'pEmd',style:styleEmd,onEachFeature:(f,l)=>l.bindTooltip(emdTip(f),{sticky:true})});
const sigBnd=L.geoJSON(SIG,{pane:'pBnd',interactive:false,style:{fill:false,weight:1.3,color:'#1a1a1a',opacity:.6}});
const LAYERS={sig:sigLayer,emd:emdLayer,bnd:sigBnd};
sigLayer.addTo(map); map.fitBounds(sigLayer.getBounds());

function restyle(){if(map.hasLayer(sigLayer))sigLayer.setStyle(styleSig);if(map.hasLayer(emdLayer))emdLayer.setStyle(styleEmd);}
function legLevel(){return map.hasLayer(emdLayer)?'emd':(map.hasLayer(sigLayer)?'sig':null);}
const legend=L.control({position:'bottomright'});
legend.onAdd=function(){this._d=L.DomUtil.create('div','info legend');this.upd();return this._d;};
legend.upd=function(){const lv=legLevel();
 if(!lv){this._d.innerHTML='<i>레이어를 켜세요</i>';return;}
 const L0=(lv==='emd'?LEGEMD:LEGSIG)[cur], mn=METRICS.find(m=>m[0]===cur)[1];
 const ln=lv==='emd'?'읍면동':'시군구', ex=(lv==='emd'&&cur==='percap')?'(근사)':'';
 let h='<div class="lt">'+ln+' · '+mn+ex+' (Gg/ha/명)</div>';
 for(const lc of L0){h+='<i style="background:'+lc[1]+'"></i>'+lc[0]+'<br>';}
 this._d.innerHTML=h;};
legend.addTo(map);

function setMetric(k){cur=k;restyle();legend.upd();
 METRICS.forEach(m=>{const e=document.getElementById('m_'+m[0]);if(e)e.classList.toggle('on',m[0]===k);});}
function toggleLayer(key,on){const ly=LAYERS[key];if(on)ly.addTo(map);else map.removeLayer(ly);
 if(map.hasLayer(sigBnd))sigBnd.bringToFront();legend.upd();}

const panel=L.control({position:'topright'});
panel.onAdd=function(){const d=L.DomUtil.create('div','info panel');
 let h='<div class="ttl">지역 탄소수지 GIS</div><div class="cap">⚠ 미보정 모델 · 읍면동 1인당=근사</div>';
 h+='<div class="grp"><span class="lbl">지표</span>';
 for(const m of METRICS)h+='<span class="btn'+(m[0]===cur?' on':'')+'" id="m_'+m[0]+'">'+m[1]+'</span>';
 h+='</div><div class="grp"><span class="lbl">레이어</span>'
   +'<label><input type="checkbox" id="l_sig" checked> 시군구</label>'
   +'<label><input type="checkbox" id="l_emd"> 읍면동</label>'
   +'<label><input type="checkbox" id="l_bnd"> 시군구 경계</label></div>';
 d.innerHTML=h; L.DomEvent.disableClickPropagation(d); return d;};
panel.addTo(map);
METRICS.forEach(m=>{const e=document.getElementById('m_'+m[0]);if(e)e.onclick=()=>setMetric(m[0]);});
document.getElementById('l_sig').onchange=e=>toggleLayer('sig',e.target.checked);
document.getElementById('l_emd').onchange=e=>toggleLayer('emd',e.target.checked);
document.getElementById('l_bnd').onchange=e=>toggleLayer('bnd',e.target.checked);
</script></body></html>"""


def build_gis(sig_geo, sig_leg, emd_geo, emd_leg, outpaths):
    html = (HTML
            .replace("@@SIG@@", json.dumps(sig_geo, ensure_ascii=False, separators=(",", ":")))
            .replace("@@EMD@@", json.dumps(emd_geo, ensure_ascii=False, separators=(",", ":")))
            .replace("@@LEGSIG@@", json.dumps(sig_leg, ensure_ascii=False))
            .replace("@@LEGEMD@@", json.dumps(emd_leg, ensure_ascii=False))
            .replace("@@METRICS@@", json.dumps(METRICS, ensure_ascii=False)))
    for p in outpaths:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(html, encoding="utf-8")
        print(f"[saved] {p}  ({p.stat().st_size/1e6:.1f} MB)")


if __name__ == "__main__":
    msig = build_sigungu()
    msig["bal_gg"] = msig["balance"] / 1000.0
    pop = sigungu_population(msig)
    msig["pop"] = msig["Code_sig"].astype(int).map(pop)
    msig["percap"] = np.where(msig["pop"] > 0, msig["balance"] / msig["pop"], np.nan)

    memd = build_emd()
    memd["bal_gg"] = memd["bal"] / 1000.0
    memd["percap"] = np.where(memd["pop_adj"] > 50, memd["bal"] / memd["pop_adj"], np.nan)

    sig_geo, sig_leg = prep_layer(msig, "SIG_KOR_NM", SIMPLIFY["sig"])
    emd_geo, emd_leg = prep_layer(memd, "EMD_KOR_NM", SIMPLIFY["emd"])
    build_gis(sig_geo, sig_leg, emd_geo, emd_leg,
              [ROOT / "output/site/index.html", ROOT / "output/maps/carbon_gis_interactive.html"])
