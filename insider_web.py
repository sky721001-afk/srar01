"""內部人頁用的資料：把 data/insider_p 的逐人異動「歸戶」，每檔股票一個小檔，網頁打開只讀一個檔就好。

歸戶規則（頁面每位本人底下依序列出：本人 → 配偶及未成年子女 → 利用他人名義持有者）：
  1. 本人列：歸自己。法人（名稱含 公司／基金會／銀行…）自己是內部人時先歸法人。
  2. 配偶及未成年子女列：歸上面那位本人，帳戶記「家人」。
  3. 利用他人名義持有者列：歸上面那位本人，帳戶記那個名義人（例如某某投資公司）。
     若同一個法人帳戶也以法人本人列出現，合併成一筆、歸給那位自然人。
  4. 同一個帳戶在不同身份別重複列出（董事長本人＋大股東本人、法人代表＋總經理…），用「帳戶＋增減數字＋月底持股」去重，只算一次。
  5. 名義人自己也是內部人（以本人列出）時，算他本人的，不再算進別人的名義帳戶。
  6. 夫妻都是內部人時，同一個帳戶會以甲的「本人」和乙的「家人」各列一次 → 家人那筆拿掉。
戰績只算「自有股數（集中）」的淨買賣；其它原因移轉、私募、信託不算，另外註明。
法人單月淨增加 ≥500 張且同時設質、或 ≥1000 張：疑非市場買進，標記排除。

輸出：
  data/insider_web/<代號>.json   一檔一個：月收盤、還原因子 fp/fs、六面板（董事長/總經理/財務主管/董監整體/私募/設質）、每位內部人的逐月事件
  data/insider_web/index.json    已涵蓋的月份、每月抓了幾檔、更新時間
"""
import glob, json, os, re
from collections import defaultdict
from datetime import datetime, timedelta, timezone

import pandas as pd

from mops_insider import dedupe

SRC = "data/insider_p"
OUT = "data/insider_web"
AMT = ["集中增", "其它增", "私募增", "信託增", "設質", "集中減", "其它減", "私募減", "信託減", "解質"]
COMPANY = re.compile(r"(公司|基金會|銀行|證券|農會|漁會|合作社|有限|股份)")


def role_pri(r):
    if r.startswith("董事長"): return 0
    if r.startswith("總經理"): return 1
    if r.startswith("副總經理"): return 2
    if "財務" in r: return 3
    if "會計" in r: return 4
    if "經理" in r or "協理" in r: return 5
    if r.startswith("董事"): return 6
    if r.startswith("獨立董事"): return 7
    if "監察人" in r: return 8
    if r.startswith("大股東"): return 9
    return 10


def role_label(r):
    r = re.sub(r"之?法人代表人$", "（法人代表）", r)
    r = re.sub(r"本人$", "", r)
    return r


def L(x):
    """股 → 張，最多 3 位小數。"""
    v = round(x / 1000, 3)
    return int(v) if v == int(v) else v


def resolve(rows):
    """一檔一個月的異動列（已依頁面順序）→ 歸戶後的事件清單。"""
    ev = {}
    for r in rows:
        role, name = r["身份別"], r["姓名"]
        sig = tuple(int(r[k]) for k in AMT) + (int(r["月底持股"]),)
        base = dict(sig=sig, amt={k: int(r[k]) for k in AMT}, pset=int(r["設質"]))
        if "配偶及未成年子女" in role:
            owner = r["頭"]
            if not owner:
                continue
            key = ("fam", owner, sig)
            old = ev.get(key)
            if not old:
                ev[key] = dict(base, owner=owner, role=r["頭身份"], roles={r["頭身份"]}, acct="家人", kind="family")
            else:
                old["roles"].add(r["頭身份"])
            continue
        if "利用他人名義" in role:
            owner = r["頭"]
            if not owner or not name:
                continue
            key = ("acct", name, sig)
            old = ev.get(key)
            if not old:
                ev[key] = dict(base, owner=owner, role=r["頭身份"], roles={r["頭身份"]}, acct=name, kind="nominee")
            elif old["kind"] == "company" or (old["kind"] == "nominee" and COMPANY.search(old["owner"]) and not COMPANY.search(owner)):
                old.update(owner=owner, role=r["頭身份"], roles={r["頭身份"]}, kind="nominee")
            elif old["owner"] == owner:
                old["roles"].add(r["頭身份"])
            continue
        if not name:
            continue
        if COMPANY.search(name):
            key = ("acct", name, sig)
            if key not in ev:
                ev[key] = dict(base, owner=name, role=role, roles={role}, acct=name, kind="company")
            elif ev[key]["owner"] == name:
                ev[key]["roles"].add(role)
        else:
            key = ("self", name, sig)
            old = ev.get(key)
            if not old:
                ev[key] = dict(base, owner=name, role=role, roles={role}, acct="本人", kind="self")
            else:
                old["roles"].add(role)
    out = list(ev.values())
    selfs = {(e["owner"], e["sig"]) for e in out if e["kind"] == "self"}
    out = [e for e in out if not (e["kind"] == "nominee" and (e["acct"], e["sig"]) in selfs)]   # 名義人自己也是內部人：算他本人的
    prim = {e["sig"]: e["owner"] for e in out if e["kind"] != "family"}
    return [e for e in out if e["kind"] != "family" or e["sig"] not in prim or prim[e["sig"]] == e["owner"]]


