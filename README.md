<img src="assets/spider.png" width="72" alt="">

# LMU Spider Sense

[简体中文](README.zh-CN.md) · [Download for Windows](https://github.com/jeweled-lotus/LMU-Spider-Sense/releases/latest) · [Bilibili](https://space.bilibili.com/2736068) · [YouTube](https://www.youtube.com/@jeweled-lotus)

Watch the bottom right before the blue car comes into view. That soft white glow is Spider Sense. It follows nearby cars along the edges of your screen in **Le Mans Ultimate**. You can keep your eyes on the braking point and still pick up a move on your inside.

![A white cue appears at the lower right before the blue car passes](assets/blind-spot-en.gif)

### Read the light

A car closing from behind lights up the bottom edge. As it pulls out to pass, the glow slides toward that side and climbs as the cars draw level. Both edges can light up at once. There are no audio alerts.

![Onboard footage of the glow moving from the bottom edge to the right](assets/rear-to-side.gif)

Only the white edge light is Spider Sense. The small colored radar in the center is part of LMU. The cue uses estimated positions and switches off in qualifying to avoid ghost cars. Keep checking your mirrors. A dark edge does not guarantee a clear lane.

### Get started

1. On 64-bit Windows, run **[LMU-Spider-Sense-2.0-Setup.exe](https://github.com/jeweled-lotus/LMU-Spider-Sense/releases/latest)** from Releases. TinyPedal is not required as a separate install.
2. Run LMU in a borderless or windowed display mode.
3. Right-click the spider in the system tray. **English/中文** switches languages in one click. English is the default.

Spider Sense and Input Trace start enabled. You can turn off Input Trace to keep your existing HUD. By default the app tries to sit below other desktop overlays. This setting cannot change the order of in-game graphics.

### Input Trace

Check throttle and brake overlap, steering, gear, speed and RPM. Uncheck **Lock positions** in the tray menu to move the panel, then confirm at the top of your screen.

![Input Trace during braking](assets/input-trace.gif)

### Mirror HUD

Optional. Class standings, lap times, session clock, tyre wear, damage and estimated fuel and energy range around your virtual mirror.

![Mirror HUD during the run to turn one](assets/mirror.gif)

**Estimated Laps** is an independent option on the setup screen. A timed race projected at 5.4 laps can take six laps to finish.

### Source and credits

Based on [TinyPedal 2.54.0](https://github.com/TinyPedal/TinyPedal). Thank you to Xiang (S.Victor) and all the TinyPedal contributors, and to GPT6.3Astra for helping make this idea possible.

[Source and build steps](source/README.md#build-and-test) · [Contributors](source/docs/contributors.md) · [GPL-3.0-or-later](LICENSE.txt)

An independent community modification. Unaffiliated with Studio 397 or TinyPedal. The installer includes the corresponding source and third-party notices.