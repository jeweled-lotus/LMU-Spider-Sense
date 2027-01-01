<img src="assets/spider.png" width="64" alt="">

# LMU Spider Sense

[下载免安装版 · Windows 64 位](https://github.com/jeweled-lotus/LMU-Spider-Sense/releases/latest/download/LMU-Spider-Sense.exe) · [中文演示](https://www.bilibili.com/video/BV1oe2vzfEGs/)<br>
[Download portable EXE · Windows x64](https://github.com/jeweled-lotus/LMU-Spider-Sense/releases/latest/download/LMU-Spider-Sense.exe) · [English demo](https://youtu.be/cYLbEZs0Bzg)

在《勒芒终极赛》中，屏幕边缘的白光随车距变化，让你用余光感受到身边的车。<br>
In Le Mans Ultimate, a white glow at the screen edges grows as cars get closer, so you can sense them in your peripheral vision.

![白光随车辆移动 / The glow moves with nearby cars](assets/rear-to-side.gif)

## 使用方法<br>Setup

双击 `LMU-Spider-Sense.exe` 运行。更新时先从托盘退出，再用新版替换原文件，设置会保留。<br>
Run `LMU-Spider-Sense.exe` directly. To update, quit from the tray and replace the EXE. Your settings are kept.

从安装版切换时，先退出并卸载旧版。如需开机启动，请在免安装版里重新勾选。<br>
Switching from the installer? Quit and uninstall the old version first. Re-enable **Start with Windows** if needed.

1. 可与 TinyPedal 同时运行，也可将蜘蛛感应置于 TinyPedal 下方。<br>
   Spider Sense can run alongside TinyPedal and appear behind its overlays.
2. 将游戏设为无边框或窗口模式。<br>
   Run LMU in borderless or windowed mode.
3. 右键托盘图标开关功能，点 **English/中文** 切换语言。<br>
   Right-click the tray icon to toggle features or switch languages with **English/中文**.

默认开启蜘蛛感应和油刹曲线。<br>
Spider Sense and Input Trace are on by default.

### 油刹曲线<br>Input Trace

油门、刹车、转向、挡位、车速、转速<br>
Throttle, brake, steering, gear, speed and RPM

![油刹曲线 / Input Trace](assets/input-trace.gif)

### 后视镜 HUD<br>Mirror HUD

同组排名、圈速、剩余时间、轮胎、车损、油电续航<br>
Class standings, lap times, session clock, tyres, damage and estimated range

一箱油能跑完的比赛，预计燃油或能量不足时，后视镜会提示到发车绿灯亮起。<br>
In races that fit on one tank, the mirror warns of a fuel or energy shortfall until the green flag.

![后视镜 HUD / Mirror HUD](assets/mirror.gif)

### 预计圈数<br>Estimated Laps

赛前打开「车辆调校 → 基础」，在「虚拟能量」旁查看预计圈数。<br>
Before the race, open the Basic setup tab to see estimated laps next to Virtual Energy.

### 致谢<br>Credits

基于 [TinyPedal 2.54.0](https://github.com/TinyPedal/TinyPedal)。感谢 Xiang (S.Victor)、所有贡献者和 GPT6.3Astra。<br>
Based on [TinyPedal 2.54.0](https://github.com/TinyPedal/TinyPedal). Thanks to Xiang (S.Victor), all TinyPedal contributors and GPT6.3Astra.

非官方社区改版，与 Studio 397 和 TinyPedal 官方无隶属关系。<br>
An independent community mod, unaffiliated with Studio 397 or TinyPedal.

[源码与构建](source/README.md#build-and-test) · [贡献者](source/docs/contributors.md) · [许可证](LICENSE.txt)<br>
[Source and build instructions](source/README.md#build-and-test) · [Contributors](source/docs/contributors.md) · [GPL-3.0-or-later](LICENSE.txt)
