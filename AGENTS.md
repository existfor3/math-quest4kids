# 數學闖關島：給 AI 開發者的專案指引

給小學一到六年級孩子鞏固數學觀念的闖關網頁 app，使用者是 Allen（家長，也是專案負責人）和親友圈 5～20 個孩子。
開工前先讀：本檔、docs/設計決策紀錄.md；動到紙娃娃或任何美術圖，再讀 docs/紙娃娃架構與踩坑紀錄.md 和 .agents/skills/paper-doll-asset-qa/SKILL.md。

## 跟 Allen 合作的規矩
- 一律用**繁體中文**回覆，簡潔、手機好讀。Allen 只用手機。
- **瑕疵要自己先抓完**：交給 Allen 看的東西（圖、畫面、題目）必須先自己截圖、放大檢查過；不能讓他一直抓錯。肉眼發現、但自動檢查沒抓到的問題，先寫成新的自動檢查再修。
- 指示不清楚時先問，問題給選項讓他點選；不要自己腦補需求。
- 當嚴格的導師：發現他的想法有漏洞要直接講，附理由。
- 技術上的說法附上來源。
- 踩過的坑一律寫進 docs/ 的踩坑表；新的設計決定寫進 docs/設計決策紀錄.md（標明是 Allen 決定的還是 AI 建議的）。
- 不要事先沒問就改價格、每日上限、獎勵規則這類遊戲經濟設定。

## 目錄
- `app/`：正式程式。`Code.gs`（後端 API）、`Content.gs`（題庫、大陸、島、商城 CATALOG）、`Index.html`（整個前端，單檔）、`安裝碼.gs`（Allen 手機上貼的 39 行載入器，平常不用動）、`bank.txt`＋`build_bank.py`（題庫原稿與檢查／產生器）
- `build/build.js`：把 app/ 壓縮打包成 `build/out/mq-bundle-<版本>.gz`（`npm install` 後 `node build/build.js`）
- `trial/build.py`：組出可在瀏覽器單機跑的試玩版 `trial/index.html`（後端用 `test/gas-mock.js` 模擬 Apps Script，資料存在 localStorage）；圖檔放 `trial/v1/`、`trial/v2/`、`trial/v2/items/`（不進 git，從 Hugging Face 下載）
- `test/`：Playwright 截圖與流程測試（smoke.py 走註冊→答題→過關；shots_*.py 截商城、飾品疊圖、購買與小屋）。腳本裡的路徑是舊環境的絕對路徑，用之前改成 repo 相對路徑
- `tools/`：Hugging Face Jobs 上跑的美術腳本（生圖、拆紙娃娃圖層、驗收、打包）。**正本在 HF 資料集的 `tools/`**，這裡是副本；改了要兩邊一起更新
- `docs/`：設計決策、紙娃娃架構與踩坑紀錄
- `.agents/skills/paper-doll-asset-qa/`：紙娃娃／圖層驗收技能

## 架構重點
- 後端：Google Sheets＋Apps Script。試算表「數學闖關島」ID `10yrBfmSSEbfAU5pG5GVZ4bZ5_TDjrKBCU5Lwr6X3fUw`，分頁 users、sessions、attempts、likes、_app。
- 前端：Apps Script 回傳的單頁網頁；所有畫面在 Index.html 的 `VIEWS`；`render()` 重畫整頁；`call(action, payload)` 呼叫後端（`google.script.run.api`）。
- 每日規則：一天最多 4 個新關卡、最多 120 金幣（Code.gs `DAILY_NEW_LEVELS`、`DAILY_COIN_CAP`），前後端都要擋。
- 紙娃娃 v2：`dollHTML(look, 寬)` 疊 `v2/doll/` 的圖層；`DOLL2` 是 `v2/doll/manifest.json` 的內容（改了圖層要更新）；飾品位置在 `ACC2`。
- 美術：Hugging Face 公開資料集 `existfor/math-quest-assets`。`v1/` 舊圖、`v2/doll/` 紙娃娃圖層、`v2/items/` 新畫風物品與圖示（前端 `V2I` 名單裡的名稱讀 v2）。
- 背景音樂、音效：Web Audio 即時合成（Index.html 的 `SND`），沒有音檔。

