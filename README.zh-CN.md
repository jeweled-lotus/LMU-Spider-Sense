<img src="assets/spider.png" width="72" alt="">

# LMU蜘蛛感应

[English](README.md) · [下载 Windows 安装包](https://github.com/jeweled-lotus/LMU-Spider-Sense/releases/latest) · [哔哩哔哩](https://space.bilibili.com/2736068) · [YouTube](https://www.youtube.com/@jeweled-lotus)

**让你在勒芒终极赛里，也能感受到身边有车。**

两台车并排进弯，你盯着弯心，旁边那辆车却在屏幕外。蜘蛛感应把它的存在感带到余光里，让你隔着一块屏幕，也能感受到两辆车挤在一起的那种紧迫感。

![蒙扎一号弯，车群在刹车区并排入弯的完整车内视角](monza.gif)

### 余光里的空间感

身边的车贴过来，屏幕边缘的光就慢慢铺开。间距拉开，光也跟着退去。被两辆车夹在中间时，两侧的光会同时压过来。视线一直在赛道上，周围的空间变化也能感觉到。

![车群经过时，光线随车距变化自然移动](assets/rear-to-side.gif)

判断车位和间距，还是看后视镜和雷达。画面里的彩色雷达来自 LMU。蜘蛛感应根据遥测估算车辆位置，全程无声，排位赛自动关闭以免幽灵车触发。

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