# LMU蜘蛛感应 · LMU Spider Sense 2.0

为 Le Mans Ultimate 设计的无声驾驶提示，基于 TinyPedal 2.54.0。默认开启蜘蛛感应和油刹曲线。后视镜 HUD 与预计圈数可在托盘菜单独立开启。关闭所有功能时停止轮询。使用窗口或无边框窗口模式。

后车接近时，白光从屏幕下缘随车向两侧移动。排位赛关闭感应。宽屏会缓和正后方的横向位移。位置和范围由遥测估算，光晕消失并不保证没有来车。

默认将本程序的叠加窗口放在游戏正上方，让其他独立的桌面叠加层优先显示。该选项无法改变游戏内部绘制顺序。默认使用英文。右键点击托盘图标，选择 English/中文 即可切换语言，重启后保留选择。调校页统一显示为 5.4 LAPS。开机启动时静默进入托盘。

## LMU Spider Sense for Le Mans Ultimate

LMU Spider Sense and Input Trace start enabled. The mirror HUD and Estimated Laps are optional. English is the default. Right-click the tray icon and select English/中文 to switch languages. The tray menu also controls silent login startup, positioning and overlay order. Disable all features to stop polling. Use borderless or windowed mode.

A silent white glow tracks nearby cars from the bottom edge to either side. Qualifying is excluded. Ultrawide screens ease small movements directly behind you. All positions are approximate. An unlit edge does not guarantee clear space.

By default, LMU Spider Sense places its windows directly above the game, below other desktop overlays. This cannot reorder graphics drawn inside the game. A setup estimate such as 5.4 LAPS is a projection.

[GitHub](https://github.com/jeweled-lotus) · [Bilibili](https://space.bilibili.com/2736068) · [YouTube](https://www.youtube.com/@jeweled-lotus) · [TinyPedal](https://github.com/TinyPedal/TinyPedal)

## Build and test

Use Windows and 64-bit Python 3.12. The build script runs the regression tests and creates a portable folder under `dist` with matching source and notices.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe build.py
```

Run `python hud.py --preview` from an activated environment for a brief sample outside the game. Use `python hud.py --self-check` for a rendering smoke test. For a new build, keep all files in the output folder together.

## Data and credits

感谢 Xiang (S.Victor) 和所有 TinyPedal 贡献者的开源分享，也谢谢 GPT6.3Astra 的帮助。是你们让这个想法成为可能。

Thanks to Xiang (S.Victor) and all the TinyPedal contributors for sharing your work, and to GPT6.3Astra for the help. You made this idea possible.

Reads LMU shared memory and local endpoints on `127.0.0.1:6397`. For a pre-race pace reference, the HUD can read the most recent local qualifying result within one hour, matching track, driver and vehicle. Where available, badges are read from the user's installed LMU UI archive at runtime. No game artwork is distributed. Layout, local diagnostics and penalty recovery data are stored in `%LOCALAPPDATA%\LMU Spider Sense`. Do not upload that directory with a bug report without reviewing it first.

Community modification, unaffiliated with Studio 397 or TinyPedal. Based on TinyPedal 2.54.0 by Xiang (S.Victor) and [contributors](docs/contributors.md). This edition retains the LMU adapter and selected calculations, replaces the desktop shell and widget layout, adds the short mirror layout, independent positioning, session handling, class intervals and telemetry presentation. See [GPL v3 or later](LICENSE.txt). Preserve the notices and provide the corresponding source with distributed builds.

Bundled [pyLMUSharedMemory](pyLMUSharedMemory/License.txt) is MIT licensed. See [Roboto](docs/Roboto-OFL.txt), [psutil](docs/LICENSE.psutil.txt), [Python](docs/LICENSE.Python.txt) and [Qt / PySide / Shiboken](docs/Qt.txt) notices. Qt is dynamically linked. See [LGPL v3](docs/LGPL-3.0.txt).
