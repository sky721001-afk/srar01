"""讀 data/geo/anchors.json（holder_geo.py 寫）：某檔在某天的地緣基準點（公司本身以外）。
points(code, date=None, group=True) → [(名稱, lat, lng), ...]；date 是 'YYYY/MM/DD'，None＝最新一份。
年報 7/1 起才算數；大股東持股掉到以前的 1/3 以下就不算（holder_geo.py 已處理）。"""
import bisect, json, os
A = json.load(open("data/geo/anchors.json", encoding="utf-8")) if os.path.exists("data/geo/anchors.json") else {"snap": [], "s": {}, "gp": {}}
SN = A.get("snap", [])


def snap_at(date=None):
    if not SN:
        return None
    if date is None:
        return SN[-1]
    i = bisect.bisect_right(SN, date) - 1
    return SN[i] if i >= 0 else None


def points(code, date=None, group=True):
    sn = snap_at(date)
    x = A.get("s", {}).get(code, {}).get(sn) if sn else None
    if not x:
        return []
    p = [(h[0], h[2], h[3]) for h in x.get("h", [])]
    if group and x.get("g"):
        p += [(q[0], q[1], q[2]) for q in A["gp"][sn].get(x["g"], [])]
    return p
