# lceda-tina · 嘉立创原理图仿真

在 Windows 上用 Codex 读取嘉立创 EDA 专业版工程，调用本机 TINA-TI 9 仿真，生成可复核的网表、波形和指标。第一次使用建议先跑随附的 RC 低通滤波器，确认安装和波形导出都正常。

## 功能

- 读取 `.epro2` 内的原理图或 UTF-8 引脚 CSV，按条件与 PCB 焊盘网络交叉核对。只有截图时，由 Codex 先重建连接，脚本无法直接读取图片。
- 自动转换常见双脚 R、L、C，按型号和端口查找本机 TINA 加密模型。支持显式指定引脚顺序和外部明文 SPICE 模型。仓库不包含 TINA 软件或厂商模型。
- 执行直流工作点、交流扫频和瞬态分析。直流保存结果窗口截图，交流和瞬态导出逐点数据、波形图和统计值。
- 逐行读取大型波形文件，按绘图像素保留极值。重复运行相同案例时优先使用本地缓存，减少重复仿真和上下文消耗。

## 安装

需要 Windows 交互式桌面、英文版 TINA-TI 9、Python 3.10 及以上版本和 Pillow。下列 PowerShell 命令使用 Git 和 Python 启动器 `py`。如果用其他 Python，请确保安装依赖和执行脚本使用同一个解释器。

```powershell
git clone https://github.com/Hamsterism/skills.git
$skill = Join-Path $HOME '.codex\skills\lceda-tina'
if (Test-Path $skill) { throw '目标目录已存在，请先检查本地修改' }
New-Item -ItemType Directory -Force (Split-Path $skill) | Out-Null
Copy-Item .\skills\lceda-tina $skill -Recurse
py -3 -m pip install Pillow
```

如果使用自定义 Codex 技能目录，请调整 `$skill`。也可以下载仓库 ZIP，解压后将整个 `lceda-tina` 文件夹复制到技能目录。确认其中直接包含 [SKILL.md](SKILL.md) 和 `scripts`。

脚本默认查找 D 盘的 TINA。若安装在其他位置，请在运行脚本的 PowerShell 会话里设置实际路径。下面以 C 盘为例。

```powershell
$env:TINA_EXE = 'C:\Program Files (x86)\DesignSoft\Tina 9 - TI\TINA.EXE'
Test-Path $env:TINA_EXE
```

在 Codex 中新开会话，输入 `$lceda-tina`。如果安装路径不同，也可在请求中告知 Codex 实际路径。运行期间请保持桌面解锁，避免同时编辑 TINA 窗口。

## 示例一 · RC 低通滤波器

[rc.csv](examples/rc.csv) 定义 1 kΩ 串联电阻和 1 µF 对地电容。[rc.json](examples/rc.json) 设置 1 V 交流输入，扫频 10 Hz 至 100 kHz，测量 OUT。

```powershell
$skill = Join-Path $HOME '.codex\skills\lceda-tina'
$run = Join-Path $skill 'scripts\run.py'
$board = Join-Path $skill 'examples\rc.csv'
$case = Join-Path $skill 'examples\rc.json'
py -3 $run $board $case
py -3 $run $board $case --run
```

第一条 Python 命令预览网表，第二条执行仿真。理论截止频率为 1/(2πRC) ≈ **159.15 Hz**，附近的增益约为 −3.01 dB，相位约为 −45°。若只想通过 Codex 运行，可以直接发送以下请求。

> 用 $lceda-tina 运行技能自带的 RC 示例。给出幅频和相频曲线，计算 −3 dB 截止频率，并与理论值对比。

## 示例二 · 验证自己的降压电源

在 Codex 中附上工程文件，并说明供电、负载、测点和验收指标。例如：

> 用 $lceda-tina 仿真这个 TPS5430DDAR 降压电路。输入 12 V，负载 5 Ω，输出网络 VCC5V。仿真 12 ms，检查最后 2 ms 是否稳定，放大最后 12 µs。给出启动峰值、输出均值和纹波。列出所有等效模型及假设。

只想检查工程和模型时，可运行：

```powershell
py -3 $run .\board.epro2
py -3 "$skill\scripts\models.py" TPS5430
```

真实工程需要根据电源、接地和负载配置案例。脚本匹配不到唯一型号或无法确认端口时会停止。请依据器件手册核对物理脚号和模型端口，配置方式见 [技能说明](SKILL.md)。网络名区分大小写，空引脚和跨页连接需要复核。

## 查看结果

默认输出在当前目录的 `tina-results` 下，可用 `--out` 指定目录。终端会打印本次结果路径，接入外部模型或更改求解器设置后可用 `--run --refresh` 强制重跑。

| 文件 | 用途 |
| --- | --- |
| `board.json` | 检查原理图连接、空脚和网络差异 |
| `input.cir`、`mapping.json` | 核对仿真电路、节点编号和模型端口 |
| `summary.txt` | 首行指向运行目录，其余为摘要 |
| `result.png` | TINA 原始窗口截图，直流仅包含可见行 |
| `curves.png`、`wave.txt`、`metrics.json` | 交流和瞬态的曲线、原始值及指标 |

瞬态的 `min/max` 包含启动过程，`mean` 是尾段时间加权平均值，`pp` 是尾段峰峰值。默认尾段为末 20%，应先确认波形已稳定。仿真精度取决于模型、寄生参数和工况。请只使用可信来源的案例和模型文件。
