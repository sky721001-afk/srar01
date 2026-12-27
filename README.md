# 台股資料雲端系統說明

雲端（GitHub Actions）負責「抓、存、算」，Excel 用 Power Query 讀小檔案，只負責顯示與選股設計。
Excel 讀取網址：`https://raw.githubusercontent.com/sky721001-afk/srar01/main/data/<檔名>`

> 原則：「雲端彙總」是 Excel 的資料來源，不可刪、不可改；其他分頁由使用者自行設計。

## 資料夾

| 位置 | 放什麼 |
|---|---|
| 最外層 | 程式（`.py`）與 `requirements.txt` |
| `data/` | 所有資料檔（csv），由程式自動產生，不要手動改 |
| `.github/workflows/` | 排程設定（`.yml`） |

## 程式與產出的資料

| 程式 | 做什麼 | 產出（`data/`） |
|---|---|---|
| `scraper.py` | 抓富邦「主力買賣超」，累積每日淨買超 | `主力淨買超_YYYY.csv`（每年一檔） |
| `netbuy_io.py` | 主力資料的讀寫工具（被 scraper、summarize 使用） | — |
| `price.py` | 抓上市＋上櫃每日開高低收量 | `price_YYYY.csv`、`price_closed_days.csv`（休市日） |
| `capital.py` | 抓股本 | `capital.csv` |
| `industry.py` | 抓產業分類 | `industry.csv`、`industry_long.csv` |
| `index_price.py` | 抓大盤指數：證交所加權指數、櫃買指數，每日收盤，一年一次補齊、之後逐日累積（`index_price.yml` 可手動試跑／全部重抓） | `index.csv`（日期、加權指數、櫃買指數） |
| `summarize.py` | 彙總每檔股票：主力 5/10/20/60 日、5/10/20/60 日漲幅、20MA、乖離率、新高低門檻、漲停價/跌停價、今日漲停、產業標籤；另算相對強度：3/10/20/60 日強於大盤（個股漲幅 − 所屬大盤同期漲幅，上市對加權、上櫃對櫃買，小數），並帶出 `上市櫃別` | `netbuy_summary.csv`（Excel 的「雲端彙總」） |
| `cb_list.py` | 抓統一證券可轉債清單（轉換價、餘額、發行日、到期日、賣回日等） | `cb_base.csv`、`cb_list_raw.csv`（原始備份） |
| `cb.py` | 抓 MoneyDJ 每檔 CB 當日開高低收量（只有最近一天，漏跑補不回來） | `cb_price_YYYY.csv`（每年一檔，從 2026/12/11 開始累積） |
| `cb_import.py` | 一次性匯入 CB 歷史行情（已完成） | `cb_price_YYYY.csv` |
| `cb_status.py` | CB 發行／賣回等狀態輔助 | — |
| `mops_insider.py` | 公開資訊觀測站「公司高層持股異動」單檔單月抓取＋解析＋彙總（月份用兩位數，如 `05`） | — |
| `mops_batch.py` | 批次跑內部人：全市場某月，可只補沒抓過的、可指定代號（排除 13 檔金控股，MOPS 查不到） | `insider_YYYY.csv`（每年一檔，依民國年+1911） |
| `insider_people.py` | 內部人逐人資料：每檔每月一頁，只存有異動的人（買賣、其它原因、私募、信託、設質），每列標「頭」＝屬於哪位本人（家人、利用他人名義歸到上面那位）；內部人頁、經理人戰績表、籌碼K共用 | `insider_p/民國年月.csv`、`insider_p/民國年月_done.csv` |
| `price_monthend_old.py` | 補 2023/11 以前每月最後交易日的全市場收盤（上市證交所、上櫃櫃買），內部人頁 10 年回補與低檔判斷用 | `price_monthend_old.csv` |
| `insider_web.py` | 內部人頁的資料：把逐人資料歸戶（本人＋配偶子女＋利用他人名義合併、重複列只算一次、疑非市場買進標記），每檔一個 JSON；戰績、評分在網頁上算（docs/insider.js，籌碼K 也可共用） | `insider_web/代號.json`、`insider_web/index.json` |
| `revenue.py` | 抓富邦月營收（每檔約 48 個月），依日曆年存檔 | `revenue_YYYY.csv` |
| `revenue_summary.py` | 每檔最新月營收「創幾個月新高」（讀 revenue_YYYY.csv，不連網；月營收流程跑完自動執行） | `revenue_summary.csv`（Excel 的「營收摘要」） |
| `finance.py` | 抓富邦季財報（營收、毛利、營益、稅後淨利、EPS，每檔約 85 季，單位百萬元），依日曆年存檔 | `finance_YYYY.csv` |
| `margin.py` | 抓富邦融資融券（全部上市櫃約 2000 檔，每檔近 40 筆紀錄，單位張），同日同股只留最新一筆、持續累計；每月一檔避免檔案太大 | `margin_YYYYMM.csv` |
| `tdcc.py` | 集保結算所股權分散表（免費、官方）：每檔每週總股東人數、400／1000 張以上大戶人數與持股比；`--weekly` 讀開放資料全市場最新一週，`--backfill` 用集保查詢頁回補（網站只留約 51 週） | `tdcc/前兩碼.csv` |
| `branch.py` | 抓富邦主力進出頁每檔的前15大買超與賣超分點（全部上市櫃個股，單位張），籌碼K 查詢頁用；同日重抓會覆蓋 | `branch/年/月日/前兩碼.csv` |
| `kline.py` | 把 `price_年.csv` 拆成每兩碼一個小檔，給籌碼K網頁讀K線（不用下載整年大檔）；另存代號名稱表 | `k/年/前兩碼.csv`、`k/names.csv` |
| `cb_summary.py` | 每檔 CB 一列：同日股價配 CB 收盤算溢價率、價內外、閉鎖期/到期/賣回剩餘天數；另帶入母股「近 10 日融資增減、融券增減」（全市場最近 10 個交易日，張） | `cb_summary.csv` |
| `cb_web.py` | 網頁 CB專區用：cb_summary 加上母股名稱、產業、主20（20日主力 ÷ 發行張數 × 100）、離100日高；先算好 CB創20日新高、CB量增排行兩張清單；總表另加一年後、剩一年、內部人（近3個月）、設質（近12個月）、營收創高、被投資（daily / cb / margin 三個流程跑完 cb_summary 後都會跑） | `cb_web.json` |

