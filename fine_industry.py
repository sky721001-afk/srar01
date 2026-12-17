"""細產業：把富邦所屬產業（551 種）併成固定的 150 個細產業，每檔一個。
只看富邦產業標籤，不看營收比重，同樣輸入永遠同樣結果。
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

def main():
    src = os.path.join(DATA, 'industry.csv')
    rows = list(csv.DictReader(open(src, encoding='utf-8-sig')))
    out, miss = [], 0
    for r in rows:
        tags = [t for t in (r.get('所屬產業') or '').split('｜') if t]
        s = classify(tags)
        if not s:
            miss += 1
            continue
        out.append([r['代號'], BIG.get(s, '其他'), s, tags[0] if tags else ''])
    with open(os.path.join(DATA, 'fine_industry.csv'), 'w', encoding='utf-8', newline='') as fh:
        w = csv.writer(fh)
        w.writerow(['代號', '大類', '細產業', '富邦主產業'])
        w.writerows(out)
    print(f'細產業 {len(out)} 檔，沒有富邦產業 {miss} 檔')

if __name__ == '__main__':
    main()
