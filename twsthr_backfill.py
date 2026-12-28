"""一次性：從神秘金字塔（norway.twsthr.info）補 2026 年以前的集保週資料到 data/tdcc/前兩碼.csv。
只補官方資料開始（2026/01/02）以前的週；官方已有的週一律不動。補完就刪掉這支和它的流程。
1000 張以上張數網站沒給，用 集保總張數 × 1000張比例 ÷ 100 估。"""
import csv, html, os, re, sys, time, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tdcc import DIR, load, save, push

CUT = "2026/01/02"
NONE = os.path.join(DIR, "_twsthr_none.txt")
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36",
      "Accept-Language": "zh-TW,zh;q=0.9"}
N = r"([\d,]+(?:\.\d+)?)"
PAT = re.compile(r"(20\d{6})\s+" + r"\s+".join([N] * 12))
f = lambda s: float(s.replace(",", ""))
r2 = lambda v: f"{v:.2f}".rstrip("0").rstrip(".") if "." in f"{v:.2f}" else str(v)


def fetch(c):
    u = f"https://norway.twsthr.info/StockHolders.aspx?stock={c}"
    for i in range(3):
        try:
            b = urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60).read().decode("utf-8", "replace")
            break
        except Exception as e:
            err = type(e).__name__
            time.sleep(30 * (i + 1))
    else:
        return None, err
    t = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"<script.*?</script>", "", b, flags=re.S))))
    i = t.find(">400張 大股東 持有張數")
    if i < 0:
        return [], "no-table"
    j = t.find("小於 1張", i)
    out = []
    for r in PAT.findall(t[i:j if j > 0 else None]):
        d = f"{r[0][:4]}/{r[0][4:6]}/{r[0][6:]}"
        if d >= CUT:
            continue
        tot, p10 = f(r[1]), f(r[11])
        out.append([c, d, str(int(f(r[2]))), str(int(f(r[6]))), r2(f(r[5])), str(int(f(r[10]))), r2(p10),
                    str(int(f(r[4]))), str(round(tot * p10 / 100))])
    return out, ""


def main():
    minutes = float(sys.argv[sys.argv.index("--minutes") + 1]) if "--minutes" in sys.argv else 330
    t0 = time.time()
    pres = sorted(p[:-4] for p in os.listdir(DIR) if re.fullmatch(r"\d\d\.csv", p))
    none = set(open(NONE).read().split()) if os.path.exists(NONE) else set()
    todo, fails, added, done = [], 0, 0, 0
    for p in pres:
        rows = load(p)
        have_old = {k[0] for k in rows if k[1] < CUT}
        cs = sorted({k[0] for k in rows} - have_old - none)
        todo += [(p, c) for c in cs]
    print("要補", len(todo), "檔", flush=True)
    last_push, cur, rows = time.time(), None, None
    for n, (p, c) in enumerate(todo):
        if time.time() - t0 > minutes * 60:
            print("時間到，下次接著補", flush=True)
            break
        if p != cur:
            if cur:
                save(cur, rows)
            cur, rows = p, load(p)
        got, err = fetch(c)
        if got is None:
            fails += 1
            print(c, "連線失敗", err, flush=True)
            if fails >= 20:
                print("連續失敗太多，先停", flush=True)
                break
            continue
        fails = 0
        done += 1
        if not got:
            none.add(c)
        for r in got:
            if (c, r[1]) not in rows:
                rows[(c, r[1])] = r
                added += 1
        if n % 100 == 0:
            print(n, "/", len(todo), c, len(got), "週", flush=True)
        if time.time() - last_push > 20 * 60:
            save(cur, rows)
            open(NONE, "w").write("\n".join(sorted(none)))
            push("tdcc history backfill (twsthr)")
            last_push = time.time()
        time.sleep(4)
    if cur:
        save(cur, rows)
    open(NONE, "w").write("\n".join(sorted(none)))
    push("tdcc history backfill (twsthr)")
    left = len(todo) - done
    print("補了", done, "檔，新增", added, "筆，沒資料", len(none), "檔，剩", left, flush=True)
    open("left.txt", "w").write(str(left))


if __name__ == "__main__":
    main()
