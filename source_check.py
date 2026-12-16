"""比對富邦和備援（康和 concords.moneydj.com）兩個來源的分點資料是不是一樣。只讀不寫。
用法：python source_check.py --codes 3617,6913,2330 --date 2026-12-16
"""
import argparse
import re

import requests

from branch import HEADERS, parse_page

HOSTS = {"富邦": "https://fubon-ebrokerdj.fbs.com.tw", "康和": "https://concords.moneydj.com"}
PATHS = {
    "最近一日": "/z/zc/zco/zco_{code}.djhtm",
    "指定日期": "/z/zc/zco/zco.djhtm?a={code}&e={d}&f={d}",
}
SERIES = "/Z/ZC/ZCO/CZCO.DJBCD?A={code}"


def get(url, referer=None):
    try:
        h = dict(HEADERS, Referer=referer) if referer else HEADERS
        r = requests.get(url, headers=h, timeout=30)
        return r.status_code, r.content
    except requests.RequestException as e:
        return f"連不上（{type(e).__name__}）", b""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--codes", default="3617,6913,2330")
    ap.add_argument("--date", default="")
    a = ap.parse_args()
    d = ""
    if a.date:
        y, m, dd = re.fullmatch(r"(\d{4})-(\d{1,2})-(\d{1,2})", a.date).groups()
        d = f"{int(y)}-{int(m)}-{int(dd)}"
    same = diff = 0
    for code in [c.strip() for c in a.codes.split(",") if c.strip()]:
        for kind, path in PATHS.items():
            if kind == "指定日期" and not d:
                continue
            res = {}
            for name, host in HOSTS.items():
                st, body = get(host + path.format(code=code, d=d))
                if st != 200:
                    res[name] = None
                    print(f"{code} {kind} {name}：HTTP {st}", flush=True)
                    continue
                day, rows = parse_page(body.decode("cp950", errors="ignore"))
                res[name] = (day, sorted(rows))
                top = sorted(rows, key=lambda r: r[1] - r[2], reverse=True)
                print(f"{code} {kind} {name}：日期 {day}，{len(rows)} 個分點，買超第一 "
                      + (f"{top[0][0]} {top[0][1] - top[0][2]:+d}" if top else "—"), flush=True)
            if all(res.values()):
                if res["富邦"] == res["康和"]:
                    same += 1
                    print(f"  → {code} {kind}：兩邊完全一樣", flush=True)
                else:
                    diff += 1
                    a_, b_ = set(res["富邦"][1]), set(res["康和"][1])
                    print(f"  → {code} {kind}：不一樣（日期 {res['富邦'][0]} / {res['康和'][0]}；"
                          f"只在富邦 {sorted(a_ - b_)[:5]}；只在康和 {sorted(b_ - a_)[:5]}）", flush=True)
        # 主力進出比較圖（scraper.py 用的）
        out = {}
        for name, host in HOSTS.items():
            st, body = get(host + SERIES.format(code=code), referer=host + PATHS["最近一日"].format(code=code))
            out[name] = body if st == 200 else None
            print(f"{code} 主力序列 {name}：HTTP {st}，{len(body)} bytes", flush=True)
        if all(out.values()):
            ok = out["富邦"] == out["康和"]
            same += ok
            diff += not ok
            print(f"  → {code} 主力序列：{'兩邊完全一樣' if ok else '不一樣'}", flush=True)
    print(f"結果：一樣 {same}、不一樣 {diff}", flush=True)


if __name__ == "__main__":
    main()
