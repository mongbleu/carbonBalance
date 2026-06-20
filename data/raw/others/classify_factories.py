#!/usr/bin/env python3
"""
classify_factories.py
=====================
공장등록현황(전국) 연도 파일 → LCE 6분류 변수로 자동 집계.

다년 적용용. 컬럼은 '순서'가 아니라 '헤더 이름'으로 탐지하므로
연도별로 컬럼 순서가 달라도 동작한다.

매핑 규칙(KSIC→고배출분야)은 ksic_mapping.json에 분리되어 있어
KSIC 차수가 바뀌면 코드 수정 없이 JSON만 갱신하면 된다.

대용량(수백 MB, inlineStr) .xlsx를 메모리 폭주 없이 스트리밍 파싱한다.

USAGE
-----
  python classify_factories.py <factory_xlsx> [--mapping ksic_mapping.json]
                               [--ets ets_master.csv] [--out out.csv]

대형/중소 분기:
  --ets 미지정 시 → 분야판정된 공장 전부를 '중소(⑤)'로 간주(보수적).
  --ets 지정 시  → ETS master(공장관리번호 또는 회사명+시군구)에 매칭되면 '대형(①②③④)'.
                   대형은 면적집계에서 제외(실배출은 ETS에서 별도 부여 → 4분면 ① 중복제거).

OUTPUT
------
  1) 콘솔 진단: 변수별 공장 수 / 제조시설면적 합 / 분야 포착률
  2) --out CSV: 공장 단위 분류 결과 (시군구·좌표·변수·면적) → level-4 집계 입력
"""
import sys, os, re, json, csv, argparse, zipfile
from collections import defaultdict

# ---------- 변수 정의 ----------
BIG_VARS = {"①철강","②화학·정유","③시멘트","④발전"}
HIGH_OTHER = "⑤고배출기타"
LOW_OTHER  = "⑥저배출기타"

def load_mapping(path):
    with open(path, encoding="utf-8") as f:
        m = json.load(f)
    # 코드 → sector 역인덱스
    code2sec = {}
    for sec, info in m["sectors"].items():
        for code in info["ksic"]:
            code2sec[str(code).strip()] = sec
    return m, code2sec

def col_letters_to_map(header_row_xml):
    """헤더 row XML → {컬럼이름: 컬럼letter}"""
    cells = re.findall(r'<c r="([A-Z]+)\d+"[^>]*>(?:<is><t[^>]*>(.*?)</t></is>)?', header_row_xml)
    name2col = {}
    for col, val in cells:
        if val and val.strip():
            name2col[val.strip()] = col
    return name2col

def parse_row_cells(row_xml):
    """row XML → {컬럼letter: 값}. inlineStr와 <v> 모두 처리, 빈 셀 무시."""
    out = {}
    # <c r="AD12" t="inlineStr"><is><t>18111</t></is></c>  또는 <c r="Y12"><v>238.0</v></c>
    for m in re.finditer(r'<c r="([A-Z]+)\d+"[^>]*?>(.*?)</c>', row_xml):
        col, inner = m.group(1), m.group(2)
        v = None
        mt = re.search(r'<t[^>]*>(.*?)</t>', inner)
        if mt:
            v = mt.group(1)
        else:
            mv = re.search(r'<v>(.*?)</v>', inner)
            if mv: v = mv.group(1)
        if v is not None and v != "":
            out[col] = v
    return out

def stream_rows(xlsx_path, sheet="xl/worksheets/sheet1.xml"):
    """row 단위 제너레이터. 헤더(첫 row)는 따로 yield."""
    z = zipfile.ZipFile(xlsx_path)
    # 시트 경로 자동 탐색
    sheets = [n for n in z.namelist() if re.match(r'xl/worksheets/sheet\d+\.xml$', n)]
    sheet = sheets[0] if sheets else sheet
    buf = ""
    with z.open(sheet) as f:
        while True:
            chunk = f.read(1 << 20)  # 1MB
            if not chunk:
                break
            buf += chunk.decode("utf-8", errors="ignore")
            while True:
                i = buf.find("</row>")
                if i == -1:
                    break
                row = buf[:i + len("</row>")]
                buf = buf[i + len("</row>"):]
                yield row

def load_ets(path):
    """ETS master CSV → 매칭 키 set. 헤더에 '공장관리번호' 또는 '회사명'+'시군구명' 기대."""
    if not path or not os.path.exists(path):
        return None
    keys_id, keys_name = set(), set()
    with open(path, encoding="utf-8-sig") as f:
        rd = csv.DictReader(f)
        for row in rd:
            fid = (row.get("공장관리번호") or "").strip()
            if fid:
                keys_id.add(fid)
            co = (row.get("회사명") or "").strip()
            gu = (row.get("시군구명") or "").strip()
            if co:
                keys_name.add((co, gu))
    return {"id": keys_id, "name": keys_name}

