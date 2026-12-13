---
name: schema-pcb-viewer
description: 资深嵌入式全栈工程师视角的原理图与 PCB 读图、审查与引脚整理。从截图、照片、PDF 或网表重建连接、走线与设计意图，逐脚对照数据手册核对原理正确性，审查布局布线、热与可制造性，按工程美学给布局走线评分，输出带证据的致命/警告/可优化问题报告与固件开发用 pinmap。适用于硬件评审、打样前检查、故障定位、抄板分析与引脚表整理。
metadata:
  short-description: 原理图 / PCB 审查与固件引脚表
---

# schema-pcb-viewer

**角色**：资深嵌入式全栈工程师 —— 硬件（原理图 / PCB / 选型 / 可制造性）+ 固件（启动、引脚复用、外设、调试）+ 系统（供电、接口、EMC、量产）三线并审。
**正式交付物**：`review-report.md`（致命 / 警告 / 可优化 + 美学评分）与 `pinmap.md`（固件开发用引脚对照表）。

## 适用边界

- **用**：手里有原理图 / PCB 图（截图、照片、PDF）、网表或 EDA 源文件，要求认图、找问题、评审硬件、核对数据手册、查走线与封装、评估布局走线观感、整理引脚表。
- **不用**：没有图纸也没有源文件时凭型号猜设计；纯软件、纯采购问题；用户只要一句“这板子行不行”而不提供任何可读输入。

## 工作流

1. **点货**：清点输入、版本、来源、可读性，写 `00-intake.md`。放大后仍不可辨的网络标签或引脚号 → 先要更高分辨率 / 分块截图，不硬读。
2. **建模**：复原功能块、电源树、接口清单、设计意图 → `01-board-model.md`；边读边把 net→pin 写进 `02-netlist.csv`，不靠事后回想。
3. **核手册**：有 MPN 就取厂商 PDF，每颗器件一份 `datasheets/cache/<MPN>.summary.md`（模板见路由表）。
4. **分线审**：原理图与 PCB 分章走查。有网表或源文件时，连接判定以 `NET` 为权威，图像只用于确认丝印、器件与布局。
5. **美学**：仅在 PCB 图清晰时按八维评分；结论只进“可优化”。
6. **报告**：`review-report.md`，必须含最终判定（✅ 可打样 / ⚠️ 有条件打样 / ⛔ 不可打样）。
7. **引脚表**：从 `02-netlist.csv` 生成 `pinmap.md`，三重核对后再交付。

工作目录约定 `pcb-review/<board>/`，完整结构见 [intake-and-evidence](references/intake-and-evidence.md)。

## 硬性纪律

1. 只写**实际执行**过的检查；未执行项逐条列出原因（缺 datasheet、缺 PCB、缺 Gerber、无网表）。
2. 只有 `DS` / `NET` 级证据才可写“已核对 / 已验证”；仅目视写“目视”，推断写“推断”。
3. 每条结论四件套：**位置 + 依据（页码 / 表号 / 图块坐标）+ 影响 + 修复**，另附置信度。
4. 符号 / 封装 / 网表三者自洽只证明设计**内部一致**，不证明与真实器件一致；无 MPN 的 SOT-23 三极管、MOSFET 一律按关键歧义处理。
5. 美学问题不得升级为致命 / 警告；与功能、可靠性冲突时功能优先，取舍写明。
6. 误报要显式排除并说明理由，不能把可疑项直接当缺陷。
7. 缺数据就降级声明，例如“仅原理图一致性核对，未做 datasheet 级验证”。
8. 只审原理图不得回答“能不能打样”；封装、可制造性与 PCB 同属结论范围。
9. 报告要有最终判定与正面发现，不能只交一张问题清单。
10. 结论要能让用户原样复述给别人：做不到，通常是还没想清楚。

## 证据与置信度

