# 在 ASchool 学 UE 5.6

V0.3.2 默认打开 Campus。可以直接在校园练习，若要与本教程的单楼示例一致，在内容浏览器双击 `Content/ASchool/Generated/Teaching01`。校园配置和更新流程见[校园布局](Campus.md)。

适合有 C++、Python 基础，第一次接触三维编辑器的开发者。每天 30～45 分钟，第一周的目标是独立找到建筑、修改样板、验证交互和读懂生成流程。

## 今天先做这 15 分钟

1. 在项目根目录打开 PowerShell，执行 `.\UE5.bat Editor`。新克隆的项目先运行 `.\UE5.bat Build`。已有编辑器窗口时直接用当前窗口。首次加载时等着色器编译完成。
2. 在右侧「世界大纲 / Outliner」搜索 `Campus_Building1`，选中后将鼠标移到视口，按 **F** 聚焦。按住右键移动鼠标转头，配合 **WASD** 飞行，**Q/E** 下降和上升。按住右键滚动滚轮调整速度。
3. 找到教室，点工具栏绿色「运行 / Play」，点击视口获取鼠标。走到门前按 **E**，穿过门后关门。按 **Esc** 结束编辑器内运行。这里的 E 是游戏映射，和编辑模式的 E 功能不同。
4. 按 **Ctrl+空格** 打开内容侧滑菜单，进入 `Content/ASchool/Generated`，分别找出 Teaching01、Meshes、Materials、Textures。能解释场景、几何体、表面和贴图的区别就完成了第一课。

**练习时保护样板**　生成器会重建带 ASchoolGenerated 标签的对象。编辑练习请用「文件 → 将当前关卡另存为」存到 `/Game/Practice/Day01`，先新建 Practice 文件夹。修改共享材质前先复制材质到 Practice，再赋给练习关卡的组件。另存关卡不会复制材质。正式的门窗、碰撞与 HUD 测试请回到 Teaching01。执行 Build 或 Import 前保存工作并退出编辑器。

## 七天练习

| 天 | 练习 | 完成标准与官方中文资料 |
|---|---|---|
| 1 | 完成上面的 15 分钟，切换透视和顶视图，找到正门、走廊和楼梯 | 从室外飞到二层。[关卡编辑器](https://dev.epicgames.com/documentation/zh-cn/unreal-engine/level-editor-in-unreal-engine?application_version=5.6) · [视口控制](https://dev.epicgames.com/documentation/zh-cn/unreal-engine/viewport-controls-in-unreal-engine?application_version=5.6) |
| 2 | 在练习关卡添加一个 Cube，用 W、E、R 平移、旋转、缩放，在 Details 中修改数值，尝试吸附 | 把默认 1 米立方体缩放为 2 × 0.2 × 3 米的墙。位置使用厘米，Scale 是倍率。[视口控制](https://dev.epicgames.com/documentation/zh-cn/unreal-engine/viewport-controls-in-unreal-engine?application_version=5.6) |
| 3 | 切回 Teaching01。先从大纲观察静态建筑，再分别尝试 Play 和 Simulate | 解释为什么试玩时才出现门窗。查看 SchoolMode.cpp 中的 BeginPlay 和 BuildScene。[运行和模拟](https://dev.epicgames.com/documentation/zh-cn/unreal-engine/playing-and-simulating-in-unreal-engine?application_version=5.6) |
| 4 | 在练习关卡将 M_Plaster 的副本赋给墙。查看 Base Color、Normal、Roughness 的连线，尝试用 0.2 和 0.8 两个常量控制粗糙度 | 同一机位比较高光宽度，再在墙边添加一盏 Rect Light，逐次只改变一个变量。对照 Tools/import_ue.py 的 make_material |
| 5 | 在 Practice 创建 Actor 蓝图，添加点光源，用 BeginPlay → Delay → Toggle Visibility，放进练习关卡 | 能演示延时熄灯并说明组件和 Actor 的关系。[蓝图入门](https://dev.epicgames.com/documentation/zh-cn/unreal-engine/blueprints-visual-scripting-in-unreal-engine?application_version=5.6) |
| 6 | 从 Source/ASchool/SchoolMode.cpp 的 Tick 追踪 E 键到 Walk.h 的 target、toggle，再回到组件变换 | 在断点中看到门的 open 状态变化。[C++ 编程](https://dev.epicgames.com/documentation/zh-cn/unreal-engine/programming-with-cplusplus-in-unreal-engine?application_version=5.6) |
| 7 | Play 中按 ~ 打开控制台，依次执行 `stat fps` 和 `stat unit`，记录室外、教室、楼梯三处 Frame、Game、Draw、GPU | 选最慢的机位，判断哪项耗时最高。同一命令再执行一次可隐藏统计。[Stat 命令](https://dev.epicgames.com/documentation/zh-cn/unreal-engine/stat-commands-in-unreal-engine?application_version=5.6) |

## 把编程经验用在校园里

| 要改变的东西 | 先看这里 |
|---|---|
| 建筑布局、对象尺寸 | Data/teaching_01.json → Tools/generate.py |
| 网格细节和 UV | Tools/campus_blender.py |
| 建材颜色、表面纹理 | Tools/surfaces.py |
| UE 资产和关卡装配 | Tools/import_ue.py |
| 走路、碰撞、开关门窗 | Source/ASchool/Walk.h |
| 玩家相机、光照和界面 | Source/ASchool/SchoolMode.cpp |

本工程用米记录平面 X、Y。换成 UE 的位置时，前向对应 UE X，右向对应 UE Y，高度对应 UE Z。例如平面 (3, 5) 米、高 1.6 米的点在 UE 中是 (500, 300, 160) 厘米。

**常见误区**　大纲中的一间教室可能是合并网格，点击桌子会选中整块模型。额外摆放的练习墙不会自动进入本项目的 C++ 碰撞表。正式改布局要修改配置，再按 README 的生成流程操作。16 GB 内存的机器建议一次只开一个编辑器，编译、生成和打包分开进行。
