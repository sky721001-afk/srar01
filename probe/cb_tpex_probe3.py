import re, requests
S = requests.Session(); S.headers.update({"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
for js in ["/rsrc/js/tables.js","/rsrc/js/main.js"]:
    t = S.get("https://www.tpex.org.tw"+js, timeout=30).text
    for k in ["ACTION","fileCode","tables-form","response","storage","download","/www/"]:
        for m in list(re.finditer(re.escape(k), t))[:6]:
            print(js, k, "::", t[max(0,m.start()-300):m.start()+300].replace("\n"," "))
            print()
