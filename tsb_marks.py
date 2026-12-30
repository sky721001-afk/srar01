"""潛龍鏡庫藏股標記：data/tsb/tsb.csv → data/tsb/marks/<代號前兩碼>.json，{代號: [每次買回…]}。
另外推估「哪個分點在幫公司買」：預定期間內淨買超最多的分點，淨買張數接近公司申報的實際買回張數（0.6～1.4 倍）、
且比第二名多 1.5 倍以上，才標。還在執行中（沒有申報買回張數）的，只在「以前某次也推估是它、這次它也在買」時標。
結果存 data/tsb/brest.json 當快取，執行完畢又已算過的不重算。分點資料只有 data/branch 起始日（2023/12/19）以後。
python tsb_marks.py [--fetch-branch]   （--fetch-branch：在 GitHub Actions 只抓需要的分點檔）
"""
import csv, datetime, json, os, subprocess, sys
from collections import defaultdict

D = "data/tsb"
BR = "data/branch"
SINCE = "2016/01/01"


def num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def load_rows():
    with open(f"{D}/tsb.csv", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def br_days(fetch):
    if fetch:
        subprocess.run(["git", "sparse-checkout", "add", f"/{BR}/index.csv"], check=True)
    with open(f"{BR}/index.csv", encoding="utf-8-sig") as f:
        return [r["日期"] for r in csv.DictReader(f)]


def day_file(d, code):
    return f"{BR}/{d[:4]}/{d[5:7]}{d[8:10]}/{code[:2]}.csv"


def main():
    fetch = "--fetch-branch" in sys.argv
    rows = [r for r in load_rows() if r["起"] and r["起"] >= SINCE]
    days = br_days(fetch)
    d0, d1 = days[0], days[-1]
    cache = {}
    if os.path.exists(f"{D}/brest.json"):
        cache = json.load(open(f"{D}/brest.json", encoding="utf-8"))
    todo = []
    for r in rows:
        key = r["代號"] + "|" + r["決議日"]
        if r["起"] < d0 or r["起"] > d1:
            continue
        settled = r["完畢"] == "Y" and r["迄"] < d1
        if key in cache and settled:
            continue
        ds = [d for d in days if r["起"] <= d <= min(r["迄"], d1)]
        if ds:
            todo.append((key, r, ds))
    print(f"要算分點推估 {len(todo)} 次（快取 {len(cache)}）", flush=True)
    if fetch and todo:
        need = sorted({day_file(d, r["代號"]) for _, r, ds in todo for d in ds})
        for i in range(0, len(need), 400):
            subprocess.run(["git", "sparse-checkout", "add"] + ["/" + p for p in need[i:i + 400]], check=True)
        print(f"抓分點檔 {len(need)} 個", flush=True)
    filecache = {}

    def day_rows(d, code):
        p = day_file(d, code)
        if p not in filecache:
            m = defaultdict(list)
            if os.path.exists(p):
                with open(p, encoding="utf-8-sig") as f:
                    for x in csv.DictReader(f):
                        m[x["代號"]].append((x["分點"], int(float(x["買進"] or 0)), int(float(x["賣出"] or 0))))
            filecache[p] = m
            if len(filecache) > 3000:
                filecache.pop(next(iter(filecache)))
        return filecache[p].get(code, [])

    # 先算執行完畢的，再算進行中的（要用以前推估到的分點）
    todo.sort(key=lambda t: (t[1]["完畢"] != "Y", t[1]["起"]))
    for key, r, ds in todo:
        net, bd = defaultdict(int), defaultdict(int)
        for d in ds:
            for b, x, y in day_rows(d, r["代號"]):
                net[b] += x - y
                if x > y:
                    bd[b] += 1
        top = sorted(net.items(), key=lambda kv: -kv[1])[:3]
        got = num(r["已買股數"])
        res = dict(n=len(ds), top=[[b, v, bd[b]] for b, v in top])
        if got is not None and r["完畢"] == "Y":
            B = got / 1000
            res["b"] = round(B)
            if B >= 20 and top and top[0][1] > 0:
                v1, v2 = top[0][1], (top[1][1] if len(top) > 1 else 0)
                ratio = v1 / B
                res["ratio"] = round(ratio, 2)
                if 0.6 <= ratio <= 1.4 and (v2 <= 0 or v1 >= 1.5 * v2):
                    res["br"] = top[0][0]
        else:
            prev = [c.get("br") for k, c in cache.items() if k.split("|")[0] == r["代號"] and c.get("br") and k != key]
            for b in reversed(prev):
                if net.get(b, 0) > 0 and bd.get(b, 0) >= 2:
                    res["br"] = b; res["prev"] = 1
                    break
        cache[key] = res
    json.dump(cache, open(f"{D}/brest.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    ok = sum(1 for c in cache.values() if c.get("br") and not c.get("prev"))
    tried = sum(1 for c in cache.values() if c.get("b", 0) >= 20)
    print(f"推估到執行分點 {ok}/{tried}（進行中沿用 {sum(1 for c in cache.values() if c.get('prev'))}）", flush=True)

    M = defaultdict(dict)
    for r in rows:
        key = r["代號"] + "|" + r["決議日"]
        c = cache.get(key, {})
        got = num(r["已買股數"])
        ev = dict(a=r["決議日"], s=r["起"], e=r["迄"], g=r["目的"], q=round((num(r["預定股數"]) or 0) / 1000),
                  lo=num(r["價低"]), hi=num(r["價高"]), y=r["完畢"] == "Y")
        if got is not None and r["完畢"] == "Y":
            ev.update(b=round(got / 1000), r=num(r["執行率"]), px=num(r["均價"]), pc=num(r["佔股本"]))
            if r["原因"]:
                ev["why"] = r["原因"][:60]
        if c.get("br"):
            q = next((v for b, v, _ in c["top"] if b == c["br"]), 0)
            ev["br"] = [c["br"], q] + ([1] if c.get("prev") else [])
        M[r["代號"][:2]].setdefault(r["代號"], []).append(ev)
    os.makedirs(f"{D}/marks", exist_ok=True)
    for f in os.listdir(f"{D}/marks"):
        os.remove(f"{D}/marks/{f}")
    for nn, m in M.items():
        json.dump(m, open(f"{D}/marks/{nn}.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(f"標記 {sum(len(v) for m in M.values() for v in m.values())} 次、{sum(len(m) for m in M.values())} 檔", flush=True)


if __name__ == "__main__":
    main()
