"""探測公開資訊觀測站 2013 年以前的月營收彙總檔（只讀）"""
import io, re, time, requests, pandas as pd
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
B = "https://mopsov.twse.com.tw/nas/t21/{mk}/t21sc03_{y}_{m}{s}.html"
def get(u):
    for i in range(3):
        try:
            r = requests.get(u, headers=H, timeout=60)
            if r.status_code == 200 and len(r.content) > 2000:
                return r.status_code, r.content
            if r.status_code == 404:
                return 404, r.content
        except Exception as e:
            pass
        time.sleep(4)
    return "fail", b""
def dec(b):
    for enc in ("utf-8", "big5", "cp950", "big5hkscs"):
        try:
            return b.decode(enc), enc
        except Exception:
            pass
    return b.decode("cp950", errors="ignore"), "cp950-ignore"
for (y, m) in [(101, 12), (100, 6), (99, 1), (98, 1), (97, 1), (96, 12), (95, 1), (93, 1), (91, 1), (90, 1), (89, 1), (88, 1)]:
    for mk in ("sii", "otc"):
        for s in ("_0", "_1", ""):
            u = B.format(mk=mk, y=y, m=m, s=s)
            st, b = get(u)
            if st != 200:
                print(y, m, mk, s or "-", st); time.sleep(1); continue
            t, enc = dec(b)
            try:
                tbs = pd.read_html(io.StringIO(t))
                big = [x for x in tbs if x.shape[0] > 2 and x.shape[1] >= 5]
                n = sum(len(x) for x in big)
                codes = set()
                for x in big:
                    for v in x.iloc[:, 0].astype(str):
                        if re.fullmatch(r"\d{4}", v.strip()): codes.add(v.strip())
                print(y, m, mk, s or "-", 200, enc, "tables", len(big), "rows", n, "codes", len(codes), "cols", big[0].shape[1] if big else 0)
                if big and (y, m) in [(99, 1), (95, 1), (90, 1)] and s != "_1":
                    print(big[0].head(4).to_string()[:900])
            except Exception as e:
                print(y, m, mk, s or "-", "parse err", enc, str(e)[:80], t[:200].replace("\n", " "))
            time.sleep(1.5)
