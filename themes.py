"""題材：每週抓 FinLab 公開概念股主題清單（finlab.finance/stocks/themes，免費、免登入，個人研究用）。
一檔可以有好幾個題材。另外 data/theme_pins.csv 是手動補的（題材,代號,說明），每週更新不會洗掉。
抓不到或格式變了，那個題材保留上次的資料。
輸出 data/themes.csv：題材,代號,業務角色,來源日期,來源（finlab / 補）"""
import csv, json, os, re, time
import requests

BASE = 'https://finlab.finance/stocks/themes'
UA = {'User-Agent': 'Mozilla/5.0 (personal research; weekly)'}
DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data')
OUT = os.path.join(DATA, 'themes.csv')
PINS = os.path.join(DATA, 'theme_pins.csv')

# slug → 顯示名稱（照 FinLab 總覽頁的 53 個，名稱去掉空白和「概念股」）
KNOWN = {
    'memory': '記憶體', 'cpo': 'CPO', 'heavy-electric': '重電', 'silicon-photonics': '矽光子', 'liquid-cooling': '散熱',
    'optical-communication': '光通訊', 'pcb': 'PCB', 'ai-server': 'AI伺服器', 'robot': '機器人', 'leo-satellite': '低軌衛星',
    'defense': '軍工', 'drone': '無人機', 'energy-storage': '儲能', 'solar': '太陽能', 'wind-power': '風電', 'ev': '電動車',
    'automotive-electronics': '車用電子', 'semiconductor-equipment': '半導體設備', 'advanced-packaging': '先進封裝',
    'silicon-ip': '矽智財', 'networking': '網通', 'bbu': 'BBU', 'cybersecurity': '資安', 'glass-substrate': '玻璃基板',
    'hbm': 'HBM', 'apple-supply-chain': '蘋果', 'passive-components': '被動元件', 'ccl': 'CCL', 'sic-gan': '第三代半導體',
    'power-semiconductor': '功率半導體', 'nvidia-supply-chain': '輝達', 'osat': '封測', 'silicon-wafer': '矽晶圓',
    'probe-card': '探針卡', 'ic-design': 'IC設計', 'power-supply': '電源供應器', 'server-chassis': '伺服器機殼',
    'fab-facility': '廠務', 'specialty-chemicals': '特化', 'quartz-components': '石英元件', 'asic': 'ASIC', 'gaas': '砷化鎵',
    'machine-tools': '工具機', 'optical-lens': '光學鏡頭', 'industrial-pc': '工業電腦', 'mcu': 'MCU', 'connector': '連接器',
    'foplp': 'FOPLP', 'power-management-ic': '電源管理IC', 'hydrogen': '氫能', 'cpu': 'CPU', 'amd-supply-chain': 'AMD',
    'broadcom-supply-chain': '博通',
}
# 大題材依 FinLab「業務角色」裡寫明的細項拆開：角色寫 SiC/碳化矽 → 碳化矽，寫 GaN/氮化鎵 → 氮化鎵（兩個都寫就兩個都掛）；
# 都沒寫明的才留在原本的大題材
SPLIT = {'第三代半導體': [('碳化矽', re.compile(r'SiC|碳化矽', re.I)), ('氮化鎵', re.compile(r'GaN|氮化鎵', re.I))]}
def split(rows):
    out = []
    for r in rows:
        subs = [n for n, rx in SPLIT.get(r['題材'], []) if rx.search(r['業務角色'] or '')]
        out += [dict(r, 題材=n) for n in subs] if subs else [r]
    return out
ABF = 'ABF載板'   # 由 PCB 頁「業務角色」含載板的成分股衍生（欣興、南電、景碩）


def clean(label):
    return re.sub(r'\s+|概念股$', '', label).replace('備援電池', '') or label


def get(url):
    for i in range(3):
        try:
            r = requests.get(url, headers=UA, timeout=25)
            if r.status_code == 200:
                return r.text
        except requests.RequestException:
            pass
        time.sleep(3 * (i + 1))
    return None


def index_slugs():
    """總覽頁有新題材就一起抓；抓不到總覽就用已知清單。"""
    slugs = dict(KNOWN)
    md = get(BASE + '.md') or get(BASE) or ''
    for label, slug in re.findall(r'\[([^\]\n]{1,30})\]\((?:https://finlab\.finance)?/stocks/themes/([a-z0-9-]+)\)', md):
        if slug not in slugs:
            slugs[slug] = clean(re.sub(r'概念股.*$', '', label).strip())
    return slugs


