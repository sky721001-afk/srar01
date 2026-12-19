"""年報前十大股東：從電子書 doc.twse.com.tw 抓每家「年報前十大股東相互間關係表」（F17，1 頁 PDF），
解析出每位前十大股東的名稱、股數、持股比率和基準日（停止過戶日），存成 CSV。

資料來源（免費、官方）：
  列檔：GET https://doc.twse.com.tw/server-java/t57sb01?step=1&colorchg=1&co_id=代號&year=民國年&mtype=F&
  下載：POST 同網址 step=9&kind=F&co_id=代號&filename=檔名 → 回傳頁面裡的 /pdf/... 連結
F17 是股東會那年上傳的（例如 2025_8039_20250527F17.pdf = 2025 股東會，基準日 114/03/29）。
解析：PDF 有文字的用表格解析；掃描圖檔用 OCR（tesseract 中文），OCR 的列會標「ocr」，可信度較低。

輸出（只寫 data/top10/）：
  data/top10/top10.csv  代號,股東會年,基準日,序,股東,股東key,股數,比率,來源,檔名
  data/top10/files.csv  代號,民國年,檔名,狀態,筆數,時間   （狀態：ok / ocr / noparse / nofile / dlfail）
用法：
  python top10.py --minutes 300                 全市場續跑（已處理過的檔跳過）
  python top10.py --codes 8039 4939 --dry       只印結果不存
"""
import argparse, csv, io, os, re, sys, time, unicodedata
from datetime import datetime

import requests, urllib3