def panels(rows):
    """六面板（照使用者 Excel/VBA 的算法，同 mops_insider.summarize）：董事長、總經理、財務主管、董監整體、私募、設質（張）。"""
    rs, prev = [], ""
    for r in rows:
        nm = r["姓名"] or (r["頭"] + "★家人" if r["頭"] else prev + "★家人")
        prev = nm
        rs.append({"ident": r["身份別"], "name": nm, "buy": r["集中增"], "sell": r["集中減"], "pri": r["私募增"],
                   "pledge": r["設質"], "unpledge": r["解質"]})
    u = dedupe(rs)
    net = lambda xs: sum(x["buy"] - x["sell"] for x in xs)
    return [L(net([x for x in u if "董事長" in x["ident"]])), L(net([x for x in u if "總經理" in x["ident"]])),
            L(net([x for x in u if "財務部門主管" in x["ident"]])), L(net(u)),
            L(sum(x["pri"] for x in u)), L(sum(x["pledge"] - x["unpledge"] for x in u))]


def load_vba():
    """使用者 Excel 口徑的六面板（data/insider_YYYY.csv，2024/10 起）；有就優先用。"""
    out = {}
    for p in glob.glob("data/insider_20*.csv"):
        d = pd.read_csv(p, dtype={"資料年月": str, "代號": str}, encoding="utf-8-sig")
        for t in d.itertuples(index=False):
            v = [t.董事長, t.總經理, t.財務主管, t.統計買賣超, t.私募, t.設質]
            out[(t.代號, t.資料年月)] = [int(x) if float(x) == int(x) else round(float(x), 3) for x in v]
    return out


def load_close():
    """月底收盤：2023/12 起用 price_monthly.csv，更早的用 price_monthend_old.csv（有的話）。"""
    out = defaultdict(dict)
    for p in ("data/price_monthend_old.csv", "data/price_monthly.csv"):
        if not os.path.exists(p):
            continue
        d = pd.read_csv(p, dtype={"資料年月": str, "代號": str}, encoding="utf-8-sig")
        for t in d[["資料年月", "代號", "月底收盤"]].dropna().itertuples(index=False):
            out[t[1]][t[0]] = float(t[2])
    return out


ADJ_FILES = ("data/k/corpact.csv", "data/k/parchg.csv", "data/k/corpact_old.csv", "data/k/parchg_old.csv")


def load_adj():
    """還原用的事件（除權息、減資、變更面額；近 3 年 corpact.csv＋更早的 corpact_old.csv）。
    回傳 {代號: [(日期 yyyymmdd, 價格因子, 股數因子), ...]}；價格因子＝參考價÷前收，股數因子（權、減資、面額）＝前收÷參考價。"""
    seen, out = set(), defaultdict(list)
    for p in ADJ_FILES:
        if not os.path.exists(p):
            continue
        d = pd.read_csv(p, dtype={"代號": str}, encoding="utf-8-sig")
        for t in d.itertuples(index=False):
            k = (t.代號, t.日期, str(t.類型))
            if k in seen or not (t.前收 > 0 and t.參考價 > 0):
                continue
            seen.add(k)
            share = any(x in str(t.類型) for x in ("權", "減資", "面額"))
            out[t.代號].append((int(str(t.日期).replace("/", "")), t.參考價 / t.前收, t.前收 / t.參考價 if share else 1.0))
    return out


