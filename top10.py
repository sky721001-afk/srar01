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
_ROC = datetime.now().year - 1911
YEARS = [_ROC, _ROC - 1, _ROC - 2]     # 民國年（股東會那年），新到舊，跟著年份走（2026 年＝115、114、113）；更早的用 --years 加
DEBUG = False
GAP = 2.5                             # 每次查詢間隔（秒）；太快會「查詢過量」
S = requests.Session()
S.headers.update({"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
TOP_COLS = ["代號", "股東會年", "基準日", "序", "股東", "股東key", "股數", "比率", "來源", "檔名"]
FILE_COLS = ["代號", "民國年", "檔名", "狀態", "筆數", "時間"]


class Blocked(Exception):
    pass


def req(method, url, **kw):
    over = 0
    for k in range(12):
        try:
            r = S.request(method, url, timeout=(20, 90), verify=False, **kw)
        except Exception as e:
            print(f"   連線失敗 {type(e).__name__}，等一下再試", flush=True)
            time.sleep(min(15 * (k + 1), 120))
            continue
        ctype = r.headers.get("content-type", "")
        if "pdf" not in ctype and "octet" not in ctype:
            r.encoding = "big5"
            if "查詢過量" in r.text[:3000]:
                over += 1
                w = min(90 * over, 300)
                print(f"   查詢過量，等 {w} 秒", flush=True)
                time.sleep(w)
                continue
        time.sleep(GAP)
        return r
    raise Blocked("一直連不上或一直查詢過量")


def list_all(co):
    """一次列出這家全部年份的股東會檔（year 空白）。回傳 {民國年(股東會那年): (F17 清單, F04 清單)}。
    檔名像 2025_8039_20250527F17.pdf，第 3 段是股東會日期。"""
    r = req("GET", f"{BASE}?step=1&colorchg=1&co_id={co}&year=&mtype=F&")
    names = set(re.findall(r"readfile2?\(\s*['\"]F['\"]\s*,\s*['\"]\w+['\"]\s*,\s*['\"]([^'\"]+\.pdf)['\"]", r.text))
    out = {}
    for n in sorted(names):
        m = re.match(r"\d{4}_\w+?_(\d{4})\d{4}(F17|F04)\.pdf$", n, re.I)
        if not m:
            continue
        y = int(m.group(1)) - 1911
        f17, f04 = out.setdefault(y, ([], []))
        (f17 if m.group(2).upper() == "F17" else f04).append(n)
    return out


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


CN = {"〇": 0, "零": 0, "○": 0, "一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}


def cn_num(t):
    """一百一十四 → 114；十二 → 12；二十 → 20"""
    t = t.replace("百", "百").replace("壹", "一")
    if not t:
        return None
    if all(c in CN for c in t):
        return int("".join(str(CN[c]) for c in t))
    total, cur = 0, 0
    for c in t:
        if c in CN:
            cur = CN[c]
        elif c == "十":
            total += (cur or 1) * 10; cur = 0
        elif c == "百":
            total += (cur or 1) * 100; cur = 0
        else:
            return None
    return total + cur


def cn_date(t):
    m = re.search(r"民國\s*([一二三四五六七八九十百〇零○]+)\s*年\s*([一二三四五六七八九十]+)\s*月\s*([一二三四五六七八九十]+)\s*日", t)
    if not m:
        return ""
    y, mo, d = cn_num(m.group(1)), cn_num(m.group(2)), cn_num(m.group(3))
    try:
        return datetime(y + 1911, mo, d).strftime("%Y-%m-%d")
    except Exception:
        return ""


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
    return cn_date(t)


def parse_tables(page, tables=None):
    """回傳 [(股東, 股數, 比率)]。每位股東取第一列（本人持股）；代表人自己的持股列跳過。"""
    out = []
    for tb in (tables if tables is not None else page.extract_tables()):
        prev = None
        for row in tb:
            if not row or len(row) < 3:
                continue
            cells = [c if c is not None else "" for c in row]
            # 公司股東常把「公司持股\n代表人持股」擠在同一格：數字格只取第一行（公司本身）
            cells = [cells[0]] + [c.split("\n")[0] if "\n" in c and re.match(r"\s*[\d,，.%]+\s*\n", c) else c for c in cells[1:]]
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


_ENGINE = None


def ocr_page(page):
    """RapidOCR（PaddleOCR 模型，中文較準）：依每個字塊的高度位置組回一行一行的文字。"""
    global _ENGINE
    try:
        import numpy as np
        if _ENGINE is None:
            from rapidocr_onnxruntime import RapidOCR
            _ENGINE = RapidOCR()
        img = np.array(page.to_image(resolution=300).original.convert("RGB"))
        res, _ = _ENGINE(img)
        boxes = []
        for box, txt_, score in res or []:
            ys = [p[1] for p in box]; xs = [p[0] for p in box]
            boxes.append(((min(ys) + max(ys)) / 2, max(ys) - min(ys), min(xs), txt_))
        if not boxes:
            return ""
        h = sorted(b[1] for b in boxes)[len(boxes) // 2] or 10
        boxes.sort()
        lines, cur, cy = [], [], None
        for b in boxes:
            if cy is None or abs(b[0] - cy) <= h * 0.5:
                cur.append(b); cy = b[0] if cy is None else (cy + b[0]) / 2
            else:
                lines.append(cur); cur, cy = [b], b[0]
        lines.append(cur)
        t = "\n".join(" ".join(x[3] for x in sorted(l, key=lambda z: z[2])) for l in lines)
        try:                                   # OCR 模型常吐簡體字，轉回繁體
            from opencc import OpenCC
            t = OpenCC("s2t").convert(t)
        except Exception:
            pass
        if DEBUG:
            print("   --- OCR(rapid) ---"); print(t[:2500])
        return t
    except Exception as e:
        print("   RapidOCR 失敗，改用 tesseract：", type(e).__name__, e)
    return ocr_tess(page)


def ocr_tess(page):
    import pytesseract
    img = page.to_image(resolution=400).original.convert("L")
    img = img.point(lambda v: 255 if v > 170 else 0)
    t = pytesseract.image_to_string(img, lang="chi_tra+eng", config="--psm 6")
    if DEBUG:
        print("   --- OCR ---"); print(t[:2000])
    return t


KEY = re.compile(r"前十名之?股東|前十大股東")


def merge_rows(acc, rows):
    keys = {holder_key(r[0]) for r in acc}
    for r in rows:
        k = holder_key(r[0])
        if k and k not in keys and len(acc) < 10:
            acc.append(r); keys.add(k)
    return acc


SECTION = re.compile(r"(?m)^\s*[一二三四五六七八九十]+\s*、")


def section_part(page, first):
    """年報：第一頁從「前十名之股東」標題往下切；續頁從頁首切到下一個「九、」之類的標題。
    回傳 (切好的頁面區塊, 文字, 表格清單)。"""
    top, bottom = 0, page.height
    if first:
        hits = page.search(r"前十名之?股東|前十大股東")
        if not hits:
            return None, "", []
        top = hits[0]["top"]
    for h in page.search(r"(?m)^[一二三四五六七八九十]+、"):
        if h["top"] > top + 30:
            bottom = h["top"]
            break
    crop = page.crop((0, top, page.width, bottom))
    text = crop.extract_text() or ""
    tables = crop.extract_tables()
    return crop, text, tables[:1]


def parse_pdf(b, annual=False):
    """F17：看全部頁（最多 4 頁）；年報 F04：找有「前十名之股東」標題且有股數的那頁，只看標題下面第一個表，必要時接下一頁。
    回傳 (基準日, [(股東, 股數, 比率)], 來源 text/ocr)。"""
    import pdfplumber
    with pdfplumber.open(io.BytesIO(b)) as doc:
        pages = doc.pages
        if annual:
            first = None
            for i, pg in enumerate(pages):
                t = pg.extract_text() or ""
                if KEY.search(t) and "相互間" in t and len(re.findall(r"\d{1,3}(?:,\d{3}){1,}", t[KEY.search(t).start():])) >= 3:
                    first = i
                    break
            if first is None:
                return "", [], "text"
            date, rows = "", []
            for k, i in enumerate([first, first + 1]):
                if i >= len(pages) or len(rows) >= 10:
                    break
                crop, text, tables = section_part(pages[i], k == 0)
                if crop is None:
                    break
                if DEBUG:
                    print(f"   --- 年報第{i+1}頁（切過）---"); print(text[:1500])
                    for tb in tables:
                        for row in tb[:24]:
                            print("   ", row)
                if k == 0:
                    date = find_date(text) or find_date(pages[i].extract_text() or "")
                elif not re.search(r"\d{1,3}(?:,\d{3}){2,}", text[:800]):
                    break
                r1, r2 = parse_tables(crop, tables), parse_text(text)
                merge_rows(rows, r1 if len(r1) >= min(5, len(r2)) or len(r1) >= len(r2) else r2)
            return date, rows, "text"
        idx = list(range(min(4, len(pages))))
        date, rows, scanned = "", [], []
        for i in idx:
            page = pages[i]
            text = page.extract_text() or ""
            if DEBUG:
                print(f"   --- 第{i+1}頁文字 ---"); print(text[:1500])
                for tb in page.extract_tables()[:2]:
                    print("   --- 表格 ---")
                    for row in tb[:24]:
                        print("   ", row)
            nnum = len(re.findall(r"\d{1,3}(?:,\d{3})+", text))
            if nnum >= 2 or (nnum >= 1 and rows and len(rows) < 10):   # 續頁可能只剩第10名一列
                date = date or find_date(text)
                r1, r2 = parse_tables(page), parse_text(text)
                merge_rows(rows, r1 if len(r1) >= min(5, len(r2)) or len(r1) >= len(r2) else r2)
            else:
                scanned.append(page)
        if len(rows) >= 5 or not scanned:
            return date, rows, "text"
        odate, orows = date, list(rows)
        for page in scanned[:3]:
            t = ocr_page(page)
            odate = odate or find_date(t)
            merge_rows(orows, parse_text(t))
        return odate, orows, "ocr"


def clean_rows(rows):
    """檢查：同一份名冊裡 股數÷持股比率 應該差不多（＝總股數÷100）；差太多的列是別的表混進來的，丟掉。
    名稱裡混進的前一欄文字（例如「---」前面）去掉。依股數由大到小排。"""
    out = []
    for nm, sh, pct in rows:
        if not sh:
            continue
        nm = nm.split("---")[-1].strip("-")
        nm = re.sub(r"^[\d,.%]+", "", nm)
        if not nm or re.search(r"\d{1,3},\d{3}", nm):
            continue
        out.append((nm, sh, pct))
    ratios = sorted(sh / pct for nm, sh, pct in out if pct)
    if len(ratios) >= 3:
        med = ratios[len(ratios) // 2]
        out = [r for r in out if r[2] and abs(r[1] / r[2] / med - 1) <= 0.08]
    out.sort(key=lambda r: -r[1])
    return out[:10]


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


def push_partial():
    import subprocess
    cmd = ("git add data/top10 && (git diff --cached --quiet || (git -c user.name=bot -c user.email=bot@users.noreply.github.com "
           "commit -qm 'top10 shareholders (partial)' && for i in 1 2 3 4; do git pull -q --rebase -X theirs && git push -q && break; "
           "git rebase --abort 2>/dev/null; sleep 15; done))")
    r = subprocess.run(cmd, shell=True, capture_output=True, text=True)
    print("  途中存回 GitHub：", "好" if r.returncode == 0 else r.stderr[-300:], flush=True)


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
    ap.add_argument("--push", action="store_true", help="跑的途中每 25 分鐘先存回 GitHub 一次")
    ap.add_argument("--retry", default="", help="重做這些狀態的檔，例如 noparse,dlfail；short＝不到10筆的")
    ap.add_argument("--years", default="", help="民國年，逗號分隔，例如 112,111；預設 115,114,113")
    a = ap.parse_args()
    global DEBUG
    DEBUG = a.debug
    t_end = time.time() + a.minutes * 60
    os.makedirs(OUT, exist_ok=True)
    tops = load_csv(f"{OUT}/top10.csv", TOP_COLS)
    files = load_csv(f"{OUT}/files.csv", FILE_COLS)
    retry = set(filter(None, a.retry.split(",")))
    tried_fn = f"{OUT}/short_tried.txt"         # 「不到10筆」重抓過的，接力時不要再抓一次
    tried = set(open(tried_fn).read().split()) if os.path.exists(tried_fn) else set()
    short = lambda r: ("short" in retry and r["狀態"] in ("ok", "ocr") and int(r["筆數"] or 0) < 10
                       and f'{r["代號"]}_{r["民國年"]}' not in tried)
    old_n = {(r["代號"], r["民國年"]): int(r["筆數"] or 0) for r in files}
    done = {(r["代號"], r["民國年"]): r for r in files if r["狀態"] not in retry and not short(r)}
    years = [int(x) for x in a.years.split(",") if x.strip()] or YEARS
    codes = a.codes or universe()
    todo = [(c, y) for c in codes for y in years if (c, str(y)) not in done or a.dry]
    listing = {}
    print(f"股票 {len(codes)} 檔，待處理 {len(todo)} 個（代號×年）", flush=True)
    n_ok = n = 0
    last_save = last_push = time.time()
    stopped = False
    for c, y in todo:
        if time.time() > t_end:
            stopped = True
            break
        now = datetime.now().strftime("%Y-%m-%d %H:%M")
        try:
            if c not in listing:
                listing.clear()
                listing[c] = list_all(c)
            fns, f04s = listing[c].get(y, ([], []))
        except Blocked as e:
            print("被擋，先停：", e, flush=True)
            stopped = True
            break
        recs = []
        if not fns and not f04s:
            recs.append({"代號": c, "民國年": y, "檔名": "", "狀態": "nofile", "筆數": 0, "時間": now})
        for fn in (fns[-1:] or f04s[-1:]):        # 同年多份取最後一份（更正版）
            date, rows, src = "", [], "text"
            tries = [(fn, False)] + ([(f04s[-1], True)] if f04s and fn != f04s[-1] else [])
            if fn in f04s:
                tries = [(fn, True)]
            for tfn, annual in tries:
                try:
                    b = download(c, tfn)
                except Blocked as e:
                    print("被擋，先停：", e, flush=True)
                    stopped = True
                    break
                if not b:
                    continue
                try:
                    d2, r2, s2 = parse_pdf(b, annual=annual)
                except Exception as e:
                    print(f"   {tfn} 解析錯誤 {type(e).__name__} {e}")
                    d2, r2, s2 = "", [], "text"
                r2 = clean_rows(r2)
                if s2 == "text" and len(r2) >= 5:
                    date, rows, src, fn = d2, r2, "text", tfn
                    break
                if len(r2) > len(rows) or (len(r2) == len(rows) and s2 == "text"):
                    date, rows, src, fn = d2 or date, r2, s2, tfn
                date = date or d2
            if stopped:
                break
            if not rows and src == "text" and not date:
                recs.append({"代號": c, "民國年": y, "檔名": fn, "狀態": "dlfail" if not b else "noparse", "筆數": 0, "時間": now})
                continue
            rows = rows[:10]
            if not a.dry and len(rows) <= old_n.get((c, str(y)), 0) and (c, str(y)) in {(f["代號"], f["民國年"]) for f in files if f["狀態"] in ("ok", "ocr")}:
                recs = None                           # 重抓沒比較多，保留原本的
                break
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
        if "short" in retry and not a.dry:
            tried.add(f"{c}_{y}")
            with open(tried_fn, "a") as f:
                f.write(f"{c}_{y}\n")
        if not a.dry and recs is not None:
            files = [f for f in files if not (f["代號"] == c and f["民國年"] == str(y))] + recs
            if time.time() - last_save > 300:
                save_csv(f"{OUT}/top10.csv", TOP_COLS, tops)
                save_csv(f"{OUT}/files.csv", FILE_COLS, files)
                last_save = time.time()
                print(f"  已存：處理 {n}，成功 {n_ok}；最後 {c} {y}", flush=True)
                if a.push and time.time() - last_push > 1500:
                    push_partial()
                    last_push = time.time()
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
