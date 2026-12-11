"""探測：GitHub Actions 的雲端主機連不連得上公開資訊觀測站（只讀不存檔，用完可刪）。
測三件事：1) 舊版 mopsov 的內部人持股異動頁（你 VBA 用的）  2) 新版 mops 首頁  3) 同一頁再連一次（看有沒有被擋）
"""
import re, sys, time
import requests
import urllib3

urllib3.disable_warnings()
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
OLD = ("https://mopsov.twse.com.tw/mops/web/ajax_query6_1?step=1&firstin=1&off=1&keyword4=&code1=&TYPEK2=&checkbtn="
       "&queryName=co_id&inpuType=co_id&TYPEK=all&isnew=false&co_id={co}&year={y}&month={m}")


def get(url, label):
    for verify in (True, False):
        try:
            t = time.time()
            r = requests.get(url, headers=UA, timeout=40, verify=verify)
            note = "" if verify else "（憑證驗證失敗，改用不驗證才連得上）"
            txt = r.text
            print(f"[{label}] HTTP {r.status_code}，{len(txt)} 字，{time.time()-t:.1f} 秒{note}", flush=True)
            return r.status_code, txt
        except requests.exceptions.SSLError as e:
            print(f"[{label}] 憑證錯誤：{str(e)[:150]}", flush=True)
        except Exception as e:
            print(f"[{label}] 連線失敗：{type(e).__name__}: {str(e)[:150]}", flush=True)
            return None, ""
    return None, ""


def show(txt):
    flat = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", txt))
    print("   內文前 300 字：" + flat[:300], flush=True)
    print("   含「資料年月」：", "資料年月" in txt, "｜含「安全」阻擋字樣：", ("security" in txt.lower() or "安全" in flat[:500]), flush=True)
    print("   <tr> 列數：", len(re.findall(r"<tr", txt, re.I)), flush=True)


def main():
    print("== 1) 舊版 mopsov：台泥 1101，民國 115 年 10 月 ==", flush=True)
    code, txt = get(OLD.format(co="1101", y="115", m="10"), "舊版1101")
    show(txt)
    open("probe_mops_old_1101.html", "w", encoding="utf-8").write(txt)
    time.sleep(3)
    print("== 2) 再連一檔：2330，同月 ==", flush=True)
    code2, txt2 = get(OLD.format(co="2330", y="115", m="10"), "舊版2330")
    show(txt2)
    print("== 3) 新版 mops 首頁 ==", flush=True)
    code3, txt3 = get("https://mops.twse.com.tw/mops/", "新版首頁")
    show(txt3)


if __name__ == "__main__":
    main()