## 排程

| 流程 | 檔案 | 時間（台灣） | 內容 |
|---|---|---|---|
| 每日主力與彙總 | `daily.yml` | 週一至五 19:23、20:07、22:23；週二至六 08:07（補漏） | scraper → price → index_price → capital → summarize → cb_summary → 存回 |
| CB 每日行情 | `cb.yml` | 週一至五 18:07、21:07；週二至六 08:37（補漏） | cb_list → cb → 存回 |
| 內部人持股異動 | `insider.yml` | 手動（輸入 ym、limit、refresh、codes）；自動：每月 5–18 日 23:37 重抓上個月 | mops_batch → 存回。limit 0＝全部；refresh 勾選＝覆蓋已抓過的；codes＝只重抓指定股票 |
| 內部人逐人資料 | `insider_people.yml` | 自動：每月 17、20 日 00:17 補上個月；手動回補：months（指定）或 recent（往回幾個月）、chunk（每台幾個月）、parallel（幾台同時跑） | insider_people → 各台各自存回 → insider_web |
| 月營收 | `revenue.yml` | 手動（limit、refresh、codes）；自動：每月 1–11 日 12:07、18:37、22:37 | revenue.py → revenue_summary.py → 存回 |
| 融資融券 | `margin.yml` | 手動（limit、codes）；自動：週一至五 22:07、23:07（融資晚上 9 點後才更新），週二至六 08:37 補漏 | margin.py → cb_summary.py → 存回 |
| 集保股權分散表 | `tdcc.yml`、`tdcc_backfill.yml` | 週五 22:17，週六 09:17、週日 10:17 補漏；回補手動（4 份同時跑，沒補完自動接著跑） | tdcc.py → 存回 data/tdcc |
| 分點資料（籌碼K） | `branch.yml` | 手動（codes、limit、date、workers）；自動：週一至五 20:47、22:47，週二至六 08:17 補漏 | branch.py → 存回 |
| 分點回補（籌碼K） | `branch_backfill.yml` | 手動（days、workers）；自動：每天 09:05、15:05、21:05、03:05，從最近一天往前補最近 60 個交易日還沒抓齊的日子（每天約 40 分鐘，一次最多約 5 小時），補齊後沒事就結束 | branch.py --list-missing → branch.py --date（逐日）→ 每天存回 |
| 季財報 | `finance.yml` | 手動（limit、refresh、codes）；自動：5/8/11 月 1–18 日與 3 月每天 12:37、20:37 | finance.py → 存回 |
| 產業分類 | `industry.yml` | 手動或另設排程 | industry.py |
| 價量回補 | `price_backfill.yml` | 手動 | 回補歷史價量 |

