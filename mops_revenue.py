"""月營收：公開資訊觀測站（MOPS）官方月營收彙總檔，上市＋上櫃全部公司，一個月一個檔。
來源：https://mopsov.twse.com.tw/server-java/FileDownLoad?...fileName=t21sc03_{民國年}_{月}.csv
（mopsov.twse.com.tw/nas/t21/{sii|otc}/t21sc03_*.html 同一份資料的 CSV 版，102 年 1 月起有）
用法：
  python mops_revenue.py                      補缺的月份，並重抓最近 3 個月（每天跑這個）
  python mops_revenue.py --start 2002-01      從這個月開始回補（102 年以前用舊網頁版，91 年 1 月起有）
  python mops_revenue.py --out data/mops_revenue   寫到別的資料夾（試跑比對用）
輸出 {out}/revenue_YYYY.csv，欄位和舊的富邦版相同：
  資料年月(民國,如11511), 代號, 營收, 月增率, 去年同期營收, 年增率, 累計營收, 累計年增率
  單位：營收仟元；增率為百分比數字（例 -4.26 代表 -4.26%），四捨五入到小數 2 位。
  包含上市、上櫃、興櫃（興櫃是為了新上市股票有上市前的營收可以比）。
  公司事後更正的營收，用隔年同月檔的「去年當月營收」蓋掉（見 fix()）。
另存 {out}/revenue_note.csv：最近 3 個月公司自己寫的營收增減說明（備註），以及 {out}/revenue_status.json（每個月抓到幾家、出表日期）。
"""
import argparse, glob, io, json, os, re, time
from datetime import datetime, timedelta, timezone

import pandas as pd
import requests

URL = ("https://mopsov.twse.com.tw/server-java/FileDownLoad?step=9&functionName=show_file2"
       "&filePath=/t21/{mk}/&fileName=t21sc03_{y}_{m}.csv")
# 102 年以前沒有 CSV，用同一份資料的舊網頁版（91 年 1 月起）
HTML = "https://mopsov.twse.com.tw/nas/t21/{mk}/t21sc03_{y}_{m}.html"
CSV_FROM = (2013, 1)
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
COLS = ["資料年月", "代號", "營收", "月增率", "去年同期營收", "年增率", "累計營收", "累計年增率"]
SRC = {"營業收入-當月營收": "營收", "營業收入-上月比較增減(%)": "月增率", "營業收入-去年當月營收": "去年同期營收",
       "營業收入-去年同月增減(%)": "年增率", "累計營業收入-當月累計營收": "累計營收", "累計營業收入-前期比較增減(%)": "累計年增率"}
MARKETS = {"sii": "上市", "otc": "上櫃", "rotc": "興櫃"}   # 興櫃：補新上市股票上市前的營收
NEED = ("sii", "otc")                                         # 這兩個沒抓到就算這個月沒補完
TW = timezone(timedelta(hours=8))
DELAY = 1.5


def fetch(mk, y, m):
    """回傳 DataFrame；這個月還沒有檔回 empty DataFrame；伺服器一直忙回 None。"""
    u = URL.format(mk=mk, y=y, m=m)
    for i in range(6):
        try:
            r = requests.get(u, headers=HEADERS, timeout=60)
        except requests.RequestException:
            time.sleep(5 + i * 5)
            continue
        txt = r.content.decode("utf-8-sig", errors="ignore")
        if r.status_code == 200 and txt.startswith("出表日期"):
            return pd.read_csv(io.StringIO(txt), dtype=str)
        time.sleep(5 + i * 8)            # 伺服器忙碌、或還沒有這個月的檔：等一下再試
    return None


def fetch_html(mk, y, m):
    """舊網頁版（民國 91～101 年）：整理成和 CSV 一樣的欄位。沒有這個月回 empty，一直失敗回 None。"""
    u = HTML.format(mk=mk, y=y, m=m)
    for i in range(5):
        try:
            r = requests.get(u, headers=HEADERS, timeout=60)
        except requests.RequestException:
            time.sleep(5 + i * 5)
            continue
        if r.status_code == 404:
            return pd.DataFrame()
        if r.status_code != 200 or len(r.content) < 2000:
            time.sleep(5 + i * 8)
            continue
        txt = r.content.decode("cp950", errors="ignore")
        try:
            tbs = pd.read_html(io.StringIO(txt))
        except ValueError:
            time.sleep(5 + i * 8)
            continue
        rows = []
        for t in tbs:
            if t.shape[1] < 10:
                continue
            for v in t.itertuples(index=False):
                c = str(v[0]).strip()
                if re.fullmatch(r"\d{4}", c):
                    rows.append([c, str(v[1]).strip()] + [str(x) for x in v[2:10]] + [str(v[10]) if len(v) > 10 else "-"])
        if not rows:
            return pd.DataFrame()
        d = pd.DataFrame(rows, columns=["公司代號", "公司名稱", "營業收入-當月營收", "營業收入-上月營收", "營業收入-去年當月營收",
                                        "營業收入-上月比較增減(%)", "營業收入-去年同月增減(%)", "累計營業收入-當月累計營收",
                                        "累計營業收入-去年累計營收", "累計營業收入-前期比較增減(%)", "備註"])
        d = d.drop_duplicates("公司代號", keep="first")
        d.insert(0, "資料年月", f"{y}/{m}")
        d.insert(0, "出表日期", "")
        return d
    return None


