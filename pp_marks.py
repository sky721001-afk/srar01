"""潛龍鏡 K 線上的私募標記：每檔每次私募的宣布日、訂價日、繳款日、私募價、張數、誰認購。
輸出 data/pp/marks/<代號前兩碼>.json，{代號: [事件…]}。只放近 5 年宣布的普通股私募。
沒有繳款紀錄的（還沒繳、喊了沒辦）只標宣布日。"""
import json, os, re, datetime
import pandas as pd

D = "data/pp"
ROW = re.compile(r"(?:(?<=\s)|^)(\S{1,60}?)\s+([\d,]+\.\d{3})\s+([\d.]+)\s+([\d.]+)\s+(\S+)")


def roc(x):
    try:
        v = int(float(x))
    except (TypeError, ValueError):
        return ""
    return f"{v // 10000 + 1911}/{v // 100 % 100:02d}/{v % 100:02d}"


def subs_of(text):
    out = []
    for m in ROW.finditer(str(text or "")):
        nm = re.sub(r"^(私募對象|應募人)", "", m.group(1)).strip("：:")
        amt = float(m.group(2).replace(",", ""))
        if amt <= 0 or not nm:
            continue
        rel = m.group(5)
        out.append((nm[:20], "" if re.match(r"^(無|非|否|不是)", rel) else rel[:14]))
    return out


def fmt_subs(lst):
    if not lst:
        return ""
    s = "、".join(n + (f"（{r}）" if r else "") for n, r in lst[:3])
    return s + (f" 等 {len(lst)} 位" if len(lst) > 3 else "")


def plan_text(t):
    t = re.sub(r"&#?\w*;?", "", str(t or ""))
    t = re.sub(r"^.*?\(註六\)\(註七\)\s*", "", t)
    t = re.sub(r"\s+", " ", t).strip()
    return ("董事會預計：" + t[:60] + ("…" if len(t) > 60 else "")) if t and t != "nan" else ""


def num(x):
    try:
        v = float(x)
        return v if v == v else 0.0
    except (TypeError, ValueError):
        return 0.0


def main():
    since = (datetime.date.today() - datetime.timedelta(days=365 * 5)).strftime("%Y/%m/%d")
    lst = pd.read_csv(f"{D}/pp_list.csv", dtype=str, encoding="utf-8-sig")
    lst = lst[lst["種類"] == "普通股"].dropna(subset=["決議日"])
    det = pd.read_csv(f"{D}/pp_detail.csv", dtype=str, encoding="utf-8-sig")
    det = det[det["狀態"] == "ok"]
    pen = pd.read_csv(f"{D}/pp_pending.csv", dtype=str, encoding="utf-8-sig")
    pen = pen[pen["狀態"] == "ok"]
    M = {}
    paid = set(); priced = set()
    for r in det.drop_duplicates(["代號", "決議日", "繳款日", "股數"]).itertuples():
        a = roc(r.決議日)
        if not a or a < since:
            continue
        sh = num(r.股數)
        px = num(r.單價) or (num(r.金額) / sh if sh else 0)
        ev = dict(a=a, p=r.定價日 if isinstance(r.定價日, str) else "", y=r.繳款日 if isinstance(r.繳款日, str) else "",
                  x=round(px, 2), s=round(sh / 1000), w=fmt_subs(subs_of(r.應募人原文)))
        M.setdefault(r.代號, []).append(ev)
        paid.add((r.代號, a)); priced.add((r.代號, a, ev["p"]))
    for r in pen.itertuples():
        a = roc(r.決議日)
        pd_ = r.訂價日 if isinstance(r.訂價日, str) else ""
        if not a or a < since or (r.代號, a, pd_) in priced or ((r.代號, a) in paid and not pd_):
            continue
        sh = num(r.股數)
        ev = dict(a=a, p=r.訂價日 if isinstance(r.訂價日, str) else "", y="", x=round(num(r.訂價), 2), s=round(sh / 1000),
                  w=fmt_subs(subs_of(r.應募人原文)) or plan_text(r.應募人原文), n=1)
        M.setdefault(r.代號, []).append(ev)
        paid.add((r.代號, a))
    for r in lst.drop_duplicates(["代號", "決議日"]).itertuples():
        a = roc(r.決議日)
        if not a or a < since or (r.代號, a) in paid:
            continue
        M.setdefault(r.代號, []).append(dict(a=a, p="", y="", x=0, s=0, w="", n=1))
    # 同一天繳款、同一次宣布的多筆合併
    for c, evs in M.items():
        g = {}
        for e in evs:
            k = (e["a"], e["y"])
            if k in g:
                o = g[k]
                tot = o["s"] + e["s"]
                if tot and e["x"]:
                    o["x"] = round((o["x"] * o["s"] + e["x"] * e["s"]) / tot, 2)
                o["s"] = tot
                o["w"] = o["w"] or e["w"]
            else:
                g[k] = dict(e)
        M[c] = sorted(g.values(), key=lambda e: (e["a"], e["y"]))
    os.makedirs(f"{D}/marks", exist_ok=True)
    by = {}
    for c, evs in M.items():
        by.setdefault(c[:2], {})[c] = evs
    for f in os.listdir(f"{D}/marks"):
        if f[:-5] not in by:
            os.remove(f"{D}/marks/{f}")
    for k, v in by.items():
        with open(f"{D}/marks/{k}.json", "w", encoding="utf-8") as f:
            json.dump(v, f, ensure_ascii=False, separators=(",", ":"))
    print("私募標記", sum(len(v) for v in M.values()), "筆", len(M), "檔")


if __name__ == "__main__":
    main()
