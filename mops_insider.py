"""內部人持股異動（公開資訊觀測站舊版 ajax_query6_1）：單檔單月抓取＋解析＋彙總。
這支先是「驗證版」：python mops_insider.py --test 會抓幾檔股票，把結果和你 Excel 裡的數字並排印出來，不存任何檔案。

頁面欄位（每位股東一列，<td> 依序）：
  0 身份別 / 1 姓名 / 2 持股種類 / 3 上月資料(5) / 4 本月增加(5) / 5 本月減少(5) / 6 本月底(5)
  本月增加 5 個小欄（<br> 分隔）：自有股數(集中)=買進、自有股數(其它原因)、私募股數、保留運用決定權信託、設定質權
  本月減少 5 個小欄：自有股數(集中)=賣出、其它原因、私募、信託、解除質權
彙總規則（照你的 VBA）：
  1. 姓名是空白的列＝前一列那個人的家人，姓名補成「前一列姓名★家人」
  2. 身份別含 總經理／董事長／財務部門主管 的列排最前面，再依姓名去重（同一人只留第一列，不重複累計）
  3. 統計買賣超 = Σ買進 − Σ賣出；私募 = Σ私募增加；設質 = Σ(設定質權 − 解除質權)，每列都算（只有解質的列也算）；股數除以 1000 換成張
  4. 董事長／總經理／財務主管 = 去重後身份別含該職稱的列，各自 Σ(買進 − 賣出)
"""
import random, re, sys, time
import requests
import urllib3

urllib3.disable_warnings()
URL = ("https://mopsov.twse.com.tw/mops/web/ajax_query6_1?step=1&firstin=1&off=1&keyword4=&code1=&TYPEK2=&checkbtn="
       "&queryName=co_id&inpuType=co_id&TYPEK=all&isnew=false&co_id={co}&year={y}&month={m}")
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
KEYS = ["總經理", "董事長", "財務部門主管"]       # 去重時的優先順序（和 Excel 排序後的結果一致）


class Blocked(Exception):
    """公開資訊觀測站回 307/403/429/503：被限流或暫時擋住，要等一陣子再試。"""


def fetch_page(co, roc_year, month, tries=3):
    verify = True
    for k in range(tries):
        try:
            r = requests.get(URL.format(co=co, y=roc_year, m=(f'{int(month):02d}' if k % 2 == 0 else str(int(month)))), headers=UA, timeout=(15, 45),
                             verify=verify, allow_redirects=False)
            if r.status_code in (301, 302, 303, 307, 308, 403, 429, 503):
                raise Blocked(f"HTTP {r.status_code}")
            if r.status_code == 200 and ("資料年月" in r.text or "查無" in r.text):
                return r.text
            snippet = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", r.text)).strip()[:150]
            print(f"  {co} 第{k+1}次：HTTP {r.status_code}，{'有' if '資料年月' in r.text else '沒有'}資料年月；長度 {len(r.text)}；開頭：{snippet}", flush=True)
        except Blocked:
            raise
        except (requests.exceptions.ConnectTimeout, requests.exceptions.ConnectionError) as e:
            raise Blocked(f"連不上：{type(e).__name__}")
        except requests.exceptions.SSLError:
            verify = False
        except Exception as e:
            print(f"  {co} 第{k+1}次連線失敗：{type(e).__name__}", flush=True)
        time.sleep(3)
    return None


def _txt(x):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", x).replace("\xa0", " ")).strip()


def _num(s):
    s = s.replace(",", "").strip()
    try:
        return float(s)
    except ValueError:
        return 0.0


def _subs(x, n=5):
    parts = [_txt(p) for p in re.split(r"<br\s*/?>", x)]
    vals = [_num(p) for p in parts[:n]]
    return vals + [0.0] * (n - len(vals))


