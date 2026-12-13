# 工具、脚本与资料来源

## 1. 环境与依赖

- Python 3.9+，需要 `PyMuPDF`（`fitz`）与 `Pillow`。
- 缺库时：`python -m pip install --user pymupdf pillow`（先问用户是否允许安装，或改用已有工具）。
- 所有临时脚本放 `pcb-review/<board>/tools/` 保留作证据，不污染用户工程目录。

## 2. scripts/ 里的脚本

### render_pdf.py — PDF 转图 + 带坐标文本

```powershell
python scripts/render_pdf.py <pdf> <outdir> [--dpi 400] [--pages 1-6,9] [--no-words]
```

输出：

- `page-01.png`、`page-02.png` …（RGB，无 alpha）
- `page-01.words.json`：`[{"t": 文本, "x": pt 左, "y": pt 上, "x1": pt 右, "y1": pt 下}]`
- `index.json`：每页 `{page, png, px: [w,h], pt: [w,h]}`，用于坐标换算

先用 `get_toc()` 看目录；短文档（≤15 页）整本渲染，长文档只渲染相关 10–20 页。

### crop_image.py — 裁切 + 放大

```powershell
python scripts/crop_image.py <in.png> <out.png> <x> <y> <w> <h> [--scale 2] [--sharpen] [--max-edge 1600]
```

裁切坐标以原图像素为准，`index.json` / `words.json` 的坐标可直接换算后传入。放大用 LANCZOS；对比度 / 锐化只用于辨认，不改变几何。越界会裁到图内并告警，完全越界则报错退出。

### tile_image.py — 大图切块

```powershell
python scripts/tile_image.py <in.png> <outdir> [--edge 1600] [--overlap 0.12]
```

输出 `tile-r{行}c{列}.png` 与 `tiles.json`（每块的原图偏移与尺寸），块间重叠默认 12%。喂给读图工具前用本脚本或 `crop_image.py` 把长边压到 ≤1600 px。

### lint_netlist.py — 网表算术校验

```powershell
python scripts/lint_netlist.py <netlist.csv> [--md <out.md>] [--min-endpoints 2]
```

CSV 列：`net, component, pin, sheet, evidence, confidence`（大小写与顺序不重要，按表头识别）。

检查项：单端点网络、同一 (component, pin) 出现在多个网络、同一网络多个名字疑似断网、行内字段缺失、置信度非法值、每器件引脚数统计。输出给人工复核用，不自动改结论。

退出码：`0` 干净，`1` 发现问题（这是检查器给出的信号，不是脚本失败），`2` 输入不可用。带 `--md` 时同时写出一份可直接引用进报告的 Markdown。

## 3. 坐标与比例

- PDF 文本坐标单位是 point（1/72 英寸）；换算像素 `px = pt × dpi / 72`。渲染后要乘同一系数才能与 `words.json` 对齐。
- 位图标定比例：用已知 pitch（2.54 mm 排针、0.5 mm QFP、0402 焊盘）反推 `px/mm`，并写出误差。
- 每次裁切都把 (x, y, w, h) 与来源图名记进 `evidence/`，报告里才能复现。

## 4. 读图工具

- Codex 内置 `view_image` 一次看一张本地图片；harness 支持直接附图时可直接附。
- 图先裁到 ≤1600 px 长边，不要整页缩略图直接判定连接与引脚号。
- 一次调用只想清几个具体问题（“U3 第 5 脚接的是哪个网络？”），比“看看这张图”有效。

## 5. 数据手册与资料检索

- `web_search` 定位厂商 PDF（KiCad / TI / ST / Microchip / Espressif / Diodes / onsemi 等官网），`web_fetch` 或 shell 下载存进 `datasheets/`。
- 记录型号、封装、文档版本 / 日期、URL 与获取日期，写进 `datasheets/datasheet_index.md`。
- 供应商 HTML 页面（不是 PDF / 图纸）不算核对依据。
- 找不到就向用户索取，或把相关项标为未验证。

## 6. 方法来源

本 skill 的审查契约、证据分级与报告结构参考并整合了以下公开工作（仅借鉴方法论，不复刻其工具链）：

| 来源 | 借鉴点 |
|---|---|
| [RavenClaude review-schematic-and-layout](https://github.com/mcorbett51090/RavenClaude/blob/main/plugins/hardware-electronics-engineering/skills/review-schematic-and-layout/SKILL.md) | 正确性 → 完整性 → DFM/DFA/DFT 的三段式；封装 / 引脚 / 极性是首要杀手；按目标板厂规则并留余量；blockers / integrity / hardening 分级 |
| [kicad-happy](https://github.com/aklofas/kicad-happy) | 审查契约、证据基准（datasheet / raw-file / analyzer / inference）、误报排除、未执行披露、正面发现、上一版对比、一致性 ≠ 物理正确性、热焊盘过孔计数、差分对容差、按器件类深查、交互对检查 |
| [precision-afe-review](https://github.com/mintandkiwi/precision-afe-review) | 证据驱动、网表优先于渲染图、解释 why、按“必须改 / 建议 / 通过”收口、精密模拟专题 |
| [kicad-schematic-review](https://github.com/settchan2003-design/kicad-schematic-review-skill) | 分阶段审查、每颗 IC 一份审查文件、数据手册摘要缓存、pass/fail/warning/manual_review 标签、电流路径 70%/100% 降额规则 |
| [datasheet_reader](https://github.com/1Lethe/datasheet_reader_skill) | 短文档整本看图、长文档目录定位 10–20 页、表格优先、逐条引用页码 / 表号 / 图号 |
| [vision skill](https://github.com/KuaaMU/mcp-vision-bridge) | 看不到图就不要假装看到；优先真实文件路径；一次调用看多张图；针对具体问题提问 |
