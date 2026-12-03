# 給 AI 助手（Claude / Codex）的規則

這個 repo 由兩個人和各自的 AI 一起開發。開工前一定要先做：
1. 讀 `docs/交接-給接力開發者.md`（進度、原則、怎麼跑、閘門）。
2. 讀 `docs/decisions.tsv` 最後 20 行。
3. 用 `gh issue list` 看開著的 issue，從最優先的開始（目前是 #10）。

工作方式：
- 一項工作 = 一個 issue = 一條分支 = 一個 PR。分支名 `<issue編號>-<簡短英文>`，例如 `10-walk-transparent`。
- 不要直接推 main：main 有保護，必須發 PR，由另一個人核准才能合併。
- 發 PR 前跑完 9 道閘門（交接文件第 5 節），把 `gates.txt` 的 VERDICT 那行貼進 PR 說明。
- 主程式 `calibration/round2-threejs.html` 必須維持 CRLF 換行。
- 不改 GI、光線、顆粒感、浮塵；模型只用 Poly Haven（CC0）或 Blender 自己做；不發佈 .glb/.gltf/.bin。
- 回覆使用者用繁體中文。
- 做完一段：更新交接文件第 8 節「交接狀態」，並在 `docs/decisions.tsv` 加一行（CRLF）。
- 線上 artifact 只有 repo 擁有者那邊能發佈；PR 合併後由擁有者那邊發佈。
- 預覽：每個 PR 會自動部署到 Cloudflare Pages 的預覽網址（正式版 https://lumen-52n.pages.dev ）。發 PR 後，把預覽網址貼進 PR 說明，並用手機尺寸實際點一次改到的功能。
