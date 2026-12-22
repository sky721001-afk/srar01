"""前十大股東表（給潛龍鏡）和股東名字搜尋（給大人蹤）的網頁資料，從 data/top10/top10.csv 來。
潛龍鏡：data/top10/web/NN.json（NN＝代號前兩碼） {代號: [{y 股東會年, d 基準日, e 推估?, r: [[股東, 張, 比率, 張數增減|null=新上榜, 比率增減|null]], o: [[下榜股東, 去年張]]}, ...]}（新到舊）
大人蹤：data/top10/holders.json {"n": [股東名...], "h": [[股東序, 代號, 股東會年, 張, 張數增減|null, 比率], ...]}（每檔只放最新一份名冊）
重複上傳（和前一份一模一樣，例如 8040）照使用者規則當作那年沒變動（增減 0）。
"""
import csv, json, os, re
from collections import defaultdict
from datetime import date, timedelta

OUT = "data/top10"


def main():
    import top10_match as tm
    reps = tm.load_top10()              # {代號: [(基準日, {key: row}), ...]}，舊到新，已處理推估日期
    os.makedirs(f"{OUT}/web", exist_ok=True)
    groups = defaultdict(dict)
    latest = []
    for c, lst in reps.items():
        out = []
        prev = None
        for d, m in lst:
            rows = sorted(m.values(), key=lambda r: -int(r["股數"]))
            est = next(iter(m.values())).get("估日") == "是"
            r_out = []
            for r in rows:
                k = r["股東key"]
                lots = round(int(r["股數"]) / 1000)
                pct = float(r["比率"]) if r["比率"] else None
                if prev is not None and k in prev:
                    p = prev[k]
                    dl = lots - round(int(p["股數"]) / 1000)
                    dp = round(pct - float(p["比率"]), 2) if pct is not None and p["比率"] else None
                else:
                    dl = dp = None              # 新上榜（第一份名冊也當新上榜，網頁會說明沒有前一年）
                name = re.split(r"代表人", r["股東"])[0]
                r_out.append([name, lots, pct, dl, dp])
            o = []
            if prev is not None:
                o = [[re.split(r"代表人", p["股東"])[0], round(int(p["股數"]) / 1000)]
                     for k, p in sorted(prev.items(), key=lambda x: -int(x[1]["股數"])) if k not in m]
            yr = int(next(iter(m.values()))["股東會年"])
            out.append({"y": yr, "d": d, "e": 1 if est else 0, "f": 0 if prev is not None else 1, "r": r_out, "o": o})
            prev = m
        out.reverse()
        groups[c[:2]][c] = out
        if out:
            latest.append((c, out[0]))
    for g, v in groups.items():
        with open(f"{OUT}/web/{g}.json", "w", encoding="utf-8") as f:
            json.dump(v, f, ensure_ascii=False, separators=(",", ":"))
    names, idx, H = [], {}, []
    for c, rep in latest:
        for name, lots, pct, dl, dp in rep["r"]:
            if name not in idx:
                idx[name] = len(names); names.append(name)
            H.append([idx[name], c, rep["y"], lots, dl, pct])
    with open(f"{OUT}/holders.json", "w", encoding="utf-8") as f:
        json.dump({"n": names, "h": H}, f, ensure_ascii=False, separators=(",", ":"))
    print(f"前十大表 {sum(len(v) for v in groups.values())} 檔；股東名 {len(names)} 個、{len(H)} 筆")


if __name__ == "__main__":
    main()
