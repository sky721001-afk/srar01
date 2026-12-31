"""最新交易日的前15分點抓齊了沒（2026/12/31 加）。
慢慢抓的那輪可能抓到一半就先存（每 200 檔存一次、被拒太久就收工），這時候後面用分點算的
（高勝率／布局表／戰／飆／在地伏龍）先不要重算，頁面日期就維持前一天，不會顯示成已經更新完。
印出 ready=true/false（寫進 GITHUB_OUTPUT），並寫 data/branch/status.json 給網頁顯示「抓到 N/全部」。
"""
import glob, json, os, re
from datetime import datetime, timedelta, timezone

import pandas as pd

ENOUGH = 0.97   # 抓到全部股票的 97% 就算齊（每天約 30 檔當天沒交易、頁面沒資料）


def main():
    paths = sorted(p for p in glob.glob("data/price_*.csv") if re.fullmatch(r"price_\d{4}\.csv", os.path.basename(p)))
    px = pd.read_csv(paths[-1], usecols=["日期", "代號"], dtype=str, encoding="utf-8-sig")
    day = px["日期"].max()
    total = int(px.loc[px["日期"] == day, "代號"].str.fullmatch(r"[1-9]\d{3}").sum())
    y, m, d = day.split("/")
    have = set()
    for p in glob.glob(f"data/branch/{y}/{m}{d}/*.csv"):
        have |= set(pd.read_csv(p, usecols=["代號"], dtype=str, encoding="utf-8")["代號"])
    ready = len(have) >= total * ENOUGH or len(have) == 0   # 還沒開始抓＝照舊用前一天算，不擋
    st = {"date": day, "saved": len(have), "total": int(total), "done": bool(len(have) >= total * ENOUGH),
          "checked": datetime.now(timezone(timedelta(hours=8))).strftime("%Y/%m/%d %H:%M")}
    os.makedirs("data/branch", exist_ok=True)
    with open("data/branch/status.json", "w", encoding="utf-8") as f:
        json.dump(st, f, ensure_ascii=False)
    print(f"{day} 前15：抓到 {len(have)}/{total} 檔，{'算齊了' if st['done'] else '還沒抓齊'}", flush=True)
    out = os.environ.get("GITHUB_OUTPUT")
    if out:
        with open(out, "a") as f:
            f.write(f"ready={'true' if ready else 'false'}\n")


if __name__ == "__main__":
    main()
