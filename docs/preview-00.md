# Preview 00 隔離手機試用版

- 分支 `preview/preview-00`，基準 `222c2e0`；本路線不改正式 App 程式及主分支。
- `python3 trial/build.py`、`python3 trial/fetch_assets.py`，再用 `python3 -m http.server 7389 --bind 127.0.0.1 --directory trial`。
- 本機或 CI 安裝 Playwright Chromium，以 `python3 test/smoke.py --url http://127.0.0.1:7389/ --output /tmp/mq-mobile` 跑手機流程。測試僅用瀏覽器內模擬 API；帳號、進度和購買存在該瀏覽器的 localStorage，不連正式 API 或試算表。
- CI 在指定預覽分支觸發，先跑測試，保留手機截圖與報告，只打包試用 HTML 與釘版的公開 WebP 素材，不發布原始目錄、正式程式包或設定。部署需要 GitHub Pages 的 Actions 來源與 `github-pages` 環境允許 `preview/preview-00`。
- 發布後以 `/version.txt` 確認 commit，並把測試 `--url` 換成發布網址重跑。未完成複驗前不得宣稱交付，正式版部署須獨立批准。