def parse_page(html):
    m = re.search(r"資料年月[：:]\s*(\d{5})", html)
    ym = m.group(1) if m else ""
    rows = []
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", html, re.S):
        tds = re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)
        if len(tds) < 6:
            continue
        ident = _txt(tds[0])
        if ident == "身份別":
            continue
        inc, dec = _subs(tds[4]), _subs(tds[5])
        rows.append({"ident": ident, "name": _txt(tds[1]), "kind": _txt(tds[2]),
                     "buy": inc[0], "pri": inc[2], "pledge": inc[4],
                     "sell": dec[0], "unpledge": dec[4]})
    return ym, rows


# 注音符號順序（Excel 繁體中文「拼音」排序其實就是注音順序）
_ZY = "ㄅㄆㄇㄈㄉㄊㄋㄌㄍㄎㄏㄐㄑㄒㄓㄔㄕㄖㄗㄘㄙㄧㄨㄩㄚㄛㄜㄝㄞㄟㄠㄡㄢㄣㄤㄥㄦ"
# 身份別會用到的字的注音（字 → 注音 + 聲調，聲調 1=一聲 … 5=輕聲）。沒列到的字排在最前面（不影響常見職稱）。
_CHAR = {
    "董": "ㄉㄨㄥ3", "事": "ㄕ4", "長": "ㄔㄤ2", "本": "ㄅㄣ3", "人": "ㄖㄣ2", "之": "ㄓ1", "配": "ㄆㄟ4", "偶": "ㄡ3",
    "及": "ㄐㄧ2", "未": "ㄨㄟ4", "成": "ㄔㄥ2", "年": "ㄋㄧㄢ2", "子": "ㄗ3", "女": "ㄋㄩ3", "利": "ㄌㄧ4", "用": "ㄩㄥ4",
    "他": "ㄊㄚ1", "名": "ㄇㄧㄥ2", "義": "ㄧ4", "持": "ㄔ2", "有": "ㄧㄡ3", "者": "ㄓㄜ3", "法": "ㄈㄚ3", "代": "ㄉㄞ4",
    "表": "ㄅㄧㄠ3", "副": "ㄈㄨ4", "總": "ㄗㄨㄥ3", "經": "ㄐㄧㄥ1", "理": "ㄌㄧ3", "協": "ㄒㄧㄝ2", "財": "ㄘㄞ2", "務": "ㄨ4",
    "部": "ㄅㄨ4", "門": "ㄇㄣ2", "主": "ㄓㄨ3", "管": "ㄍㄨㄢ3", "獨": "ㄉㄨ2", "立": "ㄌㄧ4", "大": "ㄉㄚ4", "股": "ㄍㄨ3",
    "東": "ㄉㄨㄥ1", "監": "ㄐㄧㄢ1", "察": "ㄔㄚ2", "騰": "ㄊㄥ2", "會": "ㄎㄨㄞ4", "計": "ㄐㄧ4", "稽": "ㄐㄧ1", "核": "ㄏㄜ2",
    "公": "ㄍㄨㄥ1", "司": "ㄙ1", "治": "ㄓ4", "研": "ㄧㄢ2", "發": "ㄈㄚ1", "業": "ㄧㄝ4", "營": "ㄧㄥ2", "運": "ㄩㄣ4",
    "執": "ㄓ2", "行": "ㄒㄧㄥ2", "兼": "ㄐㄧㄢ1", "資": "ㄗ1", "訊": "ㄒㄩㄣ4", "安": "ㄢ1", "全": "ㄑㄩㄢ2", "技": "ㄐㄧ4",
    "術": "ㄕㄨ4", "產": "ㄔㄢ3", "品": "ㄆㄧㄣ3", "銷": "ㄒㄧㄠ1", "售": "ㄕㄡ4", "採": "ㄘㄞ3", "購": "ㄍㄡ4", "製": "ㄓ4",
    "造": "ㄗㄠ4", "廠": "ㄔㄤ3", "首": "ㄕㄡ3", "席": "ㄒㄧ2", "顧": "ㄍㄨ4", "問": "ㄨㄣ4", "特": "ㄊㄜ4", "別": "ㄅㄧㄝ2",
    "助": "ㄓㄨ4", "秘": "ㄇㄧ4", "書": "ㄕㄨ1", "財": "ㄘㄞ2", "監": "ㄐㄧㄢ1", "召": "ㄓㄠ4", "集": "ㄐㄧ2", "任": "ㄖㄣ4",
}
_TITLES = ("總經理", "財務部門主管", "董事長")