def month_factors(evs, yms):
    """每個月底以後（不含）所有事件的乘積：月收盤乘 fp＝還原價；那個月的張數乘 fs＝換算成現在的股數。
    只存「變動點」：{年月: 因子} 表示從這個月起都用這個因子，到下一個變動點為止（最前面是 1 就不寫）。"""
    fp, fs = {}, {}
    pa = pb = 1.0
    for ym in sorted(yms):
        y, m = int(ym[:-2]) + 1911, int(ym[-2:])
        d = y * 10000 + m * 100 + 31
        a = b = 1.0
        for dd, p, s in evs:
            if dd > d:
                a *= p
                b *= s
        if abs(a - pa) > 1e-6:
            fp[ym] = round(a, 5)
        if abs(b - pb) > 1e-6:
            fs[ym] = round(b, 5)
        pa, pb = a, b
    return fp, fs


def load_names():
    for p in ("data/k/names.csv", "data/netbuy_summary.csv"):
        if os.path.exists(p):
            d = pd.read_csv(p, usecols=["代號", "名稱"], dtype=str, encoding="utf-8-sig")
            return dict(zip(d["代號"], d["名稱"]))
    return {}


def load_alias(months):
    """同一人的不同寫法合併。公開資訊觀測站遇到罕用字會顯示 □，抓下來變成 ? 或整個字不見（例 3617 何濂洵 → 何?洵、何洵）。
    自動規則（同一檔公司內）：
      - 名字含 ? ：? 換成任一字後只對得上一個完整名字 → 併過去；對不上但有「拿掉 ? 的寫法」→ 兩個都改成 □。
      - 少一個字的名字：只有一個完整名字拿掉一字後相同、不是拿掉第一個字（姓）、兩個寫法沒在同一個月出現、
        相隔不超過 5 年 → 併到完整名字。
    data/insider_alias.csv（代號,原名,改成）手動指定，優先；改成留空 = 不要自動合併。"""
    names = defaultdict(lambda: defaultdict(set))
    for ym in months:
        d = pd.read_csv(f"{SRC}/{ym}.csv", dtype=str, usecols=["代號", "姓名", "頭"], encoding="utf-8-sig", keep_default_na=False)
        for co, a, b in d.itertuples(index=False):
            for x in (a, b):
                if x and not COMPANY.search(x):
                    names[co][x].add(ym)
    al = defaultdict(dict)
    yr = lambda ym: int(ym[:-2]) + (int(ym[-2:]) - 1) / 12
    for co, nm in names.items():
        full = [n for n in nm if "?" not in n]
        for s in nm:
            if "?" in s:
                pat = re.compile("^" + re.escape(s).replace(r"\?", ".") + "$")
                m = [f for f in full if pat.match(f)]
                if len(m) == 1:
                    al[co][s] = m[0]
                elif not m:
                    al[co][s] = s.replace("?", "□")
                    if s.replace("?", "") in nm:
                        al[co][s.replace("?", "")] = s.replace("?", "□")
                continue
            if len(s) < 2 or s in al[co] or not re.search("[\u4e00-\u9fff]", s):
                continue
            c = [(f, i) for f in full if len(f) == len(s) + 1 for i in range(len(f)) if f[:i] + f[i + 1:] == s]
            if len({f for f, _ in c}) != 1:
                continue
            f, i = c[0]
            a, b = nm[s], nm[f]
            gap = min(abs(yr(x) - yr(y)) for x in a for y in b)
            if i == 0 or a & b or gap > 5:
                continue
            al[co][s] = f
    p = "data/insider_alias.csv"
    if os.path.exists(p):
        for r in pd.read_csv(p, dtype=str, encoding="utf-8-sig", keep_default_na=False).to_dict("records"):
            if r["代號"] and r["原名"]:
                if r["改成"]:
                    al[r["代號"]][r["原名"]] = r["改成"]
                else:
                    al[r["代號"]].pop(r["原名"], None)
    n = sum(len(v) for v in al.values())
    print(f"同一人不同寫法：合併 {n} 個名字（{len([c for c in al if al[c]])} 檔）", flush=True)
    return al


