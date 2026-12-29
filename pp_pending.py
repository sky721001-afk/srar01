"""還沒繳款的普通股私募（近 15 個月內董事會/股東會決議）：抓決議頁（應募人是否含內部人、暫定名單）和訂價頁（訂價日、價格、股數）。
讀 data/pp/pp_list.csv（pp_fetch.py 產生），寫 data/pp/pp_pending.csv。給大人蹤「即將繳款」區用。"""
import csv, datetime, re, time
from concurrent.futures import ThreadPoolExecutor
import pp_fetch as F

OUT = "data/pp/pp_pending.csv"
COLS = ["代號", "名稱", "市場", "決議日", "決議類型", "年度", "期別", "內部人勾選", "董事長", "應募人原文", "訂價日", "訂價", "股數", "金額", "狀態"]


def roc_int(d):
    t = datetime.date.today(); y = t.year - 1911
    return y * 10000 + t.month * 100 + t.day


def main():
    rows = list(csv.DictReader(open(F.LIST, encoding="utf-8-sig")))
    paid = {(r["代號"], r["決議日"]) for r in rows if r["繳款type"]}
    paid_q = {(r["代號"], r["年度"], r["期別"]) for r in rows if r["繳款type"]}
    cut = roc_int(None) - 10000 - 400           # 約 16 個月前（超過 15 個月沒辦＝逾期，留一個月顯示）
    todo = {}
    for r in rows:
        if r["種類"] != "普通股" or r["市場"] == "下市" or not r["決議日"]:
            continue
        if int(r["決議日"]) < cut:
            continue
        if r["年度"] and (r["代號"], r["年度"], r["期別"]) in paid_q:
            continue
        k = (r["代號"], r["決議日"], r["年度"], r["期別"])
        todo[k] = r
    print("待查", len(todo), flush=True)

    def work(r):
        tk = r.get("tk") or ("sii" if r["市場"] == "上市" else "otc")
        rt = r["決議類型"] or "1_1"
        o = {c: "" for c in COLS}
        o.update(代號=r["代號"], 名稱=r["名稱"], 市場=r["市場"], 決議日=r["決議日"], 決議類型=rt, 年度=r["年度"], 期別=r["期別"], 狀態="ok")
        t = F.post(dict(firstin="true", TYPEK=tk, step="2", report_type=rt, co_id=r["代號"], decide_date=r["決議日"],
                        stock_kind=r["stock_kind"] or "1", year="", seq_no="", ys=""), tries=3)
        if t:
            s = F.txt(t)
            m = re.search(r"應募人是否含有公司內部人或關係人\s*([●○])是\s*([●○])否", s)
            o["內部人勾選"] = ("是" if m.group(1) == "●" else "否") if m else ""
            i = s.find("應募人與公司之關係")
            seg = s[i:i + 1500] if i >= 0 else ""
            o["應募人原文"] = seg
            o["董事長"] = "是" if re.search(r"(?<!非)董事長", seg) else ""
        else:
            o["狀態"] = "fail"
        if r["年度"]:
            rt3 = "3_1" if rt.endswith("_1") else "3"
            t3 = F.post(dict(firstin="true", TYPEK=tk, step="2", report_type=rt3, co_id=r["代號"], decide_date=r["決議日"],
                             stock_kind=r["stock_kind"] or "1", year=r["年度"], seq_no=r["期別"], ys=""), tries=3)
            if t3:
                s3 = F.txt(t3)
                o["訂價日"] = F.roc(s3[s3.find("私募定價日期"):][:40]) if "私募定價日期" in s3 else ""
                o["訂價"] = F.num(r"實際私募價格 ([\d.,]+)", s3)
                o["股數"] = F.num(r"本次私募總股數\(如為公司債，則為張數\) ([\d,]+)", s3)
                o["金額"] = F.num(r"本次私募總金額 \(單位：新台幣元\) ([\d,.]+)", s3)
        time.sleep(1.0)
        return o

    with ThreadPoolExecutor(3) as ex:
        out = list(ex.map(work, todo.values()))
    with open(OUT, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, COLS); w.writeheader(); w.writerows(out)
    print("完成", len(out), "內部人勾是", sum(1 for o in out if o["內部人勾選"] == "是"), "已訂價", sum(1 for o in out if o["訂價日"]))


if __name__ == "__main__":
    main()
