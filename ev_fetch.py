"""潛龍鏡「事件」用的歷史：處置公告、法說會。官方來源，寫在 data/ev/ 自己的檔，不動處置專區和 CB 專區的檔。
  data/ev/disp.csv  處置（代號, 市場, 公告日, 起, 迄, 分鐘, 天數, 次）  證交所/櫃買處置公告（借 disp_history.py 的抓法）
  data/ev/conf.csv  法說會（代號, 日期, 時間, 市場）                      公開資訊觀測站法人說明會一覽 t100sb02_1（借 conference.py）
python ev_fetch.py                  每天：處置最近 40 天、法說會上月到下月
python ev_fetch.py --from 2023/12/01  回補
"""
import datetime as dt, os, sys, time
import pandas as pd
import disp_history as DH
import conference as CF

D = "data/ev"
TW = dt.timezone(dt.timedelta(hours=8))


def arg(n, d=None):
    return sys.argv[sys.argv.index(n) + 1] if n in sys.argv else d


def merge(path, new, keys):
    df = pd.DataFrame(new)
    if os.path.exists(path):
        old = pd.read_csv(path, dtype=str, encoding="utf-8-sig")
        df = pd.concat([old, df.astype(str)], ignore_index=True)
    if df.empty:
        return df
    df = df.drop_duplicates(keys, keep="last").sort_values(keys)
    df.to_csv(path, index=False, encoding="utf-8-sig")
    return df


def main():
    os.makedirs(D, exist_ok=True)
    today = dt.datetime.now(TW).date()
    f = arg("--from")
    a = dt.datetime.strptime(f, "%Y/%m/%d").date() if f else today - dt.timedelta(days=40)
    disp = []
    for s, e in DH.months(a, today):
        for nm, fn in (("處置上市", DH.punish_twse), ("處置上櫃", DH.punish_tpex)):
            try:
                got = fn(s, e)
                disp += got
                print(f"{nm} {s}~{e}：{len(got)}", flush=True)
            except Exception as ex:
                print(f"{nm} {s}~{e} 抓不到 {type(ex).__name__}", flush=True)
            time.sleep(1.5)
    disp = [{k: r.get(k) for k in ("代號", "市場", "公告日", "起", "迄", "分鐘", "天數", "次")} for r in disp]
    h = merge(f"{D}/disp.csv", disp, ["代號", "起"])
    print(f"處置 {len(h)} 筆（本次 {len(disp)}）", flush=True)

    ca = a.replace(day=1) if f else (today.replace(day=1) - dt.timedelta(days=1)).replace(day=1)
    end = (today.replace(day=1) + dt.timedelta(days=32)).replace(day=1)
    conf = []
    y, m = ca.year, ca.month
    while (y, m) <= (end.year, end.month):
        for tk, mk in CF.MARKETS.items():
            html = CF.fetch(tk, y - 1911, m)
            if html is None:
                print(f"法說 {mk} {y}/{m:02d} 抓不到", flush=True)
                continue
            rows = CF.parse(html, mk)
            conf += [{"代號": r["代號"], "日期": r["日期"], "時間": r["時間"], "市場": mk} for r in rows]
            print(f"法說 {mk} {y}/{m:02d}：{len(rows)}", flush=True)
            time.sleep(2.5)
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    c = merge(f"{D}/conf.csv", conf, ["代號", "日期"])
    print(f"法說 {len(c)} 筆（本次 {len(conf)}）", flush=True)


if __name__ == "__main__":
    main()
