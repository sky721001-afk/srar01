"""試搬比對：私人版算出來的檔和公開版一不一樣。只印檔名和一樣/不一樣，不印內容。
用法：python priv_cmp.py 私人根目錄 公開根目錄 路徑...（路徑可以是檔案或資料夾）"""
import json, os, sys

SKIP = {"upd", "updated", "update", "time", "generated", "now", "gen", "built", "asof_run"}

def norm(x):
    if isinstance(x, dict):
        return {k: norm(v) for k, v in x.items() if k not in SKIP}
    if isinstance(x, list):
        return [norm(v) for v in x]
    return x

def same(a, b):
    if not os.path.exists(b):
        return "公開版沒有"
    if open(a, "rb").read() == open(b, "rb").read():
        return "一樣"
    if a.endswith(".json"):
        try:
            if norm(json.load(open(a, encoding="utf-8"))) == norm(json.load(open(b, encoding="utf-8"))):
                return "一樣（只差更新時間）"
        except Exception:
            pass
    return "不一樣"

priv, pub = sys.argv[1], sys.argv[2]
tot = {}
for p in sys.argv[3:]:
    files = []
    full = os.path.join(priv, p)
    if os.path.isdir(full):
        for r, _, fs in os.walk(full):
            files += [os.path.relpath(os.path.join(r, f), priv) for f in fs]
    elif os.path.exists(full):
        files = [p]
    else:
        print(f"私人版沒產生  {p}")
        continue
    res = {}
    for f in sorted(files):
        s = same(os.path.join(priv, f), os.path.join(pub, f))
        res.setdefault(s, []).append(f)
    for s, fs in res.items():
        tot[s] = tot.get(s, 0) + len(fs)
        show = fs[0] if len(fs) == 1 else f"{fs[0]} 等 {len(fs)} 個"
        print(f"{s}  {show}")
print("合計", tot)
