# 最新版本 · V1.0 四项界面修改

[新版源码和使用说明](UI4/) · [Windows 下载](UI4/HaichangWave_UI4_Windows.zip) · [专项截图](UI4/专项验收.md) · [完整回归](UI4/回归报告.md) · [数值对比](UI4/计算对比.md)

根目录以下内容保留作修改前基线，复验新版请进入 UI4。

---

# 海昌 160 压接机波形分析与核验证据

[自验报告](ACCEPTANCE_REPORT.md) · [使用与复现](使用说明.md) · [最终回放](validation/run_20261218_151938) · [独立复核脚本](tests/independent.py)

- Windows 用户可下载 [软件包](HaichangWave_Windows.zip)，完整解压后运行 release/HaichangWave/HaichangWave.exe。
- [精简核验包](HaichangWave_Review.zip) 含源码、图表和数值对照。完整数据请克隆本仓库，在新副本根目录用 Python 3.12 运行 `python restore.py`。脚本仅用标准库，校验公开文件，解压三份原始 CSV 和 EXE 目录，并对照原交付清单核验。解压后按使用说明运行测试。
- 三个真实工况共 30 次事件，29 个完整周期。15 秒组首周期不完整。两份 Excel 为同一空压数据转存件。转矩未作绝对力标定。
- packages.txt 中 Full.zip 的哈希供原本地包对照。仓库将完整包按文件存放，原 README.md 保存在 使用说明.md 中。开发自验与独立验收分开记录。
