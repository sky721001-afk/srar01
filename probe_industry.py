"""探測：富邦「所屬產業」頁面（ZCS_代號.djhtm）。只抓幾檔，把原始內容和解析結果印在 log，不寫任何檔案。"""
import re
import sys
import time

import requests
from bs4 import BeautifulSoup

URL = "https://fubon-ebrokerdj.fbs.com.tw/Z/ZC/ZCS/ZCS_{code}.djhtm"
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
CODES = ["6913", "2330", "1101", "6488", "7889", "4804", "3293", "2317", "8069", "1295"]


def decode(raw):
    for enc in ("cp950", "utf-8"):
        try:
            text = raw.decode(enc)
            if "所屬產業" in text or "相關產業" in text:
                return text, enc
        except UnicodeDecodeError:
            pass
    return raw.decode("cp950", errors="ignore"), "cp950(忽略錯誤)"


def parse(html):
    """找到「所屬產業」那一格，取同一列的下一格，用逗號切開。"""
    soup = BeautifulSoup(html, "html.parser")
    for td in soup.find_all(["td", "th"]):
        if td.get_text(strip=True) == "所屬產業":
            nxt = td.find_next_sibling(["td", "th"])
            if nxt is not None:
                text = nxt.get_text(" ", strip=True)
                parts = [p.strip() for p in re.split(r"[，,、]", text) if p.strip()]
                return parts, text
    return None, None


def main():
    codes = sys.argv[1:] or CODES
    for code in codes:
        try:
            r = requests.get(URL.format(code=code), headers=HEADERS, timeout=20)
            html, enc = decode(r.content)
            parts, raw = parse(html)
            print(f"=== {code}  HTTP {r.status_code}  {len(r.content)} bytes  編碼 {enc}", flush=True)
            print(f"解析結果：{parts}   （原文：{raw!r}）", flush=True)
            i = html.find("所屬產業")
            print("原始 HTML 片段：", re.sub(r"\s+", " ", html[max(0, i - 150): i + 450]) if i >= 0 else "找不到「所屬產業」", flush=True)
        except Exception as e:
            print(f"=== {code} 失敗：{e}", flush=True)
        time.sleep(0.5)


if __name__ == "__main__":
    main()
