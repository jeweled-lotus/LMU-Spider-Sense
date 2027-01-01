<img src="assets/spider.png" width="72" alt="">

# LMU蜘蛛感应

[English](README.md) · [下载 Windows 安装包](https://github.com/jeweled-lotus/LMU-Spider-Sense/releases/latest) · [哔哩哔哩](https://space.bilibili.com/2736068) · [YouTube](https://www.youtube.com/@jeweled-lotus)

先看右下角。蓝车还没出现在侧窗里，那里的白光已经亮了。

我在《勒芒终极赛》里开到一号弯前，最怕盯着刹车点时，漏看了正往内线钻的车。所以我做了蜘蛛感应，让来车的位置变成屏幕边缘的一道白光。

![蓝车从右后方接近，右下角先亮起白光](assets/blind-spot-zh.gif)

### 怎么看白光

后车贴近时，屏幕底边亮起。它向右抽头，白光就跟着滑向右侧。越接近并排，光的位置越高。左右都有车时，两边会同时亮起。整个过程没有提示音。

![后车从正后方向右侧移动](assets/rear-to-side.gif)

画面中间的彩色雷达是 LMU 自带的。蜘蛛感应只负责边缘白光。为了避免幽灵车触发提示，排位赛自动关闭感应。位置来自遥测估算，白光消失也要看镜确认。

### 开始使用

1. 在 64 位 Windows 上运行 **[LMU-Spider-Sense-2.0-Setup.exe](https://github.com/jeweled-lotus/LMU-Spider-Sense/releases/latest)**。无需另装 TinyPedal。
2. 将游戏设为无边框或窗口模式。
3. 右键点击系统托盘的蜘蛛图标，点 **English/中文** 就能切换语言。首次启动默认英文。

默认开启蜘蛛感应和油刹曲线。已有自己的 HUD，可以只留蜘蛛感应。软件默认尽量放在其他桌面叠加层下方，无法改变游戏内部的绘制顺序。

### 油刹曲线

看松油、刹车和转向的时机，同时显示挡位、车速和转速。取消勾选「锁定位置」即可拖动面板，调好后在屏幕顶部确认。

![一号弯前的降挡和制动](assets/input-trace.gif)

### 后视镜 HUD

可以单独开启。左边看同组排名，镜面看圈速和剩余时间，右边看轮胎、车损和油电续航。

![后视镜 HUD 实录](assets/mirror.gif)

**预计圈数**也可以单独开启，在车辆调校页显示。比如限时赛预计跑 5.4 圈，备油时就要考虑跑完第 6 圈。

### 源码和致谢

基于 [TinyPedal 2.54.0](https://github.com/TinyPedal/TinyPedal) 开发。感谢 Xiang (S.Victor) 和所有 TinyPedal 贡献者，也谢谢 GPT6.3Astra 的帮助。是你们让这个想法成为可能。

[源码与构建说明](source/README.md#build-and-test) · [贡献者](source/docs/contributors.md) · [GPL-3.0-or-later](LICENSE.txt)

本软件为社区改版，与 Studio 397 和 TinyPedal 官方无隶属关系。安装包内附对应源码及第三方许可说明。