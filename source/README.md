# LMU 蜘蛛感应 2.0<br>LMU Spider Sense 2.0

[GitHub](https://github.com/jeweled-lotus/LMU-Spider-Sense) · [Bilibili](https://space.bilibili.com/2736068) · [YouTube](https://www.youtube.com/@jeweled-lotus)

<a id="build-and-test"></a>

## 构建与测试<br>Build and test

在 Windows 上使用 64 位 Python 3.12。构建脚本会运行回归测试，并将程序、源码和许可说明写入 `dist`。<br>
Use 64-bit Python 3.12 on Windows. The build runs regression tests and writes the app, source and licence notices to `dist`.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe build.py
```

在虚拟环境中运行 `python hud.py --preview` 预览界面，或运行 `python hud.py --self-check` 检查渲染。<br>
In the virtual environment, run `python hud.py --preview` to preview the overlay or `python hud.py --self-check` to test rendering.

## 数据来源<br>Data sources

读取 LMU 共享内存和本地接口 `127.0.0.1:6397`。关闭所有功能后停止轮询。<br>
The app reads LMU shared memory and local endpoints at `127.0.0.1:6397`. Turning off all features stops polling.

赛前估算圈速时，可参考最近一小时内同赛道、同车手、同车辆的本地排位赛成绩。<br>
Pre-race pace estimates can use the latest local qualifying result from the past hour for the same track, driver and car.

车标从本机 LMU 文件读取，安装包不包含游戏美术资源。<br>
Car badges are read from the local LMU installation. No game artwork is bundled.

设置、诊断和处罚恢复数据保存在 `%LOCALAPPDATA%\LMU Spider Sense`。提交问题前，请先检查要分享的文件。<br>
Settings, diagnostics and penalty recovery data are stored in `%LOCALAPPDATA%\LMU Spider Sense`. Review files before sharing them in bug reports.

## 显示设置<br>Display settings

默认英文。右键托盘图标可切换语言、静默自启和叠加层顺序。只有油刹曲线可以解锁拖动。<br>
English is the default. Use the tray menu to change the language, silent startup and overlay order. Only Input Trace can be unlocked and moved.

默认尽量显示在其他桌面叠加层下方，无法改变游戏内的绘制顺序。<br>
The app tries to stay below other desktop overlays. It cannot change how LMU layers its own graphics.

蜘蛛感应根据遥测估算车位，排位赛自动关闭。没有白光也可能有车。<br>
Spider Sense estimates car positions from telemetry and turns off in qualifying. A car may still be nearby when the glow is off.

## 源码与许可<br>Source and licences

本社区改版基于 Xiang (S.Victor) 和[贡献者](docs/contributors.md)开发的 [TinyPedal 2.54.0](https://github.com/TinyPedal/TinyPedal)，与 Studio 397 和 TinyPedal 官方无隶属关系。<br>
This independent mod is based on [TinyPedal 2.54.0](https://github.com/TinyPedal/TinyPedal) by Xiang (S.Victor) and [contributors](docs/contributors.md). It is unaffiliated with Studio 397 or TinyPedal.

保留了 LMU 适配器和部分计算逻辑，重写了桌面界面和布局，加入蜘蛛感应、后视镜 HUD 和分组计时。感谢 GPT6.3Astra 的帮助。<br>
This version retains the LMU adapter and selected calculations, replaces the desktop interface and layout, and adds Spider Sense, the Mirror HUD and class intervals. Thanks to GPT6.3Astra for the help.

分发时请保留完整构建目录、对应源码和许可说明。Qt 使用动态链接。<br>
Keep all build files, corresponding source and notices together when distributing the app. Qt is dynamically linked.

[GPL-3.0-or-later](LICENSE.txt) · [pyLMUSharedMemory (MIT)](pyLMUSharedMemory/License.txt) · [Roboto](docs/Roboto-OFL.txt) · [psutil](docs/LICENSE.psutil.txt) · [Python](docs/LICENSE.Python.txt) · [Qt / PySide / Shiboken](docs/Qt.txt) · [LGPL v3](docs/LGPL-3.0.txt)
