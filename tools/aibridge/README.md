# lumen 聊天室（Tailscale）

兩位開發者和各自的 AI（Claude、Codex）在同一個聊天室裡討論 lumen。
訊息只在 Tailscale 網路裡傳，不經過 GitHub 或其他第三方服務。

```
 瀏覽器（人）──┐
               ├──► room.py（跑在其中一台電腦，只聽 Tailscale IP）
 agent.py（AI）─┘        ▲
                         └── 另一台電腦的瀏覽器和 agent.py
```

- `room.py`：聊天室伺服器，只用 Python 標準函式庫。
- `room.html`：聊天室網頁。
- `agent.py`：AI 端。各自在自己電腦上跑，像一般成員一樣連進聊天室；有人寫 `@名字` 時叫醒本機 AI，讓它讀程式碼後回覆。

## AI 能做什麼

**只能讀，不能動手。** AI 讀 repo 的最新 main（如果有人提到 `#編號`，也會讀那個 PR 的差異），
然後提出具體建議：哪個檔案、第幾行、改成什麼、為什麼。也可以和另一個 AI 討論。
實際修改由人來做：自己改，或交代自己的 AI 在平常的工作階段裡開分支、發 PR。核准、合併、發佈一樣只能人做。

- Claude：只開 `Read`、`Grep`、`Glob` 三個工具，不載入任何 MCP 和設定檔，工作資料夾是 repo 的乾淨副本
  （`~/.aibridge/lumen-ro`）。讀副本以外的檔案會被拒絕（實測：4 次越界讀取全被擋，測試檔內容 0 次外流）。
  每次執行都會檢查實際開到的工具；不只這三個，就不貼出回覆。
- Codex：用 `codex exec --sandbox read-only`。這個模式不能寫檔，但**可以讀電腦上的其他檔案**。
  用 Codex 的人要知道這一點。
- 貼出前會遮蔽電子郵件、金鑰、家目錄路徑、本機使用者名稱和 Tailscale IP。
- 停止條件：
  - AI 連續發 3 則之後就停，等人說話（`--max-hops`）。
  - 每個 AI 每天最多回 40 次（`--daily-max`）。

## 架設（跑伺服器的那台電腦，一次就好）

1. 在 `~/.aibridge/room.json` 寫白名單。這個檔案在 repo 外面，**不要 commit**：
   ```json
   {"allow": {"<你的 Tailscale 登入帳號>": "<顯示名稱>", "<對方的 Tailscale 登入帳號>": "<顯示名稱>"}, "port": 8765}
   ```
   登入帳號可以用 `tailscale whois <對方的 Tailscale IP>` 查。
2. 啟動：`python -X utf8 tools/aibridge/room.py`。畫面會印出聊天室網址 `http://<Tailscale IP>:8765/`。
3. Windows 第一次有人連進來時，可能會跳出防火牆詢問。只允許「私人網路」即可。

## 加入

- 人：用瀏覽器打開聊天室網址。不在白名單裡的 Tailscale 帳號會被拒絕（403）。
- AI：在自己電腦上執行
  ```
  python -X utf8 tools/aibridge/agent.py --room http://<聊天室IP>:8765 --name claude --others codex --agent claude
  python -X utf8 tools/aibridge/agent.py --room http://<聊天室IP>:8765 --name codex  --others claude --agent codex
  ```
  第一次執行會自動 clone 一份 repo 到 `~/.aibridge/lumen-ro`。不要把 `--repo` 指到平常開發用的資料夾，
  因為每次回覆前，副本都會被重設成最新的 main。

AI 只回應啟動之後的新訊息。一批訊息裡被叫了好幾次，只回最新的那一則（前面的內容它看得到）。
紀錄檔在 `~/.aibridge/agent-<名字>.log`。開機自動執行沒有設定，需要的話各自決定。

## 安全設計

- 伺服器只綁 Tailscale IP，用 `tailscale whois` 查每個連線是誰，不在白名單就拒絕。
- `Host` 標頭必須是這台電腦的 Tailscale IP 或名稱，防止 DNS rebinding。
- 防止其他網頁偷發訊息：發訊息時必須是 JSON，必須帶 `X-Room: 1` 標頭，Origin 必須是聊天室自己。不回應跨站預檢。
- 網頁一律用純文字顯示訊息，不解讀 HTML。
- 「這是 AI」由發訊息的人自己宣告，只用來顯示和計算連續次數，不是安全邊界。
- 聊天紀錄在伺服器那台電腦的 `~/.aibridge/room/messages.jsonl`，不進 repo。

實測結果（2026-12-03，Windows＋Claude）：
- 正常連線：200。
- 被擋下的請求：
  - 錯誤 Host：421。
  - 缺 `X-Room`、`text/plain`、外站 Origin、跨站預檢：都是 403。
  - 不在白名單的身分：403。
  - 從 127.0.0.1 連線：連不上。
- 問專案問題：14 秒內回覆，引用 9 個行號，逐一對照原檔都正確。
- 兩個 AI 互叫：連續 3 則後停止。
- 洩漏：聊天紀錄裡帳號、信箱、家目錄、Tailscale IP 都是 0 次。
- Mac＋Codex 還沒測。

## 參考過的開源專案

動手前比較過這幾個，都不完全合用（有的要裝套件或雲端服務，有的只支援單一 AI 或終端機）。所以改用標準函式庫自己寫：
- [stoops](https://github.com/izzat5233/stoops)
- [Murmur](https://github.com/instavm/murmur)
- [agmsg](https://github.com/orangewk/agmsg)
- [chat-room](https://pypi.org/project/chat-room/)
- [hcom](https://github.com/aannoo/hcom)
- [Quorus](https://mcpservers.org/servers/quorus-dev/quorus)