def num(s):
    return pd.to_numeric(s.astype(str).str.replace(",", "").str.strip(), errors="coerce")


def tidy(df, mk):
    d = df[df["公司代號"].astype(str).str.fullmatch(r"\d{4}")].copy()
    ym = d["資料年月"].str.split("/", expand=True)
    out = pd.DataFrame({"資料年月": (ym[0].astype(int) * 100 + ym[1].astype(int)).astype(str),
                        "代號": d["公司代號"].str.strip()})
    for k, v in SRC.items():
        out[v] = num(d[k]).values
    for c in ("月增率", "年增率", "累計年增率"):
        out[c] = out[c].round(2)
    note = pd.DataFrame({"資料年月": out["資料年月"], "代號": out["代號"], "市場": MARKETS[mk],
                         "公司名稱": d["公司名稱"].str.strip().values, "備註": d["備註"].fillna("").str.strip().values})
    issued = d["出表日期"].iloc[0] if len(d) else ""
    return out[COLS], note, issued


def load(out):
    frames = [pd.read_csv(p, dtype={"資料年月": str, "代號": str}, encoding="utf-8-sig")
              for p in glob.glob(os.path.join(out, "revenue_*.csv")) if re.fullmatch(r"revenue_\d{4}\.csv", os.path.basename(p))]
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=COLS)


def fix(allr):
    """公司事後更正的營收：隔年同月檔的「去年當月營收」是更正後的數字，用它蓋掉原本的，再重算月增率、年增率。
    （富邦等網站顯示的也是更正後的數字。）"""
    allr = allr.copy()
    allr["ym"] = allr["資料年月"].astype(int)
    nxt = allr[["代號", "ym", "去年同期營收"]].dropna().copy()
    nxt["ym"] -= 100
    allr = allr.merge(nxt.rename(columns={"去年同期營收": "_更正"}), on=["代號", "ym"], how="left")
    allr["營收"] = allr["_更正"].where(allr["_更正"].notna(), allr["營收"])
    allr = allr.sort_values(["代號", "ym"])
    # 上個月：同一檔、資料年月剛好是上個月才算
    prev_ym = (allr["ym"] - 1).where(allr["ym"] % 100 != 1, allr["ym"] - 100 + 11)
    prev = allr.groupby("代號")["營收"].shift(1).where(allr.groupby("代號")["ym"].shift(1) == prev_ym)
    mom = (allr["營收"] / prev - 1) * 100
    allr["月增率"] = mom.where(prev > 0, allr["月增率"]).round(2)
    yoy = (allr["營收"] / allr["去年同期營收"] - 1) * 100
    allr["年增率"] = yoy.where(allr["去年同期營收"] > 0, allr["年增率"]).round(2)
    return allr.drop(columns=["ym", "_更正"])


def save(out, rows):
    allr = pd.concat([load(out)] + rows, ignore_index=True)
    allr = allr.drop_duplicates(["資料年月", "代號"], keep="last")
    allr = fix(allr)
    allr = allr.assign(_k=allr["資料年月"].astype(int)).sort_values(["_k", "代號"]).drop(columns="_k")
    allr["年"] = allr["資料年月"].str[:-2].astype(int) + 1911
    for y, g in allr.groupby("年"):
        g.drop(columns="年").to_csv(os.path.join(out, f"revenue_{y}.csv"), index=False, encoding="utf-8-sig")
    return allr


def basis(out):
    """2013 年起改報合併營收（IFRS），2012 年在隔年檔被重編。拿 2012 年原本公告的數字比重編後的數字：
    一樣（比值≈1）= 營收口徑沒變，2012 年以前可以接著比；不一樣 = 2012 年以前是舊口徑（多半是母公司自己），不能跟現在比。
    只做一次，存 {out}/revenue_basis.csv：代號, 比值(重編÷原本，中位數), 月數。"""
    path = os.path.join(out, "revenue_basis.csv")
    if os.path.exists(path):
        return
    have = load(out)
    have = have[have["資料年月"].astype(int).between(10101, 10112)].set_index(["資料年月", "代號"])["營收"]
    orig = []
    for m in range(1, 13):
        for mk in MARKETS:
            df = fetch_html(mk, 101, m)
            time.sleep(DELAY)
            if df is not None and not df.empty:
                orig.append(tidy(df, mk)[0][["資料年月", "代號", "營收"]])
    if not orig:
        print("2012 年原始數字抓不到，下次再算口徑")
        return
    o = pd.concat(orig).drop_duplicates(["資料年月", "代號"]).set_index(["資料年月", "代號"])["營收"]
    j = pd.concat([o.rename("原本"), have.rename("重編")], axis=1, join="inner").dropna()
    j = j[(j["原本"] > 0) & (j["重編"] > 0)]
    j["比"] = j["重編"] / j["原本"]
    b = j.groupby(level="代號")["比"].agg(["median", "size"]).round(4).reset_index()
    b.columns = ["代號", "比值", "月數"]
    b.to_csv(path, index=False, encoding="utf-8-sig")
    print(f"營收口徑：{len(b)} 檔，2012 年前後口徑一樣 {(b['比值'].sub(1).abs() < 0.02).sum()} 檔")