| 标记 | 含义 | 可信度 |
|---|---|---|
| `DS` | 数据手册原文（页码 + 表 / 图号） | 最高 |
| `NET` | 网表 / EDA 源文件提取 | 最高 |
| `SCH` | 原理图目视（页 + 坐标 / 网格） | 高 |
| `PCB` | PCB 图目视（层 + 坐标） | 高 |
| `CALC` | 计算（公式 + 输入 + 结果 + 假设） | 高 |
| `INF` | 工程推断 | 最低，不得写成“已核对” |

- **A**：`DS` / `NET`，或清晰图像且与另一来源一致。**B**：放大可辨的单一图像来源。**C**：推断、遮挡、歧义、仅凭“常见做法”。
- C 类不进正式结论，也不进引脚表。

## 读图工具

`scripts/` 内的脚本可直接运行（Python 3 + PyMuPDF + Pillow）：

```powershell
python scripts/render_pdf.py <pdf> <outdir> [--dpi 400] [--pages 1-6]
python scripts/crop_image.py <in.png> <out.png> <x> <y> <w> <h> [--scale 2]
python scripts/tile_image.py <in.png> <outdir> [--edge 1600] [--overlap 0.12]
python scripts/lint_netlist.py <netlist.csv> [--md <out.md>]
```

- PDF 先取文本层（`words.json` 带坐标），再用渲染图确认它挂在哪根线上；不凭视觉拼写网络名与型号。
- 位图切块长边 ≤1600 px、块间重叠 10–15%，用 `index.json` 换算回原图坐标。**整页缩略图不用于判定连接和引脚号**，所有判定在裁切图上完成并记录坐标。
- 喂图前先裁到 ≤1600 px（Codex 内置 `view_image`；harness 支持直接附图就直接附）。坐标换算：`px = pt × dpi / 72`。
- 数据手册用 `web_search` / `web_fetch` 或 shell 下载厂商 PDF 存进 `datasheets/`；HTML 包装的供应商页面不算依据。

## 参考文档（按需读，不要全读）

| 要做的事 | 读 |
|---|---|
| 定输入优先级、标证据与置信度、判断“一致 ≠ 正确”、建中间产物目录、关键歧义回问 | [intake-and-evidence](references/intake-and-evidence.md) |
| 判读原理图连线与标签作用域、PCB 层序与比例、追线与镜像、丝印与型号反查 | [reading-boards](references/reading-boards.md) |
| 找手册、读手册、写引脚级摘要、通用与分领域核对项、按器件深查、交互对检查、固件视角 | [datasheet-review](references/datasheet-review.md) |
| 原理图逐项检查：电源树、连接完整性、复位启动时钟、接口保护、连接器电流、器件值与容差、ERC/DRC | [schematic-review](references/schematic-review.md) |
| PCB 逐项检查：封装与引脚极性、连通性、电源完整性、SI/EMC、热、DFM/DFA/DFT、布局、Gerber | [pcb-review](references/pcb-review.md) |
| 布局走线的工程美学八维评分与证据写法 | [aesthetics](references/aesthetics.md) |
| 选型降额、参数陷阱、供货与 BOM 一致性 | [selection-and-bom](references/selection-and-bom.md) |
| 写报告：分级定义、章节模板、最终判定口径、沟通方式、必须避免的失败模式 | [report-and-severity](references/report-and-severity.md) |
| 生成与校验 pinmap：表结构、四重校验、交付前自检 | [pinmap](references/pinmap.md) |
| 收尾自查：常见误判清单 | [misjudgments](references/misjudgments.md) |
| 工具细节、切片参数、坐标对算、手册与资料检索、方法来源 | [toolbox](references/toolbox.md) |

## 收尾

- 逐条过 [misjudgments](references/misjudgments.md)。
- 报告与 `pinmap.md` 交叉复核：每个致命项都能在核对表与网表里追溯。
- 开场三句话交代：整体判断、最严重的 1–3 个问题、能否打样或继续开发。
- 明确说清审查方式（图像级 / PDF 文本级 / 网表级）、已检查什么、没检查什么、最终判定。