def first_code(rep, full):
    """대표업종(AD) 우선, 없으면 업종코드(AF) 첫 코드."""
    for src in (rep, full):
        if src:
            c = re.split(r"[,\s]+", str(src).strip())[0]
            if c:
                return c[:5]
    return None

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("factory_xlsx")
    ap.add_argument("--mapping", default=os.path.join(os.path.dirname(__file__), "ksic_mapping.json"))
    ap.add_argument("--ets", default=None)
    ap.add_argument("--out", default=None)
    ap.add_argument("--max-rows", type=int, default=None, help="디버그용 행 제한")
    args = ap.parse_args()

    mapping, code2sec = load_mapping(args.mapping)
    sec_info = mapping["sectors"]
    ets = load_ets(args.ets)

    gen = stream_rows(args.factory_xlsx)
    header_xml = next(gen)
    name2col = col_letters_to_map(header_xml)

    # 필요한 컬럼 letter (이름 기반 → 연도별 순서 무관)
    def col(name): return name2col.get(name)
    C_REP  = col("대표업종");  C_FULL = col("업종코드")
    C_AREA = col("제조시설면적"); C_GU = col("시군구명"); C_SD = col("시도명")
    C_CO   = col("회사명");    C_FID = col("공장관리번호")
    C_ADDR = col("공장주소")

    if C_REP is None and C_FULL is None:
        sys.exit("[오류] '대표업종'/'업종코드' 컬럼을 찾을 수 없음. 헤더 확인 필요.")
    if C_AREA is None:
        sys.exit("[오류] '제조시설면적' 컬럼을 찾을 수 없음.")

    # 집계
    n_var = defaultdict(int)
    area_var = defaultdict(float)
    n_sector_total = defaultdict(int)   # 분야별 전체(대형+중소)
    n_total = 0
    n_bad_area = 0

    writer = None; fout = None
    if args.out:
        fout = open(args.out, "w", encoding="utf-8-sig", newline="")
        writer = csv.writer(fout)
        writer.writerow(["시도명","시군구명","회사명","공장주소","대표KSIC","sector","변수","제조시설면적","is_big"])

    for row_xml in gen:
        cells = parse_row_cells(row_xml)
        if not cells:
            continue
        n_total += 1
        if args.max_rows and n_total > args.max_rows:
            n_total -= 1; break

        code = first_code(cells.get(C_REP), cells.get(C_FULL))
        sec = code2sec.get(code) if code else None

        # 면적
        try:
            area = float(cells.get(C_AREA) or 0)
        except ValueError:
            area = 0.0; n_bad_area += 1

        # 대형/중소 판정
        is_big = False
        if sec:
            n_sector_total[sec] += 1
            if ets:
                fid = (cells.get(C_FID) or "").strip()
                co  = (cells.get(C_CO) or "").strip()
                gu  = (cells.get(C_GU) or "").strip()
                if (fid and fid in ets["id"]) or (co and (co, gu) in ets["name"]):
                    is_big = True

        # 변수 배정
        if sec and is_big:
            var = sec_info[sec]["big_var"]      # 대형: 실배출(ETS)로 별도 → 면적집계 제외
        elif sec:
            var = HIGH_OTHER                     # 중소 고배출
        else:
            var = LOW_OTHER                       # 나머지 전부

        n_var[var] += 1
        if not (sec and is_big):                 # 대형은 면적 합산 제외(이중계산 방지)
            area_var[var] += area

        if writer:
            writer.writerow([
                cells.get(C_SD,""), cells.get(C_GU,""), cells.get(C_CO,""),
                cells.get(C_ADDR,""), code or "", sec or "", var,
                f"{area:.2f}", int(is_big)
            ])

    if fout: fout.close()

    # ---------- 진단 출력 ----------
    print("="*64)
    print(f"파일: {os.path.basename(args.factory_xlsx)}")
    print(f"총 공장 수: {n_total:,}")
    print(f"ETS master: {'적용' if ets else '미적용(분야공장 전부 중소로 간주)'}")
    print("-"*64)
    order = ["①철강","②화학·정유","③시멘트","④발전","⑤고배출기타","⑥저배출기타"]
    print(f"{'변수':<14}{'공장수':>10}{'제조시설면적합(m²)':>22}")
    for v in order:
        print(f"{v:<14}{n_var.get(v,0):>10,}{area_var.get(v,0.0):>22,.0f}")
    print("-"*64)
    print("[분야 포착(대형+중소 합)]  *대형/중소 비중은 ETS 적용 시 의미]")
    for sec, info in sec_info.items():
        print(f"  {info['label']:<22}{n_sector_total.get(sec,0):>8,} 공장")
    if n_bad_area:
        print(f"[주의] 면적 파싱 실패 {n_bad_area}건(0 처리)")
    if args.out:
        print(f"[출력] 공장단위 결과 → {args.out}")
    print("="*64)

if __name__ == "__main__":
    main()