def _zy_key(ch):
    z = _CHAR.get(ch)
    if not z:
        return ((-1,), 0)
    tone = int(z[-1])
    return (tuple(_ZY.index(c) for c in z[:-1]), tone)


# 身份別用字的筆畫數（Excel 繁體中文排序實測是「筆畫多的排前面」：例如 騰(20) > 會(13)、總(17) > 財(10)）
_STROKES = dict(zip("董事長本人之配偶及未成年子女利用他名義持有者法代表副總經理協財務部門主管獨立大股東監察騰會計稽核公司治研發業營運執行兼資訊安全技術產品銷售採購製造廠首席顧問特別助秘書召集任",
    [15, 8, 8, 5, 2, 4, 10, 11, 4, 5, 6, 6, 3, 3, 7, 5, 5, 6, 13, 9, 6, 8, 8, 5, 8, 11, 17, 13, 11, 8, 10, 11, 11, 8, 5, 14, 16, 5, 3, 8, 8, 15, 14, 20, 13, 9, 15, 10, 4, 5, 8, 9, 12, 13, 17, 13, 11, 6, 10, 13, 10, 6, 6, 7, 11, 11, 9, 15, 11, 11, 17, 14, 10, 15, 9, 10, 21, 11, 10, 7, 7, 10, 10, 5, 12, 6]))


def _ident_key(ident):
    """排序鍵：身份別含「總經理／財務部門主管／董事長」的前面加「騰」，再逐字比筆畫數（筆畫相同再比注音）。"""
    t = ident
    if any(k in t for k in _TITLES):
        t = "騰" + t
    return [(_STROKES.get(c, 0), _zy_key(c)) for c in t]


def dedupe(rows):
    """去重：姓名和數字都一樣的只留一列；留哪一列，照你 VBA 的做法：身份別依注音由大到小排序，留第一列。
    （rows 的姓名要先補好家人）"""
    seen, uniq = set(), []
    for r in sorted(rows, key=lambda r: _ident_key(r["ident"]), reverse=True):   # reverse=True 時同鍵維持原本順序
        key = (r["name"], r["buy"], r["sell"], r["pri"], r["pledge"], r["unpledge"])
        if key in seen:
            continue
        seen.add(key)
        uniq.append(r)
    return uniq


def summarize(rows):
    # 1) 家人：姓名空白 → 前一列姓名 + ★家人（連續空白會一直疊上去，和 Excel 一樣）
    prev = ""
    for r in rows:
        if r["name"] == "":
            r["name"] = prev + "★家人"
        prev = r["name"]
    # 2) 只算普通股：特別股（例如 中租-KY 特別股）是另一檔證券，買賣不代表普通股的內部人動向，和你 VBA 的結果一致
    n_all = len(rows)
    rows = [r for r in rows if "特別" not in r["kind"]]
    uniq = dedupe(rows)
    # 3) 彙總（股 → 張）
    net = lambda rs: sum(r["buy"] - r["sell"] for r in rs) / 1000
    out = {
        "統計買賣超": net(uniq),
        "私募": sum(r["pri"] for r in uniq) / 1000,
        "設質": sum(r["pledge"] - r["unpledge"] for r in uniq) / 1000,
    }
    for k, col in (("董事長", "董事長"), ("總經理", "總經理"), ("財務部門主管", "財務主管")):
        out[col] = net([r for r in uniq if k in r["ident"]])      # 分欄統計：副總經理仍算在總經理欄（和 Excel 一樣）
    return out, n_all, len(uniq)


