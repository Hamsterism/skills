# schema-pcb-viewer · 原理图与 PCB 审查

用 Codex 审查嘉立创 EDA 等工具导出的图纸和网表，定位电路连接、布局布线和器件选型问题，整理固件开发所需的引脚表。

## 可以检查什么

- **原理图**　按电源树和功能模块核对引脚、极性、供电、复位、启动配置及接口保护。
- **PCB**　检查回流路径、去耦布局、走线、散热、可制造性和测试点，单独评价布局布线的整洁度。
- **器件与封装**　结合型号、数据手册和 BOM 核对封装、额定值、降额及关键器件选型。
- **固件引脚表**　整理网络、物理脚号和外设功能，标明证据来源及仍待确认的连接。

## 安装

将本目录完整复制到 Codex 技能目录，保留 `SKILL.md`、`agents`、`references` 和 `scripts` 的相对位置。以下 PowerShell 示例使用 Git 和 Python 3.9 以上版本。如果已经克隆仓库，在仓库的上级目录运行并跳过第一行。

```powershell
git clone https://github.com/Hamsterism/skills.git
$dest = Join-Path $HOME '.codex\skills\schema-pcb-viewer'
if (Test-Path $dest) { throw '目标已存在，请先检查本地修改' }
New-Item -ItemType Directory -Force (Split-Path $dest) | Out-Null
Copy-Item .\skills\schema-pcb-viewer $dest -Recurse
py -3 -m pip install PyMuPDF Pillow
```

PyMuPDF 用于渲染 PDF 和提取带坐标的文字，Pillow 用于分块和裁剪图片。单独运行网表检查脚本只需 Python 标准库。

## 使用示例

新开 Codex 会话，附上同一版本的原理图 PDF、PCB 各层截图和网表。能提供 BOM、叠层与关键器件型号时，一并附上。

> 用 $schema-pcb-viewer 审查这块嘉立创控制板。重点核对电源、MCU 启动脚、CAN 收发器和接地回流。按严重程度列出问题，给出图纸位置、依据和修改建议，另生成固件引脚表。

只有截图时，可以缩小范围。

> 用 $schema-pcb-viewer 检查这张降压电源截图。标出能确认的连接和需要补充的资料，把推断与数据手册已核实的结论分开。

### 单独检查 CSV 网表

将连接整理成每个引脚一行的 CSV，例如：

```csv
net,component,pin
SDA,U1,12
SDA,U2,3
SCL,U1,13
SCL,U2,4
```

保存为 `netlist.csv`，在文件所在目录运行以下命令。

```powershell
py -3 "$HOME\.codex\skills\schema-pcb-viewer\scripts\lint_netlist.py" netlist.csv --md check.md
```

脚本会报告重复记录、同一引脚分属多个网络、单端网络及缺失字段。单端网络可能是测试点或有意留空，需结合图纸判断。

## 审查输出

完整审查的主要交付物为 `review-report.md` 和 `pinmap.md`。报告区分图纸观察、网表连接、数据手册依据和推断，列出未执行的检查。截图无法确认隐藏层连接或实际电气性能，打样前还应执行 EDA 工具中的 ERC 和 DRC。

参阅 [审查流程](SKILL.md)、[脚本用法与参考来源](references/toolbox.md)。需要电路仿真时，可另用同级的 [lceda-tina](../lceda-tina/README.md)。
