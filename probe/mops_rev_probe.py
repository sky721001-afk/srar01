"""探測公開資訊觀測站月營收彙總檔格式（只讀，不存檔）"""
import io, requests, pandas as pd
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
def get(u):
    try:
        r = requests.get(u, headers=H, timeout=40)
        return r.status_code, r.content
    except Exception as e:
        return str(e), b""
tests = []
for (y, m) in [(115, 11), (110, 3), (102, 1), (99, 1), (96, 1)]:
    for mk in ("sii", "otc"):
        for t in (0, 1):
            tests.append(f"https://mopsov.twse.com.tw/nas/t21/{mk}/t21sc03_{y}_{m}_{t}.html")
        tests.append(f"https://mopsov.twse.com.tw/server-java/FileDownLoad?step=9&functionName=show_file2&filePath=/t21/{mk}/&fileName=t21sc03_{y}_{m}.csv")
tests += ["https://openapi.twse.com.tw/v1/opendata/t187ap05_L", "https://www.tpex.org.tw/openapi/v1/mopsfin_t187ap05_O"]
for u in tests:
    st, b = get(u)
    txt = ""
    for enc in ("utf-8", "big5", "cp950"):
        try:
            txt = b.decode(enc); break
        except Exception:
            pass
    print("=" * 20, u, st, len(b))
    if u.endswith(".csv"):
        print(txt[:600])
        try:
            df = pd.read_csv(io.StringIO(txt)); print("rows", len(df), list(df.columns))
        except Exception as e:
            print("csv err", e)
    elif u.endswith(".html"):
        try:
            tbs = pd.read_html(io.StringIO(txt))
            big = [t for t in tbs if t.shape[0] > 3 and t.shape[1] >= 10]
            print("tables", len(tbs), "big", len(big), "rows", sum(len(t) for t in big))
            if big:
                print(big[0].columns.tolist()); print(big[0].head(3).to_string())
        except Exception as e:
            print("html err", e, txt[:300])
    else:
        print(txt[:500])
