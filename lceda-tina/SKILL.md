---
name: lceda-tina
description: 读取嘉立创 EDA 专业版 epro2、引脚网表或根据截图重建连接，匹配 TINA-TI 9 自带加密模型，执行直流、交流和瞬态仿真，自动绘制波形并分析大数据量结果。适用于 Windows 上的 EasyEDA 电路与开关电源验证。
---

# 嘉立创到 TINA-TI

用户给工程和目标后，主动完成提取、建模、执行和结果解释。保持原设计只读。使用本技能目录下的 scripts/run.py，Python 3.10+，Windows 交互桌面、Pillow 和英文 TINA-TI 9。默认使用本机 D 盘安装，其他路径设置 TINA_EXE。专用进程可能短暂显示窗口，完成后结束该进程。避免并行或与用户正在编辑的 TINA 会话混用。

```powershell
$p=(Get-Item ~/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe).FullName
$s="$HOME/.codex/skills/lceda-tina/scripts/run.py"
& $p -B $s $board
& $p -B $s $board $case --run
```

将 $board、$case 设为工程和本地 JSON 路径。首条脚本只读图，第二条需桌面权限。省略 --run 可预览 input.cir 和 mapping.json。默认输出当前目录 tina-results，可用 --out 指定。无需重跑相同案例，外部求解设置变更或检查收敛时加 --refresh。仅在需要时读取局部 board.json、摘要和裁剪曲线，避免把整份工程、模型库、波形送入上下文。

## 从连接到测试电路

- 优先用 .epro2 内 .epru。按符号引脚与带 NET 的直线导线求连接，有单 PCB 时按 Unique ID 比对可匹配焊盘。检查位号、空网络、跨页同名、镜像、总线、直接相接引脚和未装器件。issues 为空不能证明全覆盖。缺位号可由同 ID 的 PCB 补足。复杂层次、多单元或缺失网络时，用嘉立创插件 help、discover、doc.api 搜索 netlist，读取对应设计的原理图网表并本地转 UTF-8 CSV，表头 ref,pin,net,value，每引脚一行。仅有图片时先核实关键连线。
- 按用户测点追溯驱动、反馈、供电、负载和回流。大板选择 include 子电路，保留影响结果的外围，连接器和数字控制器用有依据的边界条件替代。标明省略部分。未知关键条件先查工程与可信规格，必要时做标注假设的多场景分析。
- 双脚 1/2 的 R、L、C 按值转换。values 可覆盖数值，M 表示兆，m 表示毫，零欧需明确等效电阻。其余器件优先自动匹配本机加密库。禁止直接执行工程内嵌指令。缺模型时界定等效模型有效范围，无法支持的指标明确留空。

## 自动匹配

直接预览，保留器件完整型号。脚本读取 SPICELIB 的 TLD 端口清单，让 TINA 通过 .lib 加载同名加密库。对照 mapping.json 的 builtin 核实型号、端口顺序、物理脚、分析类型和未建模焊盘。CSV 可增加 label 列存引脚功能名。自动匹配要求型号和端口唯一。TPS5430 DDA/DDAR/DDAT 内置脚序，允许 NC、ENA 悬空，9 脚若存在须接 6 脚同网。

如缺少后缀映射或端口歧义，用 `& $p -B "$HOME/.codex/skills/lceda-tina/scripts/models.py" TPS5430` 查候选。核对手册后在案例加入 `"builtin":{"U4":{"name":"TPS5430","file":"TPS5430_TRANS.lib","pins":[7,2,3,5,8,1,4,6],"open":[2,3,5]}}`。pins 按模型端口排列，open 只列允许悬空脚，各自使用独立节点。不要猜测相似型号。显式 models 优先于 builtin，用于明文库或等效器件，可与自动匹配混用。

## 案例 JSON

```json
{"include":["R1","C1"],"ground":"GND","sources":[["Vin","IN","GND","AC 1"]],"mode":"ac","range":"DEC 50 10 100k","probes":["OUT"]}
```

省略 include 表示全选。sources 每行依次为唯一 SPICE 名、正负网络、参数，可追加 Rload 等负载。所有网络名大小写须一致。脚本自动编号，参照 mapping.json 还原。只用自己构造的单行参数。

- dc 用 DC 5 等源，省略 range。读 result.png 可见行并按节点还原。行被截断时缩小分析范围或重新编号关键节点。
- ac 用单一 AC 1 激励，按需加直流偏置。检查扫频实际范围、增益单位、相位及交点，勿把非单位输入下的输出当增益。
- tran 如 range 为 "1u 8m"，源为 "PULSE(0 5 10u 1u 1u 4m 10m)"。按最快边沿和时间常数选步长、稳态窗口，核实实际采样。开关电路补充 ESR、源阻抗和初始条件影响，必要时减小步长复验。
- models 示例 {"U1":["X",[3,2,7,4,6],"AMP"],"D1":["D",[2,1],"DTEST"]}，依次为 SPICE 前缀、模型端口顺序对应的物理脚号、模型名和参数。示例脚号仅用于说明语法。library 指向本地已展开的 ASCII .MODEL 或 .SUBCKT 文件，路径相对运行目录。内部器件会改名，含支路引用的复杂结构用自包含子电路。

## 反馈

交流和瞬态运行自动生成 curves.png、metrics.json、wave.txt，summary.txt 首行指向运行目录。直接展示曲线并链接数据。按列名映射网络，交流保留幅值和相位。瞬态默认统计末 20%，放大末 1%。可设 `"tail":"2m","zoom":"12u","currents":{"IL1":["DCR","VCC5V",0.035]}`，电流为同一采样组两个已探测节点电压之差除以实际串联电阻（Ω）。min/max 为全程，mean 为尾段时间加权平均，low/high/pp 为尾段极值和峰峰值。先检查尾段是否稳定并覆盖足够周期，不能直接把尾段当稳态。逐行统计，图按像素区间保留极值，定量分析用原始数据。等候仿真窗口最多约 10 分钟，等待导出约 5 分钟，缺测点或范围截断则不写新摘要。直流仍读取 result.png。

仅在确认 TINA 输出与测点、范围匹配后报告实跑结果。wave.txt 中各星号标题可有独立横轴，分段计算，校验端点、异常、有效样本和单位。摘要极值包含启动过程。对照解析值或规格，按需要跑输入、负载、容差角点。给出结论、条件、关键数值与裕量、模型限制、结果图和文件链接。失败时看 dialog.png、settings.png 和网表，修正有证据的问题后重试，禁止拿旧缓存或理论值冒充本次结果。