def main():
    months = sorted(os.path.basename(p)[:5] for p in glob.glob(f"{SRC}/[0-9][0-9][0-9][0-9][0-9].csv"))
    if os.environ.get("INSIDER_FROM"):          # 回補途中先只用已抓完的月份（例 10909）
        months = [m for m in months if m >= os.environ["INSIDER_FROM"]]
    if not months:
        raise SystemExit("data/insider_p 還沒有資料")
    vba, closes, names, adj = load_vba(), load_close(), load_names(), load_adj()
    alias = load_alias(months)
    per = defaultdict(lambda: {"agg": {}, "ev": defaultdict(list), "roles": defaultdict(set), "accts": defaultdict(set), "mk": ""})
    cover = {}
    for ym in months:
        done = pd.read_csv(f"{SRC}/{ym}_done.csv", dtype={"代號": str}, encoding="utf-8-sig")
        cover[ym] = int(len(done))
        okset = set(done.loc[done["狀態"] == "ok", "代號"])
        mk = dict(zip(done["代號"], done["市場"].fillna("")))
        d = pd.read_csv(f"{SRC}/{ym}.csv", dtype={"代號": str}, encoding="utf-8-sig", keep_default_na=False)
        d = d[~d["種類"].astype(str).str.contains("特別")]
        for co in okset:
            if mk.get(co):
                per[co]["mk"] = mk[co]
        for co, g in d.groupby("代號", sort=False):
            g = g.sort_values("序")
            rows = g.to_dict("records")
            if co in alias:
                for r in rows:
                    for k in ("姓名", "頭"):
                        r[k] = alias[co].get(r[k], r[k])
            s = per[co]
            s["agg"][ym] = vba.get((co, ym)) or panels(rows)
            for e in resolve(rows):
                a = e["amt"]
                net = a["集中增"] - a["集中減"]
                oth, pri, tru = a["其它增"] - a["其它減"], a["私募增"] - a["私募減"], a["信託增"] - a["信託減"]
                if not any((net, oth, pri, tru, a["設質"], a["解質"])):
                    continue
                excl = 1 if (e["kind"] == "company" and net >= 500000 and (e["pset"] > 0 or net >= 1000000)) else 0
                s["ev"][e["owner"]].append([ym, e["acct"], e["kind"][0], L(net), L(oth), L(pri), L(tru),
                                            L(a["設質"]), L(a["解質"]), excl])
                s["roles"][e["owner"]].update(e["roles"])
                s["accts"][e["owner"]].add(e["acct"])
        for co in okset:
            if co not in per or ym not in per[co]["agg"]:
                if (co, ym) in vba and any(vba[(co, ym)]):
                    per[co]["agg"][ym] = vba[(co, ym)]
    os.makedirs(OUT, exist_ok=True)
    first, last = months[0], months[-1]
    y, m = int(last[:-2]), int(last[-2:])
    i = y * 12 + m - 1 - 145
    start_cl = f"{i // 12}{i % 12 + 1:02d}"
    n = 0
    for co, s in per.items():
        ppl = []
        for owner, evs in s["ev"].items():
            roles = sorted(s["roles"][owner], key=role_pri)
            labels = []
            for r in roles:
                lb = role_label(r)
                if lb not in labels:
                    labels.append(lb)
            if len(labels) > 1 and "大股東" in labels:
                labels.remove("大股東")
            ppl.append({"n": owner, "r": labels[:3], "co": 1 if COMPANY.search(owner) else 0,
                        "e": sorted(evs, key=lambda x: x[0])})
        cl = {ym: v for ym, v in sorted(closes.get(co, {}).items()) if ym >= start_cl}       # 10 年＋前 25 個月（低檔判斷）
        fp, fs = month_factors(adj.get(co, []), list(cl))           # 還原：報酬用 cl×fp，張數換算用 ×fs（新評分用）
        doc = {"c": co, "n": names.get(co, ""), "mk": s["mk"], "from": first, "to": last, "cl": cl,
               "fp": fp, "fs": fs, "agg": dict(sorted(s["agg"].items())), "p": ppl}
        with open(f"{OUT}/{co}.json", "w", encoding="utf-8") as f:
            json.dump(doc, f, ensure_ascii=False, separators=(",", ":"))
        n += 1
    now = (datetime.now(timezone.utc) + timedelta(hours=8)).strftime("%Y/%m/%d %H:%M")
    with open(f"{OUT}/index.json", "w", encoding="utf-8") as f:
        json.dump({"upd": now, "months": months, "cover": cover, "stocks": n}, f, ensure_ascii=False, separators=(",", ":"))
    print(f"內部人網頁資料：{n} 檔，月份 {first}–{last}（{len(months)} 個月）→ {OUT}/", flush=True)


if __name__ == "__main__":
    main()
