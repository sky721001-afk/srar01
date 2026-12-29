"""商工登記 API 試查（只印不存）。"""
import requests
U = "https://data.gcis.nat.gov.tw/od/data/api/"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
tests = [
    ("6BBA2268-1367-4B42-9CCA-BC17499EBE8C", "Company_Name like 誼虹科技 and Company_Status eq 01"),
    ("6BBA2268-1367-4B42-9CCA-BC17499EBE8C", "Company_Name like 誼虹科技"),
    ("6BBA2268-1367-4B42-9CCA-BC17499EBE8C", "Company_Name like 台積電 and Company_Status eq 01"),
    ("5F64D864-61CB-4D0D-8AD9-492047CC1EA6", "Business_Accounting_NO eq 70616773"),
    ("4E5F7653-1B91-4DDC-99D5-468530FAE396", "Business_Accounting_NO eq 70616773"),
    ("F05D1060-7D57-4763-BDCE-0DAF5975AFE0", "Business_Accounting_NO eq 70616773"),
]
for api, f in tests:
    try:
        r = requests.get(U + api, params={"$format": "json", "$filter": f, "$skip": 0, "$top": 50}, headers=UA, timeout=30)
        print(api[:8], f, r.status_code, len(r.text), r.text[:600].replace("\n", " "))
    except Exception as e:
        print(api[:8], f, "ERR", e)