def months(start, end):
    y, m = start
    while (y, m) <= end:
        yield y, m
        y, m = (y, m + 1) if m < 12 else (y + 1, 1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default="2013-01")
    ap.add_argument("--out", default="data")
    ap.add_argument("--recent", type=int, default=3, help="最近幾個月每次都重抓（公司會更正）")
    ap.add_argument("--rotc-tries", type=int, default=2)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    now = datetime.now(TW)
    end = (now.year, now.month - 1) if now.month > 1 else (now.year - 1, 12)
    sy, sm = map(int, a.start.split("-"))
    allm = list(months((sy, sm), end))
    recent = set(allm[-a.recent:])
    stp = os.path.join(a.out, "revenue_status.json")
    status = json.load(open(stp, encoding="utf-8")) if os.path.exists(stp) else {}

    def done(y, m, mk):
        return status.get(f"{y - 1911}{m:02d}", {}).get(mk, {}).get("家數", 0) > 0
    # 最近幾個月每次重抓；更早的：上市、上櫃沒抓到的重抓；興櫃只試到 --rotc-tries 次（舊月份可能沒有檔）
    todo = [(y, m) for (y, m) in allm if (y, m) in recent or not all(done(y, m, k) for k in NEED)
            or (not done(y, m, "rotc") and status.get(f"{y - 1911}{m:02d}", {}).get("rotc", {}).get("試過", 0) < a.rotc_tries)]
    print(f"本次要抓 {len(todo)} 個月（{todo[0] if todo else '-'} ~ {todo[-1] if todo else '-'}）")
    notep = os.path.join(a.out, "revenue_note.csv")
    notes = [pd.read_csv(notep, dtype=str, encoding="utf-8-sig").fillna("")] if os.path.exists(notep) else []
    rows, fail = [], []
    for i, (y, m) in enumerate(todo):
        ry = y - 1911
        key = f"{ry}{m:02d}"
        st = status.get(key, {})
        for mk in MARKETS:
            if (y, m) not in recent and done(y, m, mk):
                continue
            if mk == "rotc" and (y, m) not in recent and st.get(mk, {}).get("試過", 0) >= a.rotc_tries:
                continue
            df = fetch(mk, ry, m) if (y, m) >= CSV_FROM else fetch_html(mk, ry, m)
            time.sleep(DELAY)
            if df is None or df.empty:
                old = st.get(mk, {})
                if not old.get("家數"):
                    st[mk] = {"家數": 0, "試過": old.get("試過", 0) + 1}
                if mk in NEED:
                    fail.append(f"{key}{mk}")
                continue
            r, n, issued = tidy(df, mk)
            rows.append(r)
            if (y, m) in recent:
                notes.append(n)
            st[mk] = {"家數": int(len(r)), "出表日期": issued, "抓取時間": now.strftime("%Y-%m-%d %H:%M")}
        status[key] = st
        if rows and (i + 1) % 24 == 0:
            save(a.out, rows); rows = []
            print(f"  進度 {i + 1}/{len(todo)}", flush=True)
    allr = save(a.out, rows) if rows else load(a.out)
    if notes:
        keep = {f"{y - 1911}{m:02d}" for (y, m) in allm[-a.recent:]}
        nt = pd.concat(notes, ignore_index=True)
        nt = nt[nt["資料年月"].isin(keep)].drop_duplicates(["資料年月", "代號"], keep="last")
        nt.sort_values(["資料年月", "代號"]).to_csv(notep, index=False, encoding="utf-8-sig")
    json.dump(dict(sorted(status.items())), open(stp, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    ym = allr["資料年月"].astype(int) if len(allr) else pd.Series(dtype=int)
    last = int(ym.max()) if len(allr) else "-"
    print(f"完成：共 {ym.nunique()} 個月、{len(allr)} 筆；最新 {last} 有 {int((ym == last).sum()) if len(allr) else 0} 家")
    if len(allr) and int(ym.min()) < 10101:
        basis(a.out)
    if fail:
        print("還沒公布或伺服器忙、沒抓到：", ",".join(fail), "（下次會再補）")


if __name__ == "__main__":
    main()
