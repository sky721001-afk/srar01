"""細產業：把富邦所屬產業（551 種）併成固定的 150 個細產業，每檔一個。
先看富邦第一個產業；跟營收比重明顯對不上時，改用同檔其他富邦產業（見 mix_fixer）。
輸出 data/fine_industry.csv：代號,大類,細產業,富邦主產業"""
import csv, os
from fine_def import G

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data')
HOME, BIG, CAND = {}, {}, {}
for big, subs in G:
    for name, _d, tags in subs:
        BIG[name] = big
        for t in tags:
            HOME.setdefault(t, name)
            CAND.setdefault(t, []).append(name)
AMBIG = {t for t, c in CAND.items() if len(c) > 1}

# 富邦主產業太籠統時，用同一檔的其他富邦產業決定去哪
SECOND = {
    '營造工程': {'基礎建設', '鋼構', '土石方工程商', '工程顧問', '設計裝潢', '配電工程'},
    '不動產服務': {'物業投資發展', '停車場', '房屋代銷', '房屋仲介'},
    '飯店': {'飯店', '渡假山莊'},
    '廠務工程': {'廠務工程'},
    '自動化設備': {'自動化設備', '協作機器人', '面板設備'},
    '醫療設備': {'醫學影像裝置', '放射治療設備', '醫療保健設備／裝置', '其他醫療器材', '福祉輔助設備', '智慧醫療技術'},
    '設備零組件': {'其他半導體耗材', '研磨液／墊', '探針'},
}

def classify(tags):
    if not tags:
        return ''
    f = tags[0]
    rest = set(tags[1:])
    if f in ('營建', '住宅建設'):
        for s in ('飯店', '營造工程', '不動產服務'):
            if rest & SECOND[s]:
                return s
        return '住宅建設'
    if f == '設備儀器商':
        for s in ('醫療設備', '廠務工程', '自動化設備'):
            if rest & SECOND[s]:
                return s
        return '前段製程設備'
    if f == '半導體製程設備' and rest & SECOND['設備零組件']:
        return '設備零組件'
    s = HOME.get(f, '')
    if s == '功率分離元件' and any('碳化矽' in t or '氮化鎵' in t or '砷化鎵' in t for t in tags):
        return '化合物半導體'
    return s or '其他'


# 營收比重檢查：富邦第一個產業跟公司自己公告的營收比重對不上時，改用同一檔其他富邦產業裡
# 營收最大的那一項（例：4916 事欣科 富邦列博奕機台，但航太佔營收 59%，改成航太船舶）。
# 只認「少見的詞」（富邦產業名裡 ≤4 個用到、營收比重裡 ≤40 檔用到），太籠統的詞不算。
import re, collections
MIXF = os.path.join(DATA, 'revenue_mix.csv')
NORM = [('航天', '航太'), ('周邊', '週邊'), ('臺', '台')]
GEN = {'週邊', '邊產', '消費', '費性', '性電', '金融', '融其', '科技', '端科', '刷電', '業電', '學品', '體化',
       '程設', '製程', '體製', '他醫', '療器', '資產', '產管', '感測', '測元', '雲端'}

def g2(s):
    for a, b in NORM:
        s = s.replace(a, b)
    s = re.sub(r'[^\u4e00-\u9fff]', '', s)
    return {s[i:i + 2] for i in range(len(s) - 1)}

def segs(m):
    return [(n, float(v)) for n, v in re.findall(r'([^、%]+?)(\d+(?:\.\d+)?)%', m)]

def mix_fixer(all_tags):
    if not os.path.exists(MIXF):
        return lambda c, tags, cur: (cur, '')
    mix = {r['代號']: segs(r.get('營收比重') or '') for r in csv.DictReader(open(MIXF, encoding='utf-8-sig'))}
    dft = collections.Counter(b for t in set(all_tags) for b in g2(t))
    dfm = collections.Counter(b for sg in mix.values() for b in set().union(set(), *[g2(n) for n, _ in sg]))
    def key(t):
        return {b for b in g2(t) if dft[b] <= 4 and dfm[b] <= 40 and b not in GEN}
    def fix(c, tags, cur):
        sg = mix.get(c)
        if not sg or len(tags) < 2:
            return cur, ''
        top = g2(max(sg, key=lambda x: x[1])[0])
        k0 = key(tags[0])
        s0 = sum(v for n, v in sg if k0 & g2(n))
        best = None
        for t in tags[1:]:
            f = HOME.get(t)
            k = key(t)
            if not f or f == cur or not k or not (k & top):
                continue
            s = sum(v for n, v in sg if k & g2(n))
            if best is None or s > best[0]:
                best = (s, t, f)
        if best and best[0] >= 50 and best[0] >= s0 + 15:
            return best[2], best[1]
        return cur, ''
    return fix

def main():
    src = os.path.join(DATA, 'industry.csv')
    rows = list(csv.DictReader(open(src, encoding='utf-8-sig')))
    out, miss, moved = [], 0, []
    alltags = [t for r in rows for t in (r.get('所屬產業') or '').split('｜') if t]
    fix = mix_fixer(alltags)
    for r in rows:
        tags = [t for t in (r.get('所屬產業') or '').split('｜') if t]
        s = classify(tags)
        s2, why = fix(r['代號'], tags, s) if s else (s, '')
        if why:
            moved.append(f"{r['代號']} {s}→{s2}")
            s = s2
        if not s:
            miss += 1
            continue
        out.append([r['代號'], BIG.get(s, '其他'), s, tags[0] if tags else ''])
    with open(os.path.join(DATA, 'fine_industry.csv'), 'w', encoding='utf-8', newline='') as fh:
        w = csv.writer(fh)
        w.writerow(['代號', '大類', '細產業', '富邦主產業'])
        w.writerows(out)
    print(f'細產業 {len(out)} 檔，沒有富邦產業 {miss} 檔；依營收比重改產業 {len(moved)} 檔：', '、'.join(moved))

if __name__ == '__main__':
    main()
