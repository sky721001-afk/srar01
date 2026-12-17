# 量一個網頁開著時，雲端即時資料庫每秒推多少資料下來（估 Spark 免費額度夠不夠）
import time, sys, requests
URL = "https://srar01-live-default-rtdb.asia-southeast1.firebasedatabase.app/live.json"
secs = int(sys.argv[1]) if len(sys.argv) > 1 else 90
t0 = time.time(); total = 0; events = 0; first = None; gaps = []; last = None
with requests.get(URL, headers={"Accept": "text/event-stream"}, stream=True, timeout=30) as r:
    for line in r.iter_lines():
        total += len(line) + 1
        if line.startswith(b"event: patch") or line.startswith(b"event: put"):
            events += 1
            now = time.time()
            if first is None: first = total
            if last: gaps.append(now - last)
            last = now
        if time.time() - t0 > secs: break
el = time.time() - t0
body = total - (first or 0)
print(f"秒數 {el:.0f}，首次載入約 {(first or 0)/1024:.0f} KB，之後 {body/1024:.0f} KB，每秒 {body/el/1024:.1f} KB，事件 {events} 次")
if gaps: gaps.sort(); print(f"事件間隔 中位 {gaps[len(gaps)//2]:.2f}s")
perday = body/el*16200/1024/1024
print(f"一個頁面開整個盤中（4.5 小時）約 {perday:.0f} MB；一個月 22 天約 {perday*22/1024:.1f} GB（Spark 每月 10 GB）")
