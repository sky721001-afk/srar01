"""盤後第一次抓富邦前先等：富邦「最後更新日」變成今天才往下跑。
- 只在台灣 19:00 以前有用（第一輪 18:05 開跑）；19:00 以後或手動加 --now 就直接放行。
- 今天不是交易日（價量檔沒有今天）就直接放行，不白等。
- 最多等 --max 分鐘（預設 45），每 3 分鐘看一次；等不到也放行，晚上原本那幾輪會再補。
富邦還沒更新時抓到的是前一天的資料，程式會照頁面上的日期存回前一天，不會被當成今天，也不會清掉已有的資料。"""
import argparse, glob, os, re, sys, time
from datetime import datetime, timedelta, timezone
import requests

HOSTS = ["https://fubon-ebrokerdj.fbs.com.tw", "https://concords.moneydj.com", "https://djinfo.cathaysec.com.tw"]
URL = "{host}/z/zc/zco/zco_{code}.djhtm"
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
PROBE = ["2330", "2317", "2454"]
TW = timezone(timedelta(hours=8))


def page_day(code):
    for host in HOSTS:
        try:
            r = requests.get(URL.format(host=host, code=code), headers=HEADERS, timeout=15)
            if r.status_code == 200:
                m = re.search(r"最後更新日[：:]\s*(\d{4}/\d{2}/\d{2})", r.content.decode("cp950", errors="ignore"))
                if m:
                    return m.group(1)
        except Exception:
            pass
    return None


def traded_today(today):
    files = sorted(p for p in glob.glob("data/price_*.csv") if re.fullmatch(r"price_\d{4}\.csv", os.path.basename(p)))
    if not files:
        return True   # 看不到價量檔就當作有開盤，照常等
    with open(files[-1], encoding="utf-8-sig") as f:
        return today in f.read()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--max", type=int, default=45)
    a = ap.parse_args()
    now = datetime.now(TW)
    today = now.strftime("%Y/%m/%d")
    if now.hour >= 19 or now.weekday() >= 5:
        print(f"台灣 {now:%H:%M}，不用等，直接抓", flush=True); return
    if not traded_today(today):
        print(f"價量檔沒有 {today}，今天應該沒開盤，直接往下跑", flush=True); return
    end = time.time() + a.max * 60
    while True:
        days = [page_day(c) for c in PROBE]
        print(f"台灣 {datetime.now(TW):%H:%M} 富邦最後更新日：{days}", flush=True)
        if sum(d == today for d in days) >= 2:
            print("富邦已更新到今天，開始抓", flush=True); return
        if time.time() + 180 > end:
            print(f"等了 {a.max} 分鐘富邦還沒更新到今天，先照常跑（存回前一天），晚上那幾輪會再補", flush=True); return
        time.sleep(180)


if __name__ == "__main__":
    main()