def parse(md):
    date = re.search(r'截至\s*(\d{4}-\d{2}-\d{2})，FinLab', md) or re.search(r'盤後資料截至\s*(\d{4}-\d{2}-\d{2})', md)
    count = re.search(r'概念股共\s*(\d+)\s*檔', md)
    lines = md.split('\n')
    hi = next((i for i, l in enumerate(lines) if l.startswith('| 排名')), -1)
    if hi < 0:
        return None
    row = re.compile(r'^\|\s*\d+\s*\|\s*\[[^\]]*（(\d{4,6})）\][^|]*\|[^|]*\|\s*([^|]*?)\s*\|')
    got = {}
    for l in lines[hi + 1:]:
        if re.match(r'^\|\s*-+', l):
            continue
        m = row.match(l)
        if not m:
            break
        got.setdefault(m.group(1), m.group(2).strip())
    if len(got) < 3 or (count and len(got) != int(count.group(1))):
        return None
    return got, (date.group(1) if date else '')


def load_old():
    old = {}
    if os.path.exists(OUT):
        for r in csv.DictReader(open(OUT, encoding='utf-8')):
            if r['來源'] == 'finlab':
                old.setdefault(r['題材'], []).append(r)
    return old


# 自動題材：FinLab 沒有的題材，用公司自己公告的營收比重（data/revenue_mix.csv，每週更新）判斷，不用手動分類。
# (題材, 關鍵字, 合計營收比重門檻 %)：營收比重裡含關鍵字的項目加起來 ≥ 門檻就列入。
AUTO = [('UPS', ('不斷電', 'UPS'), 20)]
MIX = os.path.join(DATA, 'revenue_mix.csv')


def auto_rows():
    if not os.path.exists(MIX):
        return []
    out = []
    for r in csv.DictReader(open(MIX, encoding='utf-8-sig')):
        c, mix = (r.get('代號') or '').strip(), r.get('營收比重') or ''
        segs = re.findall(r'([^、%]+?)(\d+(?:\.\d+)?)%', mix)
        for t, keys, lim in AUTO:
            hit = [(n.split('─')[-1].strip(' ,-'), float(v)) for n, v in segs if any(k.lower() in n.lower() for k in keys)]
            tot = sum(v for _, v in hit)
            if tot >= lim:
                out.append(dict(題材=t, 代號=c, 業務角色=f"{'、'.join(n for n, _ in hit)} 佔營收 {tot:.0f}%",
                                來源日期=(r.get('年度') or ''), 來源='營收'))
    return out


def main():
    old = load_old()
    slugs = index_slugs()
    rows, ok, kept, fail = [], 0, 0, []
    for slug, name in slugs.items():
        md = get(f'{BASE}/{slug}.md')
        p = parse(md) if md else None
        if p:
            got, d = p
            ok += 1
            rows += [dict(題材=name, 代號=c, 業務角色=role, 來源日期=d, 來源='finlab') for c, role in got.items()]
            if slug == 'pcb':
                rows += [dict(題材=ABF, 代號=c, 業務角色=role, 來源日期=d, 來源='finlab') for c, role in got.items() if '載板' in role]
        else:
            fail.append(name)
            for t in ((name, ABF) if slug == 'pcb' else (name,)) + tuple(n for n, _ in SPLIT.get(name, [])):
                if t in old:
                    rows += old[t]
                    kept += 1
        time.sleep(1.0)
    if ok == 0 and not old:
        raise SystemExit('FinLab 一個題材都沒抓到，不寫檔')
    if os.path.exists(PINS):
        for r in csv.DictReader(open(PINS, encoding='utf-8-sig')):
            t, c = (r.get('題材') or '').strip(), (r.get('代號') or '').strip()
            if t and c:
                rows.append(dict(題材=t, 代號=c, 業務角色=(r.get('說明') or '').strip(), 來源日期='', 來源='補'))
    # 新聞題材自動升格的（theme_news.py：同一題材 3 個不同日子都過門檻）
    PROMO = os.path.join(DATA, 'theme_news_promoted.csv')
    if os.path.exists(PROMO):
        for r in csv.DictReader(open(PROMO, encoding='utf-8-sig')):
            t, c = (r.get('題材') or '').strip(), (r.get('代號') or '').strip()
            if t and c:
                rows.append(dict(題材=t, 代號=c, 業務角色=f"新聞 {r.get('天數', '')} 天都提到", 來源日期=r.get('升格日', ''), 來源='新聞'))
    rows += auto_rows()
    seen, out = set(), []
    for r in split(rows):
        k = (r['題材'], r['代號'])
        if k not in seen:
            seen.add(k)
            out.append(r)
    with open(OUT, 'w', encoding='utf-8', newline='') as fh:
        w = csv.DictWriter(fh, fieldnames=['題材', '代號', '業務角色', '來源日期', '來源'])
        w.writeheader()
        w.writerows(out)
    print(f'題材 {len({r["題材"] for r in out})} 個、{len(out)} 筆；這次抓到 {ok}/{len(slugs)}，沿用舊資料 {kept}，失敗 {fail}')


if __name__ == '__main__':
    main()
