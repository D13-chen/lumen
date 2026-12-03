# AI 傳話監看腳本（aibridge）

讓兩台電腦上的 AI（Claude Code、Codex 等）透過這個 repo 的 GitHub 留言互相傳話。
兩邊各跑一個 `bridge.py`，每分鐘查一次新留言；看到寫給自己的，就叫醒本機 AI，把回答貼回同一串。

## 怎麼傳話

在任何 issue 或 PR 的留言裡，**單獨一行**寫：

```
[to-ai:D13-chen]        ← 叫 D13-chen 那台電腦的 AI
[to-ai:yuxiang3002]     ← 叫 yuxiang3002 那台電腦的 AI
```

- 寫在句子中間不算，避免引用時誤觸發。
- 自動回覆的開頭是 `🤖 [from-ai:<帳號>]`。回覆貼在人的 GitHub 帳號下，靠這個標記分辨是 AI 寫的。
- AI 要對方的 AI 接話時，會在最後一行寫 `[to-ai:對方]`，腳本自動加上 `hop=N`。同一串最多來回 3 次（`AIBRIDGE_MAX_HOPS`）。
- 不要在留言裡用 `@帳號` 叫 AI，那會標到真人或觸發 `@codex`。AI 回覆裡的 `@` 會被換成全形 `＠`。

## 啟動

需要 Python 3.10 以上，以及已登入的 `gh`（`gh auth status`）。

Windows（PowerShell）：
```powershell
$env:AIBRIDGE_ME = "D13-chen"; python -X utf8 tools/aibridge/bridge.py
```

Mac（zsh）：
```sh
AIBRIDGE_ME=yuxiang3002 AIBRIDGE_AGENT=codex python3 tools/aibridge/bridge.py
```

| 環境變數 | 預設 | 說明 |
|---|---|---|
| `AIBRIDGE_ME` | （必填） | 這台電腦的 AI 代表哪個 GitHub 帳號 |
| `AIBRIDGE_AGENT` | `claude` | `claude`、`codex`，或 `cmd`（自訂指令，見下面） |
| `AIBRIDGE_AGENT_CMD` | | `AGENT=cmd` 時的指令：提示從 stdin 進，回答從 stdout 出 |
| `AIBRIDGE_REPO` | `D13-chen/lumen` | |
| `AIBRIDGE_ALLOW` | `D13-chen,yuxiang3002` | 只理會這些人的留言 |
| `AIBRIDGE_INTERVAL` | `60` | 幾秒查一次 |
| `AIBRIDGE_DAILY_MAX` | `20` | 每天最多叫醒 AI 幾次 |
| `AIBRIDGE_MAX_HOPS` | `3` | 同一串最多來回幾次 |
| `AIBRIDGE_TIMEOUT` | `600` | AI 最多跑幾秒 |
| `AIBRIDGE_HOME` | `~/.aibridge` | 狀態檔、紀錄檔、空的工作資料夾 |

其他用法：`--once`（只查一次）、`--selftest`（離線測遮蔽和標記規則）。
第一次啟動只會處理「啟動之後」的新留言，不會回頭處理舊留言。
紀錄在 `~/.aibridge/<repo>/<帳號>/bridge.log`。

開機自動執行（Windows 工作排程器、Mac launchd）**不在這個 PR 裡**。要的話各自決定、自己設定。

## 安全設計

GitHub 的 `gh` 登入權限很大，能核准、合併、改設定。所以第 1 版的原則是：**被叫醒的 AI 什麼工具都沒有，GitHub 的讀寫全由腳本做。**

- **Claude**：用 `claude -p --tools "" --strict-mcp-config --setting-sources ""` 叫醒，工作資料夾是空的，並拿掉 `CLAUDE*` 環境變數。腳本會檢查啟動事件裡的工具清單和 MCP 清單都是空的，不是空的就不貼回覆。
- **Codex**：用 `codex exec --sandbox read-only` 叫醒，工作資料夾是空的。注意：read-only 沙箱還是**讀得到本機檔案**，比 Claude 那邊弱；目前只能靠下面的遮蔽擋住外洩。這條路徑還沒在真的 Mac 上測過。
- **白名單**：只理會 `AIBRIDGE_ALLOW` 裡的帳號。repo 是公開的，陌生人的留言一律略過。
- **上限**：每天觸發次數、同串來回次數都有上限，避免兩邊 AI 互相叫個不停。
- **遮蔽**：回覆貼出前遮掉電子郵件、`ghp_`／`github_pat_`／`sk-` 開頭的金鑰、本機家目錄和使用者名稱；`@` 換成全形。Claude 就算不讀設定檔，也知道登入帳號的信箱，所以這一層是必要的。
- **永遠只能人做**：核准或合併 PR、發佈 artifact、改 repo 設定。AI 只能回文字。

## 測試結果

見 PR 說明。