# 你 Excel（統計表，資料年月 11510）裡的數字：統計買賣超, 私募, 設質, 董事長, 總經理, 財務主管
EXPECT = {
    "1101": (5189, 0, 0, 0, 0, 0),
    "1109": (10, 0, 0, 10, 0, 0),
    "1203": (18, 0, 0, 8, 0, 0),
    "1217": (349.998, 0, 0, 20, -0.002, 0),
    "1218": (0, 0, 4999, 0, 0, 0),
    "1240": (-8, 0, 0, 0, -8, 0),
    "1268": (16.41, 0, 0, 0, 16.41, 0),
    "1303": (-108, 0, 1000, 0, -108, 0),
    "1312": (-36, 0, 0, 0, -27, 0),
    "1314": (-122, 0, 0, 0, -63, 0),
    "1316": (-170, 0, 0, 0, 0, 0),
    "2812": (8130.523, 0, 0, 8300, 0, 0),
    "2516": (7841, 0, 0, 0, 10, 0),
    "4109": (6500, 0, 0, 1500, 0, 0),
    "1711": (4739, 0, 2760, 5000, 0, 0),
    "6743": (2359, 0, 0, 0, 2519, 0),
    "6165": (1991, 0, 3887, 0, 0, 0),
    "3224": (1800.758, 0, 0, 0, 0, 0),
    "2520": (1506, 0, 0, 1506, 0, 0),
    "5324": (1089, 0, 0, 0, 0, 10),
    "2461": (950, 0, 0, 0, 285, 0),
    "2106": (865.576, 0, 0, 0, 0, 0),
    "8415": (705, 0, 0, 0, 0, 0),
    "3040": (536, 0, 217, 536, 0, 0),
    "6965": (470, 0, 0, 140, 330, 0),
    "6170": (434, 0, 0, 355, 259, 0),
    "6485": (219, 0, 0, 219, 0, 0),
    "3622": (321.363, 0, 0, 0, 0, 0),
    "4129": (319, 0, 1100, 169, 150, 0),
    "5278": (300, 0, -670, 0, 21, 334),
    "2323": (297.686, 0, 0, 0, 0, 0),
    "8255": (257, 0, 0, 0, -15, 0),
    "2528": (219, 0, 8500, 0, 219, 0),
    "9906": (172, 0, 5250, 0, 0, 0),
    "8411": (158.156, 0, 0, 30, 128.156, 0),
    "8114": (0, 31153.147, 0, 0, 0, 0),
    "3252": (35, 27470.488, 0, 0, 0, 0),
    "5345": (0, 13300, 0, 0, 0, 0),
    "8105": (-3087, 5100, 0, 0, 0, 0),
    "6695": (-4, 5000, 0, 0, -4, 0),
    "1441": (0, 2352.942, 0, 0, 0, 0),
    "3632": (0, 2235, 0, 0, 0, 0),
    "1591": (16, 190, 350, 8, 0, 0),
    "4154": (0, 175, 0, 0, 0, 0),
    "2327": (0.1, 24.694, 0, 0, 0.1, 0),
}
COLS = ["統計買賣超", "私募", "設質", "董事長", "總經理", "財務主管"]


def run_test(roc_year=115, month=10):
    ok = 0
    for co, exp in EXPECT.items():
        html = fetch_page(co, roc_year, month)
        if html is None:
            print(f"{co}：抓不到頁面", flush=True)
            continue
        ym, rows = parse_page(html)
        res, n_raw, n_uniq = summarize(rows)
        got = tuple(round(res[c], 3) for c in COLS)
        same = all(abs(g - e) < 0.0015 for g, e in zip(got, exp))
        ok += same
        print(f"{'✔' if same else '✘'} {co}（{ym}，原始 {n_raw} 列 → 去重後 {n_uniq} 列）", flush=True)
        print(f"     雲端算出：{dict(zip(COLS, got))}", flush=True)
        if not same:
            print(f"     你的Excel：{dict(zip(COLS, exp))}", flush=True)
        time.sleep(random.uniform(1, 2))
    print(f"\n對得上 {ok}/{len(EXPECT)} 檔", flush=True)


if __name__ == "__main__":
    if "--test" in sys.argv:
        run_test()
    else:
        print(__doc__)
