# 海昌 160 多变量波形分析 V1.0

## 本次四项界面更新

首次打开默认选择“下压阶段”和“实际扭矩”。原项目保存的选项优先。鼠标停在按钮、输入框或展开的下拉列表某一行约两秒，即可阅读中文提示。移开、点击或切换窗口时隐藏。图表底部工具栏若显示不全，请将窗口最大化。

[四项专项测试](专项验收.md) · [回归结果](回归报告.md) · [数值对比](计算对比.md) · [代码差异](changes.diff) · [Windows 软件包](HaichangWave_UI4_Windows.zip)

## 离线使用

在 Windows 11 x64 上解压完整软件目录后双击 release/HaichangWave/HaichangWave.exe。保留同目录的 _internal。无需网络、Excel、Python 或 PLC。仅供工程分析。参考组并不代表产品合格。

1. 用“导入 CSV / Excel”选择同布局的文件，或用“导入文件夹”读取该层文件。也可打开本次证据子目录里的 session.hcwave 查看已有结果。不要把空压转存文件与原 CSV 同时当独立样本导入。
2. 1215 项目表头第 1 行，工作表 0，CSV 编码 GB18030，逗号分隔，两项可留空自动识别。检查列映射，时间选“日期”，切分选 1215，倍率保留 1。第一个文件决定批量映射，异构表请分次追加。切换左栏工况查看空压、带料、15s，其他文件名归普通组。不同工况分开分析。导入或保存大表时需等待窗口完成计算。
3. 通用数据可用 single 每文件一次，cycle 按连续编号，trigger 按大于 0.5 的上升沿取前后窗口，重叠窗口以相邻事件行号中点截断。毫秒、秒、微秒分别选 ms、s、us。无时间列时必须显式选 index 并填毫秒周期，如 0.5。日志记录名义时间选择。时间倒退拒绝导入，非数值通道点留空。仅确认通道定义后才修改倍率及单位。
4. 在日志核查每段源行、锚点、点数、异常与分相。行号从首条数据 0 开始。1215 模式以高位到位为 0 ms。选中样本可设参考、待测、排除，按 Ctrl 多选。点击“修正选中周期的时间区间与分相”，在四行内填写起点、下压结束、回程开始、终点，单位为 ms。已有边界自动填入，无边界时自行填写。允许负数和小数，输入和最近采样点吸附结果都要严格递增。红字指出出错参数，直接修改即可。取消或关闭不改当前样本，并停止后续多选修正，之前确认的样本保留。保留原始行。要超出当前窗口，请用 single 重读并设置四个边界。通用自动分相采用方向归一化后的峰值邻域，非单峰应手动核实。
5. 下压阶段、回程阶段可做位置分析，保压阶段、完整周期仅用时间图。common 为参考组交集，union 为参与组并集，manual 手填起止。修改分析参数后点重新计算。建议先用步长 0.01 mm、最大间距 0.01 mm（0 表示不限制位置跨度）。日志给出保留点间距中位数。步长不等于传感器分辨率。回退容差默认 0.01 mm，重复和容差内回退保留首次到达点，超过阈值则该分支退出位置分析。位置缺失拒绝整个分支。相邻保留点间通道缺失、超过最大间距或时间增量超过正间隔中位数 2.5 倍时不跨越插值。
6. 选择通道与图型。横轴显示范围只控制视图，时间图填 ms，位置图填 PLC mm。工具栏可框选、平移、复位，退出缩放后点击位置曲线更新游标。散点、热力图点击选中样本，左栏选择可跨图高亮。三维默认均匀选 50 条并补选中项，填 0 全显。各统计量始终使用所有有效参考样本。实际位置 在位置域是坐标本身，观察实际位置波形请选原始时间图。
7. 保存项目会嵌入数值数据、源路径、分组、参数及日志。原始文本和未映射列以源文件为准。导出请选专用空目录，生成当前 PNG、日志和位置域矩阵、统计及样本清单。CSV 空值表示不可计算。对齐矩阵行是样本，列是 PLC mm。P5–P95 使用线性分位数，标准差采用 N−1 分母。N<2 无标准差，配对数<3 或方差为零时无相关系数。

## 在仓库副本中复验

仓库根目录保留旧版源码和回放证据，UI4 为本次版本。用全新副本和 Python 3.12，在根目录 PowerShell 中执行以下命令。验证数据写入新目录，避免混用旧结果。构建脚本要求 UI4 下存在 env。若已解压 Windows 包，请在另一份无 release 的副本中执行构建。

~~~powershell
python restore.py
Set-Location UI4
New-Item -ItemType Directory data
Copy-Item ../data/*.csv,../data/*.xlsx data
python -m venv env
env/Scripts/python.exe -m pip install -r requirements.txt
.\build.bat
$exe=(Resolve-Path release/HaichangWave/HaichangWave.exe).Path
Start-Process $exe -ArgumentList '--ui-test' -WindowStyle Hidden -Wait
$env:PYTHONPATH='.'
env/Scripts/python.exe -X utf8 tests/analytic.py
env/Scripts/python.exe -X utf8 tests/extra.py
env/Scripts/python.exe -X utf8 tests/artists.py ../app.py ../validation/run_20261218_151938
Start-Process $exe -ArgumentList '--validate' -WindowStyle Hidden -Wait
env/Scripts/python.exe -X utf8 tests/independent.py '*' validation
env/Scripts/python.exe -X utf8 tests/baseline_compare.py ../validation/run_20261218_151938 validation ../core.py
New-Item -ItemType Directory stress
Start-Process $exe -ArgumentList '--validate','--stress' -WorkingDirectory (Resolve-Path stress).Path -WindowStyle Hidden -Wait
~~~

专项测试会显示软件窗口并自动操作本应用，运行时请勿移动鼠标或遮挡窗口，避免干扰悬停计时与截图。请检查 ui-results/ui.log、validation/windows.log 及独立复核各自的结果。旧项目和本次测试原始数据均以根目录还原件为准。
