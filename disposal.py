"""處置股：證交所、櫃買中心公告的「處置有價證券」，存 data/disposal.csv（代號, 名稱, 市場, 公告日, 起, 迄, 措施）。
來源（官方 OpenAPI，只有最近公告的，所以每天抓、累積起來）：
  上市 https://openapi.twse.com.tw/v1/announcement/punish
  上櫃 https://www.tpex.org.tw/openapi/v1/tpex_disposal_information
日期一律存西元 YYYY/MM/DD。同一檔同一個起日只留最新一筆。抓不到就沿用舊檔。
"""
import os, re, sys
import pandas as pd
import requests

OUT = "data/disposal.csv"
SRC = {"上市": "https://openapi.twse.com.tw/v1/announcement/punish",
       "上櫃": "https://www.tpex.org.tw/openapi/v1/tpex_disposal_information"}
HDR = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}
DATE = re.compile(r"(\d{2,4})[/.\-年](\d{1,2})[/.\-月](\d{1,2})")


def to_date(y, m, d):
    y = int(y)
    if y < 1911:
        y += 1911
    return f"{y:04d}/{int(m):02d}/{int(d):02d}"


def dates_in(text):
    out = [to_date(*m.groups()) for m in DATE.finditer(str(text or ""))]
    if not out:                                         # 1151216 這種 7 碼民國日期
        for m in re.finditer(r"(?<!\d)(\d{3})(\d{2})(\d{2})(?!\d)", str(text or "")):
            out.append(to_date(*m.groups()))
    return out


def pick(rec, *keys):
    for k in rec:
        if any(k.lower() == x.lower() for x in keys):
            return rec[k]
    for k in rec:
        if any(x.lower() in k.lower() for x in keys):
            return rec[k]
    return None


def fetch(market, url):
    r = requests.get(url, headers=HDR, timeout=30)
    r.raise_for_status()
    js = r.json()
    print(f"{market}：{len(js)} 筆；欄位 {list(js[0].keys()) if js else []}", flush=True)
    if js:
        print(f"{market} 第一筆：{js[0]}", flush=True)
    rows = []
    for rec in js:
        code = str(pick(rec, "Code", "SecuritiesCompanyCode", "證券代號") or "").strip()
        if not re.fullmatch(r"\d{4,6}[A-Z]?", code):
            continue
        name = str(pick(rec, "Name", "CompanyName", "證券名稱") or "").strip()
        period = pick(rec, "DispositionPeriod", "Period", "處置期間", "處置起迄")
        ds = dates_in(period)
        if len(ds) < 2:
            ds = dates_in(" ".join(str(v) for v in rec.values()))[-2:]
        if len(ds) < 2:
            continue
        ann = dates_in(pick(rec, "Date", "公告日期"))
        rows.append({"代號": code, "名稱": name, "市場": market, "公告日": ann[0] if ann else None,
                     "起": ds[0], "迄": ds[1],
                     "措施": str(pick(rec, "DispositionMeasures", "Measures", "處置措施", "DisposalCondition") or "")[:80].strip()})
    return rows


def main():
    rows, ok = [], 0
    for market, url in SRC.items():
        try:
            rows += fetch(market, url)
            ok += 1
        except Exception as e:
            print(f"{market} 處置股抓不到：{type(e).__name__}: {e}", flush=True)
    new = pd.DataFrame(rows, columns=["代號", "名稱", "市場", "公告日", "起", "迄", "措施"])
    if os.path.exists(OUT):
        old = pd.read_csv(OUT, dtype={"代號": str}, encoding="utf-8-sig")
        new = pd.concat([old, new], ignore_index=True)
    new = new.drop_duplicates(["代號", "起"], keep="last").sort_values(["起", "代號"])
    if ok == 0 and not os.path.exists(OUT):
        sys.exit(1)
    new.to_csv(OUT, index=False, encoding="utf-8-sig")
    print(f"已寫入 {OUT}：共 {len(new)} 筆；本次抓到 {len(rows)} 筆：" +
          "、".join(f"{r['代號']}{r['名稱']}({r['起']}~{r['迄']})" for r in rows[:30]), flush=True)


if __name__ == "__main__":
    main()