## 測試（每次改完都要做）
1. `python3 app/build_bank.py`（改題庫時）
2. 語法檢查：`node -e "new Function(require('fs').readFileSync('app/Content.gs','utf8')+require('fs').readFileSync('app/Code.gs','utf8'))"`
3. `python3 trial/build.py`，用 Playwright 開 `trial/index.html` 跑 test/smoke.py，並在 390×844 手機尺寸逐頁截圖看：地圖、答題、結果、商城各分頁、換裝、小屋兩區、朋友、家長。不能有 pageerror，按鈕不能被底部選單蓋住。
4. 動到美術或紙娃娃：照 paper-doll-asset-qa 技能做完驗收。

## 部署（正式版）
Allen 的手機網址不用變，換程式包就好：
1. `node build/build.js` → 產生 `build/out/mq-bundle-<版本>.gz`
2. 把這個 .gz 上傳到 Allen 的 Google 雲端硬碟（不要公開分享），取得檔案 ID
3. 試算表 `_app` 分頁：A1 改成新檔案 ID（B1 寫版本說明），原本的 A1 搬到 A3（B3 寫「上一版程式包 <版本>」）。安裝碼以檔案 ID 為快取鍵，換 ID 立即生效
4. 請 Allen 用手機實際開一次，再看試算表確認資料有寫進去
5. 出問題就把 A1 改回 A3 的 ID
- 目前上線版本：v202612082338，檔案 ID `1xKLP3P-dMQNBZCFL9wC9gtqR58i96xH3`；上一版 `1K_8-dKZ0n3HSr1tL3Ownzi45iTlqAa0V`
- 如果你沒辦法存取 Google 雲端硬碟和試算表，就把 .gz 檔交給 Allen，告訴他上面第 2、3 步怎麼在手機上做

## 美術工作（Hugging Face Jobs）
- 需要環境變數或 secret `HF_TOKEN`（Allen 的 Hugging Face 帳號 existfor，要有寫入權限）
- 跑法：`hf jobs uv run --flavor <機型> --secrets HF_TOKEN https://huggingface.co/datasets/existfor/math-quest-assets/resolve/main/tools/<腳本>.py <參數>`
  - GPU（a100-large）：`gen.py`（紙娃娃修圖，Qwen-Image-Edit-2511＋Lightning 4 步，`--cands` 每項出 4 張候選）、`items.py`（物品生圖，Z-Image-Turbo，`--only`、`--seeds`、`--prompt 名稱=提示詞`）
  - CPU：`layers.py`（cpu-upgrade，拆圖層＋自動驗收，輸出 v2/doll/、v2/qa/）、`pick.py 名稱:種子[:legs]`（定稿候選）、`overview.py`（驗收總覽）、`packitems.py`（把 v2/items 打包成 sprite 給試玩版）、`patch.py 檔案 舊字串 新字串`（小改資料集裡的檔）
- 先上傳腳本、確認上傳成功，才啟動工作；從 log 確認跑的是新版
- GPU 預算：Allen 設上限 US$10，2026-12-09 已用約 US$7。開 GPU 工作前先估成本並告訴他

## 待 Allen 決定
- 複習題拿到的金幣，要不要算在每天 120 的上限裡（目前算在裡面）

## 還沒做（依設計決策紀錄）
- 中高年級每島只有 3 關（低年級 7 關完整）
- 奧數支線、留言貼圖、每日小禮、擴建第二間房間
- 寵物破 7 個觀念就到最後階段，後兩塊大陸沒有進化目標
- 星等由瀏覽器算好送後端，後端沒重新判題