- 備援來源：`scraper.py` 和 `branch.py` 先抓富邦，富邦連不上或一直回錯誤時自動改抓康和（concords.moneydj.com，同一套 MoneyDJ 頁面）。2026/12/16 用 `source_check.py`（手動跑 `source_check.yml`）比對 4 檔，兩邊數字完全一樣。
- `branch.py` 每次存檔都會重寫 `data/branch/index.csv`（已存的日子和檔數），網頁靠它知道哪幾天有分點資料。
- 籌碼K網頁在 `docs/index.html`（GitHub Pages 從 main 的 /docs 發佈），資料直接讀這個 repo 的 `data/`。
- 所有寫入資料的流程共用 `concurrency: data-write`，不會同時存檔。`branch.yml`、`branch_backfill.yml` 例外：只寫 `data/branch/`，各用自己的排隊組（`branch-write`、`branch-backfill`），不跟其他流程排隊。
- `daily.yml` 每個非主力步驟都有 `continue-on-error: true`，單一步驟失敗不影響主力資料存檔。
- 同一天重跑只會覆蓋當天資料，不會產生重複列。

## 內部人資料說明

- 欄位：資料年月、代號、統計買賣超、私募、設質、董事長、總經理、財務主管、原始列數、狀態（ok／無資料／VBA）。單位：張。
- 設質 ＝ 設質增加 − 解除質權（每列都算，只有解質的列也算）。2026-12-13 起使用；在這之前抓的月份（含從 VBA 匯入的）只算有設質的列，數字偏高，需用 refresh 重抓才會修正。
- MOPS 的月份參數 1～9 月要兩位數（`05`），程式已處理。
- 去重：同一人多列依 總經理 > 董事長 > 財務部門主管 的順序保留；特別股不計。
- 補歷史：每次跑一個月，limit 0、勾 refresh；中途被限流就用同一個月、不勾 refresh 再跑，只會補缺的。
- Excel 端 Power Query 表 `內部人` 讀 `insider_<年>.csv`（2024 起）。
- 金控股（2880–2887、2889–2892、5880）MOPS 回「請點選欲查詢之公司」，抓不到，已在 `mops_batch.py` 的 `EXCLUDE` 排除。2888 已併入 2887。
- 免申報（9103、9105、9110、9136）與不繼續公開發行（8183）會記成「無資料」，不再重試。

## 資料流

```
富邦 ──scraper──► 主力淨買超_YYYY.csv ─┐
證交所/櫃買 ─price─► price_YYYY.csv ───┼─summarize──► netbuy_summary.csv ──► Excel「雲端彙總」
capital.py ──► capital.csv ────────────┤
index_price.py ─► index.csv ───────────┤（用來算相對強度）
industry.py ─► industry*.csv ──────────┘

統一 ─cb_list─► cb_base.csv ─┐
MoneyDJ ──cb──► cb_price_YYYY.csv ─┼─cb_summary──► cb_summary.csv ──► Excel（CB 選股）
price_YYYY.csv（同日股價）─────────┘
```

## Excel 端注意

- Power Query 的 `雲端彙總` 查詢裡，`文字欄` 清單列出的欄位才當文字，其他欄一律轉數字。雲端新增「文字型」欄位（例如 `上市櫃別`）時，必須同步加進這份清單，否則整欄會變成錯誤、顯示空白。
- 相對強度的門檻（3/10/20/60 日強於大盤、最低成交量、排序週期）都在 Excel「相對強度」分頁的輸入格，雲端只算數字。

## 新增功能的做法

1. 新資料來源：新增一支程式＋一個 csv，不要塞進舊檔。
2. `daily.yml` 加一個步驟，並加 `continue-on-error: true`。
3. 選股條件（門檻、排序）盡量放在 Excel；全市場、要掃很多天歷史的重計算才放雲端。
4. 一次只加一件事，驗證後再加下一件。

## 維護提醒

- 每約 6 個月檢查一次 repo 大小（GitHub 有容量建議上限）。
- 每年 1 月第一個交易日，主力與價量資料會自動建立新年度檔。
- CB 清單日期超過 5 天沒更新，`cb.py` 的 log 會出現 ⚠ 警告。
- 可清理：舊的 `data/主力淨買超.csv`（確認年度檔運作後）；測試用檔 `probe_*.py`、`probe_*.yml`（含 `.github/workflows/` 下的）、`mops_test.yml`、`mops_diag.py/.yml`（診斷用，需要時再留）。
- 長時間的內部人補抓會佔住 `data-write`，每日排程會排隊等待，不會壞。
