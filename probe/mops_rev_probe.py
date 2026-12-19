"""探測公開資訊觀測站月營收彙總檔（只讀，不存檔）"""
import requests, time
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
U = "https://mopsov.twse.com.tw/server-java/FileDownLoad?step=9&functionName=show_file2&filePath=/t21/{mk}/&fileName=t21sc03_{y}_{m}.csv"
for mk, y, m in [("rotc", 115, 11), ("rotc", 110, 3), ("rotc", 102, 1), ("otc", 112, 1), ("otc", 112, 11), ("sii", 115, 12), ("otc", 101, 12), ("sii", 101, 12)]:
    for i in range(2):
        r = requests.get(U.format(mk=mk, y=y, m=m), headers=H, timeout=60)
        t = r.content.decode("utf-8-sig", errors="ignore")
        print("==", mk, y, m, r.status_code, len(r.content), t[:250].replace("\n", " "))
        print("   lines", t.count("\n"))
        time.sleep(2)