urllib3.disable_warnings()
BASE = "https://doc.twse.com.tw/server-java/t57sb01"
OUT = "data/top10"
YEARS = [115, 114, 113, 112]          # 民國年（股東會那年），新到舊
DEBUG = False
GAP = 1.6                             # 每次查詢間隔（秒）；太快會「查詢過量」
S = requests.Session()
S.headers.update({"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
TOP_COLS = ["代號", "股東會年", "基準日", "序", "股東", "股東key", "股數", "比率", "來源", "檔名"]
FILE_COLS = ["代號", "民國年", "檔名", "狀態", "筆數", "時間"]


class Blocked(Exception):
    pass


def req(method, url, **kw):
    for k in range(5):
        try:
            r = S.request(method, url, timeout=(20, 90), verify=False, **kw)
        except Exception as e:
            print(f"   連線失敗 {type(e).__name__}，等一下再試", flush=True)
            time.sleep(15 * (k + 1))
            continue
        ctype = r.headers.get("content-type", "")
        if "pdf" not in ctype and "octet" not in ctype:
            r.encoding = "big5"
            if "查詢過量" in r.text[:3000]:
                print("   查詢過量，等 60 秒", flush=True)
                time.sleep(60)
                continue
        time.sleep(GAP)
        return r
    raise Blocked("一直連不上或一直查詢過量")


def list_f17(co, year):
    r = req("GET", f"{BASE}?step=1&colorchg=1&co_id={co}&year={year}&mtype=F&")
    names = re.findall(r"readfile2?\(\s*['\"]F['\"]\s*,\s*['\"]\w+['\"]\s*,\s*['\"]([^'\"]+\.pdf)['\"]", r.text)
    f17 = sorted({n for n in names if n.upper().endswith("F17.PDF")})
    return f17


def download(co, fn):
    r = req("POST", BASE, data={"step": "9", "kind": "F", "co_id": co, "filename": fn})
    m = re.search(r"href=['\"]?(/pdf/[^'\" >]+)", r.text, re.I)
    if not m:
        return None
    p = req("GET", "https://doc.twse.com.tw" + m.group(1))
    if p.status_code != 200 or not p.content.startswith(b"%PDF"):
        return None
    return p.content


# ---------- 解析 ----------
NUM = re.compile(r"^\d{1,3}(?:,\d{3})+$|^\d{4,}$")


def clean_num(s):
    if s is None:
        return None
    s = re.sub(r"\s+", "", str(s)).replace("，", ",")
    return int(s.replace(",", "")) if NUM.match(s) else None


def clean_pct(s):
    if s is None:
        return None
    s = re.sub(r"\s+", "", str(s)).replace("%", "")
    try:
        v = float(s)
        return v if 0 <= v <= 100 else None
    except ValueError:
        return None


def nfk(s):
    return unicodedata.normalize("NFKC", s or "")


def split_name(cell):
    """'元太科技工業(股)公司\n代表人：李政昊' → ('元太科技工業(股)公司', '李政昊')"""
    t = nfk(cell).replace("\n", "")
    t = re.sub(r"\s+", "", t)
    m = re.search(r"代表人[:：]?(.*)$", t)
    rep = m.group(1) if m else ""
    name = t[:m.start()] if m else t
    name = re.sub(r"[（(]註\d*[)）]", "", name)
    return name.strip("　 :："), rep


def holder_key(name):
    """跨年比對用：去掉公司型態字樣、括號、空白。"""
    k = nfk(name)
    k = re.sub(r"[\s　]", "", k)
    for w in ["股份有限公司", "(股)公司", "（股）公司", "有限公司", "股份公司", "公司"]:
        k = k.replace(nfk(w), "")
    k = re.sub(r"[()（）．.、,，]", "", k)
    return k


def find_date(text):
    t = nfk(text)[:1200]
    pat = r"(?<!\d)(\d{2,4})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日"
    ms = list(re.finditer(pat, t))
    # 優先：和「單位」「停止過戶」「基準日」同一行的日期
    pick = None
    for ln in t.splitlines():
        if re.search(r"單位|停止過戶|基準日|截至", ln):
            pick = re.search(pat, ln)
            if pick:
                break
    m = pick or (ms[0] if ms else None)
    if m:
        y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if y < 1000:
            y += 1911
        try:
            return datetime(y, mo, d).strftime("%Y-%m-%d")
        except ValueError:
            return ""
    m = re.search(r"(20\d\d)[/.-](\d{1,2})[/.-](\d{1,2})", t)
    if m:
        return f"{m.group(1)}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"
    return ""


def parse_tables(page):
    """回傳 [(股東, 股數, 比率)]。每位股東取第一列（本人持股）；代表人自己的持股列跳過。"""
    out = []
    for tb in page.extract_tables():
        prev = None
        for row in tb:
            if not row or len(row) < 3:
                continue
            cells = [c if c is not None else "" for c in row]
            # 找第一個像股數的格子
            idx = next((i for i, c in enumerate(cells[1:5], 1) if clean_num(c) is not None), None)
            name_cell = cells[0]
            if idx is None:
                continue
            shares = clean_num(cells[idx])
            pct = clean_pct(cells[idx + 1]) if idx + 1 < len(cells) else None
            if not nfk(name_cell).strip():
                continue                          # 沒名字的列＝上一位的代表人持股
            name, rep = split_name(name_cell)
            if not name or re.search(r"姓名|合計|總計", name):
                continue
            if prev and holder_key(name) == holder_key(prev) and rep:
                continue                          # 「同公司＋代表人」那列＝代表人自己的持股
            out.append((name, shares, pct))
            prev = name
    return out


LINE = re.compile(r"^(?P<name>[^\d]{2,}?)\s*(?P<sh>\d{1,3}(?:\s*,\s*\d{3})+)\s+(?P<pct>\d{1,2}\.\d{1,2})")


def parse_text(text):
    """表格抓不到時用文字：名稱在同一行或上一行，後面接股數、比率。"""
    out, pending = [], ""
    for ln in nfk(text).splitlines():
        ln = ln.strip()
        m = re.search(r"(\d{1,3}(?:\s*[,，]\s*\d{3})+)\s*[|]?\s*(\d{1,2}\.\d{1,2})", ln)
        if m:
            head = ln[:m.start()].strip()
            name = head if re.search(r"[\u4e00-\u9fffA-Za-z]{2,}", head) else pending
            name, rep = split_name(name)
            if name and not re.search(r"姓名|合計|單位", name) and not (out and holder_key(out[-1][0]) == holder_key(name)):
                out.append((name, int(re.sub(r"[\s,，]", "", m.group(1))), float(m.group(2))))
            pending = ""
        elif re.search(r"[\u4e00-\u9fff]{2,}", ln) and not re.search(r"持股|股數|比率|姓名|關係|配偶|單位|名稱|註", ln):
            pending = ln if not ln.startswith("代表人") else pending
    return out


def ocr_page(page):
    import pytesseract
    img = page.to_image(resolution=400).original.convert("L")
    img = img.point(lambda v: 255 if v > 170 else 0)
    t = pytesseract.image_to_string(img, lang="chi_tra+eng", config="--psm 6")
    if DEBUG:
        print("   --- OCR ---"); print(t[:2000])
    return t


def parse_pdf(b):
    import pdfplumber
    with pdfplumber.open(io.BytesIO(b)) as doc:
        page = doc.pages[0]
        text = page.extract_text() or ""
        if DEBUG:
            print("   --- 文字 ---"); print(text[:1500])
            for tb in page.extract_tables()[:2]:
                print("   --- 表格 ---")
                for row in tb[:24]:
                    print("   ", row)
        if text.strip():
            r1, r2 = parse_tables(page), parse_text(text)
            rows = r1 if len(r1) >= min(10, len(r2)) else r2
            if len(rows) >= 5:
                return find_date(text), rows, "text"
        try:
            t = ocr_page(page)
        except Exception as e:
            print("   OCR 失敗", type(e).__name__, e)
            return "", [], "ocr"
        return find_date(t), parse_text(t), "ocr"


# ---------- 存檔 ----------
def load_csv(path, cols):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def save_csv(path, cols, rows):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)
    os.replace(tmp, path)


def universe():
    codes = []
    with open("data/disp_sector.csv", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            c = r["代號"].strip()
            if re.fullmatch(r"[1-9]\d{3}", c):
                codes.append(c)
    return sorted(set(codes))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--codes", nargs="*")
    ap.add_argument("--minutes", type=float, default=300)
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--debug", action="store_true")
    ap.add_argument("--retry", default="", help="重做這些狀態的檔，例如 noparse,dlfail")
    a = ap.parse_args()
    global DEBUG
    DEBUG = a.debug
    t_end = time.time() + a.minutes * 60
    os.makedirs(OUT, exist_ok=True)
    tops = load_csv(f"{OUT}/top10.csv", TOP_COLS)
    files = load_csv(f"{OUT}/files.csv", FILE_COLS)
    retry = set(filter(None, a.retry.split(",")))
    done = {(r["代號"], r["民國年"]): r for r in files if r["狀態"] not in retry}
    codes = a.codes or universe()
    todo = [(c, y) for c in codes for y in YEARS if (c, str(y)) not in done or a.dry]
    print(f"股票 {len(codes)} 檔，待處理 {len(todo)} 個（代號×年）", flush=True)
    n_ok = n = 0
    last_save = time.time()
    stopped = False
    for c, y in todo:
        if time.time() > t_end:
            stopped = True
            break
        now = datetime.now().strftime("%Y-%m-%d %H:%M")
        try:
            fns = list_f17(c, y)
        except Blocked as e:
            print("被擋，先停：", e, flush=True)
            stopped = True
            break
        recs = []
        if not fns:
            recs.append({"代號": c, "民國年": y, "檔名": "", "狀態": "nofile", "筆數": 0, "時間": now})
        for fn in fns[-1:]:                      # 同年多份取最後一份（更正版）
            try:
                b = download(c, fn)
            except Blocked as e:
                print("被擋，先停：", e, flush=True)
                stopped = True
                break
            if not b:
                recs.append({"代號": c, "民國年": y, "檔名": fn, "狀態": "dlfail", "筆數": 0, "時間": now})
                continue
            try:
                date, rows, src = parse_pdf(b)
            except Exception as e:
                print(f"   {fn} 解析錯誤 {type(e).__name__} {e}")
                date, rows, src = "", [], "text"
            rows = [r for r in rows if r[1]][:12]
            st = ("ok" if src == "text" else "ocr") if len(rows) >= 5 else "noparse"
            recs.append({"代號": c, "民國年": y, "檔名": fn, "狀態": st, "筆數": len(rows), "時間": now})
            agm = 1911 + y
            new = [{"代號": c, "股東會年": agm, "基準日": date, "序": i + 1, "股東": nm, "股東key": holder_key(nm),
                    "股數": sh, "比率": "" if pct is None else pct, "來源": src, "檔名": fn}
                   for i, (nm, sh, pct) in enumerate(rows)]
            if a.dry:
                print(f"== {c} {y} {fn} 基準日 {date} {src} {len(rows)} 筆")
                for r in new:
                    print(f"   {r['序']:>2} {r['股東']} {r['股數']:,} {r['比率']}")
            else:
                tops = [t for t in tops if not (t["代號"] == c and t["股東會年"] == str(agm))] + new
            n_ok += st in ("ok", "ocr")
        if stopped:
            break
        n += 1
        if not a.dry:
            files = [f for f in files if not (f["代號"] == c and f["民國年"] == str(y))] + recs
            if time.time() - last_save > 300:
                save_csv(f"{OUT}/top10.csv", TOP_COLS, tops)
                save_csv(f"{OUT}/files.csv", FILE_COLS, files)
                last_save = time.time()
                print(f"  已存：處理 {n}，成功 {n_ok}；最後 {c} {y}", flush=True)
    if not a.dry:
        tops.sort(key=lambda r: (r["代號"], -int(r["股東會年"]), int(r["序"])))
        files.sort(key=lambda r: (r["代號"], -int(r["民國年"])))
        save_csv(f"{OUT}/top10.csv", TOP_COLS, tops)
        save_csv(f"{OUT}/files.csv", FILE_COLS, files)
    left = len(todo) - n
    print(f"這次處理 {n} 個，成功 {n_ok}；剩 {left}", flush=True)
    gh = os.environ.get("GITHUB_OUTPUT")
    if gh:
        with open(gh, "a") as f:
            f.write(f"left={left if not a.dry else 0}\n")


if __name__ == "__main__":
    main()
