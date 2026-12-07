# 大衣 Blender 重做 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal：** 衣帽架上的大衣改成 Blender 模擬的衣身，加上 Blender 做的袖子，掛在勾子上會塌肩、出現 V 形皺褶。

**做法：** `tools/blender/coat.py` 在頁面 `cb` 群組的座標系裡模擬一個封閉的筒，衣領後方釘住，然後加袖子、加厚、烘遮蔽，匯出 `assets/blender/coat.json`。頁面載入它，取代 garmentGeo 做的衣身和袖子；JS 的細節改依模擬結果的前中線深度擺放。

**技術：** Blender 4.5 cloth（無外掛、固定 seed）、`tools/gltf2json.py`、three.js 頁面（CRLF，Python 以位元組替換）。

**Spec：** `docs/設計-大衣Blender-2026-12-07.md`

## Global Constraints
- 不改 GI、光線、顆粒感、浮塵；模型只用 Blender 自己做；不發佈 .glb。
- 主程式 `calibration/round2-threejs.html` 維持 CRLF（不能有單獨的 LF）。
- 三角形 ≤ 12k，json ≤ 400 KB，布料穿過柱子的頂點 = 0。
- 停損：模擬三輪做不出可用的形狀就停下來報告。

## Review Focus
- 從床上看（「站起來」「看門和衣櫃」視角）：大衣不能穿過柱子或另外兩支勾子。
- 翻領、扣子、口袋要貼在新表面上，不能浮在外面或埋進去（前中線深度表）。
- 走動模式的效能：draw call 不能增加超過 2 個（一個 mesh 取代原本 9 個以上）。
- ?pal=0 模式的材質顏色照舊（coatM 不動）。
- 托特包、衣帽架的閘門量測（standgap）不受影響。

---

### Task 1：coat.py 模擬與匯出
**檔案：** 新增 `tools/blender/coat.py`、`assets/blender/coat.{glb,json}`
**產出：** 網格 `coat_body`（座標系是 cb，y 往下為負，+z 朝前），COLOR_0 存遮蔽值，extras 存前中線深度 `front`：y 從 .3 到 1.0 每 2.5 cm 一個值。
- [ ] 寫筒的建構、釘選、柱子碰撞體、模擬，以及報告（最低點、柱子穿透數、三角形數、檔案大小）
- [ ] 執行，看預覽圖（tools/blender/preview.py）；最多三輪調參數
- [ ] 加袖子、加厚 1 cm、烘遮蔽、匯出，再轉成 json

### Task 2：頁面接上
**檔案：** 修改 `calibration/round2-threejs.html`（大衣區塊約 1240–1290 行）
- [ ] 用 PBR.gltf 載入 coat.json 放進 cb，材質 coatM，啟用 vertexColors
- [ ] 拿掉 garmentGeo 的衣身和袖子；翻領、扣子、口袋、前襟線改用 json 的 front 表定位
- [ ] 拍「外套近看」和第 25 視角的前後對照；跑 11 道閘門

### Task 3：發佈
- [ ] 建 issue、分支、交接文件第 31 段、decisions.tsv、PR（貼 VERDICT）、合併
- [ ] mkpub，publish_files（index.html 加 assets/blender/coat.json），在線上走一遍
