# ASchool V0.6.4 · 友园 19 号楼参数化宿舍

双击 [PlayY19.bat](PlayY19.bat) 进入独立关卡。首层进门左转走到尽头，右手最后一间是四人间，倒数第二间是二人间。瞄准门窗按 E 或鼠标左键开关。F 切换飞行，F7 切换局部照明，F8 切换画质，R 回到入口。首次从源码构建请先安装 NumPy 与 Pillow，再运行 [BuildY19.bat](BuildY19.bat)。

| 工作内容 | 入口 |
|---|---|
| 调整立面、材质、房型和家具 | [Y19.json](Data/Buildings/Jiading/Y19.json) · [参数与生成说明](Docs/DormY19.md) |
| 共享 PBR 材质库 | [UE 资源](Content/ASchool/Shared/Surfaces) · [纹理清单、生成与复用](Tools/SurfaceLibrary/README.md) |
| 生成与测试 | [BuildY19.bat](BuildY19.bat) · [CheckY19.bat](CheckY19.bat) |
| 问题排查与复盘 | [开发经验记录](Docs/DevelopmentNotes.md) |
| 校园标定与漫游 | [Layout.bat](Layout.bat) · [PlayJiading.bat](PlayJiading.bat) |
| 模型提取和旧示例编辑器 | [Tools/Launchers](Tools/Launchers) |
| 实测记录与仓库整理 | [空白采集表](Docs/Fieldwork/Youyuan19-20.html) · [项目目录与提交清单](Docs/Workspace.md) |

立面参考友园 19 号楼照片，室内和构件尺寸仍按估算值生成。独立关卡保留临时入口，未加入 19–20 号连接楼。可在 `facade.courtyard` 调整窄窗、百叶和阳台分段，在 `facade.surfaces` 调整材料。重新构建只读校园标定。

## 嘉定校区与示例校园

双击 [PlayJiading.bat](PlayJiading.bat) 进入 UE 5.6 嘉定白模。F 切换步行和飞行，WASD 移动，Shift 加速，飞行时 E 上升、Q 下降、T 切换垂直俯视。M 切换局部小地图和全校总览。数字键 1、2、3 定位到图书馆、栋梁桥、桃李桥。二维编辑器里按 B 描路，M 多选。修改后先关闭漫游窗口，再点“生成嘉定白模”更新关卡。原有 PlayUE5.bat 仍进入示例校园。

双击 [Layout.bat](Layout.bat) 进入 2000 × 2400 m 的嘉定校区标定工程。可以搜索楼名和桥名，修正路网、岸线、岛屿和建筑白模。数据写入 [Data/Jiading/campus.json](Data/Jiading/campus.json)。本地模型和底图不随 Git 分发。使用 [JiadingNetwork.bat](Tools/Launchers/JiadingNetwork.bat) 从本地 Blender 模型提取道路和水系，使用 [JiadingBuildings.bat](Tools/Launchers/JiadingBuildings.bat) 提取建筑。详见 [嘉定校区标定指南](Docs/Jiading.md)。

双击 [LayoutDemo.bat](Tools/Launchers/LayoutDemo.bat) 编辑 [原示例校园](Data/campus.json)，可以调用 Blender 和 UE5 重建示例关卡。下文中的游戏场景和性能数据均指示例工程。两种模式平面编辑只需要 Python 3.10 或更高版本和现代浏览器。

**[道路设施、停车场和广场](Docs/Environment.md)** · [路网与轮廓楼](Docs/Streets.md) · [编辑器操作指南](Docs/LayoutEditor.md) · [场地与建筑配置](Docs/Campus.md) · [河流和湖泊参数](Docs/Rivers.md)

示例校园沿路布置 134 盏路灯和 107 棵行道树。西侧斜交路口向西再转向南可到 26 车位停车场。WestHall、一教和东湖边各有一处铺装广场。按 **L** 可切换附近路灯的实时照明。想沿用上版布局，可导入 [V0.5.2 示例](Data/examples/campus_v052.json)。

默认 UE 场景包含 12 栋四层教学楼和 12 栋三层学生公寓，共 636 间房。两条河贯穿校园，道路跨河处生成 10 座桥。西侧新增一栋 L 形的 WestHall，首层大厅可进入。出生点在斜交路口，从左前方的铺砖小路走向雨棚即可进楼。原有 24 栋模板楼远处显示简化外观，接近时异步加载完整楼栋。校园尺寸与水系均为示例布局，尚未使用学校实测资料。

**[河湖配置教程](Docs/Rivers.md)** · [当前布局](Data/campus.json) · [V0.4.1 等宽双河](Data/examples/campus_v041.json) · [V0.3.3 无河布局](Data/examples/campus_v033.json)

**[校园配置教程](Docs/Campus.md)** · [楼栋位置、朝向和高度](Data/campus.json) · [宿舍参数](Data/dorm_01.json)

**[UE5 七天上手指南](Docs/UE5-Start.md)** · **[逐层配置教程](Docs/FloorPlans.md)** · [当前 JSON](Data/teaching_01.json) · [V0.2 兼容示例](Data/examples/teaching_v02.json)

只查看布局时，运行 `python Tools/floorplan.py` 并打开 `Preview/FloorPlan.html`。此步骤仅依赖 Python 标准库。

## 0.3 系列

| 版本 | 主要变化 | 示例 |
|---|---|---|
| V0.3.1 | 按楼层配置房间、走廊、隔墙和门洞 | [教学楼布局](Data/examples/teaching_v031.json) |
| V0.3.2 | 多栋建筑的位置、朝向、标高和楼体高度，新增四人宿舍 | [双楼布局](Data/examples/campus_v032.json) |
| V0.3.3 | 24 栋建筑分区加载、远景外壳、窗户渐变与性能对照测试 | [无河布局](Data/examples/campus_v033.json) · [测试数据](Docs/Campus.md) |

旧版示例用于复现布局，加载与渲染使用当前版本的实现。

## 从 GitHub 克隆后启动

在 Windows x64 上安装 UE 5.6、Visual Studio 2022 的 C++ 游戏开发工具、Windows SDK、.NET Framework 4.8 SDK 和 Python 3.12。打开工程目录中的 PowerShell，按顺序执行以下命令。

```powershell
.\UE5.bat Check
.\UE5.bat Build
.\UE5.bat Verify
.\UE5.bat Play
```

如未识别引擎，请先设置 `$env:ASCHOOL_UE`，指向含有 Engine 子目录的 UE 5.6 安装目录。首次编译会自动生成解决方案。工作区有完整的 Content 目录及 `Content/Generated/campus_ue.scene` 时，直接运行无需 Blender。

修改 [教学楼配置](Data/teaching_01.json) 后，先安装 Blender 4.5 LTS，设置 `$env:ASCHOOL_BLENDER` 为 blender.exe 的完整路径。生成中文标牌需要 Windows 微软雅黑字体。然后运行下列命令。

```powershell
python -m pip install numpy pillow
.\UE5.bat Art
.\UE5.bat Import
.\UE5.bat Campus
.\UE5.bat Verify
```

只修改校园或宿舍时，可跳过 Art 和 Import，从 Campus 开始。提交布局变更时将 JSON、生成的 UE 资产与碰撞快照一起提交。`Art/`、`Preview/`、`Build/` 和 `Releases/` 是本地输出目录，不随 Git 同步。根目录的 ASchool.exe 是单楼原生原型，由 Build.bat 生成。

## UE 5.6.1 试玩

**直接玩独立版**　运行 `.\UE5.bat Package` 后双击 `Build/UE-Win64-v0.5.3/Windows/ASchool.exe`。也可运行 `python Tools/package_ue.py` 制作便携压缩包。首次运行需要几秒加载着色器，可能短暂只看到天空。

默认上限为 60 FPS，按 F8 依次切换 90 FPS、不限帧和 60 FPS。底部提示显示的是上限。笔记本长时间游玩建议保持 60 FPS。要看实际帧率，可在开发版游戏控制台输入 `stat fps`。

本机双击 [PlayUE5.bat](PlayUE5.bat) 进入第一人称游戏。编辑场景时运行 `.\UE5.bat Editor`，按播放后会出现可操作的门窗、室内灯光和 HUD。默认地图为 [Campus](Content/ASchool/Campus/Campus.umap)，保留单楼地图 [Teaching01](Content/ASchool/Generated/Teaching01.umap)。

WASD 移动，鼠标转头，Shift 快走，E 操作门窗，H 切换提示，R 返回入口，Esc 退出独立游戏窗口。沿步道进入门厅，左右转到走廊，靠近教室门后看向门板并按 E。两侧楼梯可通往四楼。

执行 Capture 和 Bench 后可在 `Preview/` 查看游戏实机截图，包括 UE_Exterior.png、UE_Room.png 和 Bench_Hall_240.png。

## V0.2 光照与性能测试

测试机为 i7-14650HX、16 GB 内存和 RTX 4060 Laptop 8 GB。使用 UE 5.6.1 游戏模式、DX12、1600×900 离屏输出，关闭帧率上限及垂直同步。两版均等编辑器资源编译完成，每段固定机位预热后再往返移动，按 360 帧统计。P95 表示 95% 的帧耗时不超过该数值。结果包含游戏线程和渲染等待，实际全屏运行会受分辨率、功耗等因素影响。

| 机位 | V0.1 平均 / P95 | V0.2 平均 / P95 | 平均耗时降幅 | 静止时画面上 1/3 平均亮度差 |
|---|---|---|---|---|
| 教室 | 8.76 / 9.83 ms | 5.12 / 6.01 ms | 42% | 0.517 → 0.262 |
| 走廊 | 8.94 / 10.15 ms | 4.77 / 5.56 ms | 47% | 0.353 → 0.237 |

亮度差以 0 到 255 灰度值计算，取第 180、200、220、240 帧，相邻两张同一像素之差取绝对值再求平均。这个指标反映固定镜头下天花板和灯具附近的变化，不能证明移动时完全没有闪烁。采样与帧耗时统计分开进行。

原始测试机的两组记录存放在 `Build/Baseline02` 和 `Build/Window02`。其他机器可以运行 Bench 后执行 `python Tools/measure_lighting.py` 测量当前版本。

## 原生 Direct3D 11 原型

双击 **ASchool.exe**，保持旁边的 `Content/Generated/teaching_01.scene` 路径不变。便携包请先完整解压。需要 Windows x64 和 Direct3D 11 硬件，运行已生成场景无需安装 Python、UE5 或 Blender。首次启动如未捕获鼠标，单击窗口进入。

1. 沿步道直行，通过门廊后进入横向走廊。转向左侧或右侧查看门牌。
2. 靠近教室门并面向门，出现提示后按 E。门向侧面滑开。走到教室后排可以操作窗户。
3. 楼梯在走廊两端靠前门的一侧。沿外侧梯段走到平台，转身沿内侧继续上楼。下楼走反方向。
4. 如果迷路，按 R 返回室外出生点。

| 按键 | 功能 |
|---|---|
| WASD、鼠标 | 行走、左右平移、转头和俯仰 |
| Shift | 按住快走 |
| E | 开关附近面向的门窗，站在门洞中时禁止关门 |
| R | 回到入口，保留已打开的门窗 |
| H | 显示或隐藏底部操作提示 |
| Esc | 释放鼠标，再按一次退出。单击窗口继续 |

## 修改教学楼

退出游戏，修改 UTF-8 文件 [Data/teaching_01.json](Data/teaching_01.json)，双击 **Play.bat**。脚本先运行 Python 生成场景再启动游戏。直接双击 exe 会使用上次生成的场景。生成器仅依赖 Python 3.9+ 标准库。配置错误时会保留上一次成功生成的文件。

| 字段 | 默认值 | 可用范围或含义 |
|---|---|---|
| name | 第一教学楼 | 1～12 个字符，不能含空白 |
| floors | 4 | 1～8 层 |
| floor_height | 3.6 | 3.3～4.2 米 |
| rooms_per_wing | 2 | 1～4，走廊前后各分左右两翼。标准层房间数为此数乘 4 |
| room_width / room_depth | 8.4 / 7.6 | 7～11 米 / 6.8～10 米 |
| corridor_width / lobby_width | 5 / 5.6 | 4.8～6 米 / 4～8 米 |
| desk_rows / desk_columns | 5 / 6 | 1～7 排 / 1～8 列，还需符合净空限制 |
| overrides | 101 | 覆盖标准层指定房间的桌椅排数或列数 |
| floor_plans | 2、3 | 自定义楼层配置，包含 rooms、corridors、walls |

标准层房号从正门一侧的左端开始，沿走廊向右递增，再从后门一侧左端继续编号。自定义层的房号由 JSON 指定。减少楼层数时请同步删除超出范围的 floor_plans 和 overrides 项。桌椅太密会自动拒绝，减少排数或列数即可。

## 开发环境检查

本机验证了 Python 3.12.6、Visual Studio 2022 17.14、MSVC 14.44、Windows SDK、.NET Framework 4.8 SDK 和 Git。UE 的 SwarmInterface 编译需要 .NET Framework SDK。原生 Windows 试玩版使用 C++17 与 Direct3D 11，使用 VS 安装器的 vswhere 定位编译器，无须把 cl.exe 加入全局 PATH。

Blender 4.5.18 LTS 安装在 `F:\Blender\blender-4.5.18-windows-x64`。已用 Cycles 和 RTX 4060 OptiX 验证建模、贴图、渲染和 FBX 回读。建模脚本使用已安装的 NumPy、Pillow 和 Windows 微软雅黑字库。直接运行原有 ASchool.exe 仍会打开 Direct3D 11 原型。

## 开发命令

在工程根目录运行以下 PowerShell 命令。便携包只带运行及配置所需文件，编译和测试命令用于源码工作区。

```powershell
python Tools/generate.py
.\Build.bat
python Tools/test_config.py -v
.\ASchool.exe --preview
```

- `Build.bat` 生成场景，编译并运行通行检查，随后构建 exe。加参数 `check` 只编译测试程序。
- `Tools/test_config.py` 用独立临时文件覆盖 1、3、4、8 层四种布局，以及无效配置和重复生成。通行测试使用游戏的碰撞逻辑沿指定路径走到教室后排，检查楼梯、门窗和出口。测试不能替代对所有自由路径的手动检查。
- `--preview` 用 Direct3D WARP 离屏渲染四个固定视角到 Preview 目录，输出 BMP。交互窗口使用硬件设备，实际帧率需要在本机运行时测量。
- `python Tools/generate.py Data/teaching_01.json --output Build/example.scene` 生成独立测试场景，可用 `.\Build\check.exe Build/example.scene` 测试。
- `Tools/generate.py` 定义房间、墙体、楼板、折返楼梯、家具和场地。`Source/ASchool/Walk.h` 实现共享场景加载、步行碰撞和门窗状态。`Native` 内是 Windows 试玩程序、着色器与测试。
- 场景文件首行为版本和尺寸，后续为房间记录和模型记录。坐标使用米，X 向右、Y 向前、Z 向上。请编辑源 JSON，避免直接编辑生成文件。

## Blender 和 UE5 制作流程

执行 Art 后可打开 `Art/Teaching01.blend`，贴图位于同级 Surfaces 目录。场景包含两台相机和可动门窗。导出的 `Art/Campus.fbx` 省略门窗，由 UE5 在运行时创建可交互对象。Blender 预览保存在 `Preview/`。

[ASchool.uproject](ASchool.uproject) 目标是 UE 5.6，默认位置 `F:\Epic Games\UE_5.6`。其他路径可在当前进程中设置 `ASCHOOL_UE` 指向含 Engine 子目录的安装根目录、`ASCHOOL_BLENDER` 指向 blender.exe。生成脚本只将当前进程的 Zen 和 DDC 缓存引导到工程内的 DerivedDataCache。

| 命令 | 功能 |
|---|---|
| `.\UE5.bat Check` | 列出解释器、编译器、Blender、UE 和关卡状态 |
| `.\UE5.bat Plan` | 检查楼层配置，输出可交互的 Preview/FloorPlan.html |
| `.\UE5.bat Art` | 从当前 JSON 重建碰撞数据、贴图、FBX、Blender 场景和预览，再回读检查。修改这些生成物前请另存副本 |
| `.\UE5.bat Build` | 生成项目文件，构建 Development Editor Win64，限制三个并行编译任务 |
| `.\UE5.bat Import` | 自动执行 Build，再调用编辑器内的 Tools/import_ue.py 导入资产、生成材质和关卡 |
| `.\UE5.bat Campus` | 读取校园 JSON，生成宿舍、台阶和道路，复用教学楼资产，组装校园并同步碰撞 |
| `.\UE5.bat Verify` | 使用 NullRHI 检查游戏模式能否读到建筑和房间。此命令不测渲染 |
| `.\UE5.bat Capture` | 在 Preview 目录生成校园全景、两栋楼外景、教室、支廊和宿舍实机截图 |
| `.\UE5.bat Bench` | 在 1600×900 离屏游戏模式下运行教室、走廊、室外、宿舍和西侧道路路线，关闭垂直同步与帧率上限。修改 C++ 后先执行 Build |
| `.\Tools\profile_campus.ps1 -Rounds 2` | 打包后验证门窗状态恢复，对比分区与全量加载，保存到 Build/Logs/Campus033 |
| `python Tools/measure_lighting.py` | 分析 Bench 生成的固定视角截图，比较相隔 20 帧的四张图的亮度变化 |
| `.\UE5.bat Editor` | 打开校园地图 |
| `.\UE5.bat Play` | 通过 UnrealEditor 的游戏模式运行地图，窗口 1600 × 900 |
| `.\UE5.bat Package` | 编译并打包 Win64 开发版到 Build/UE-Win64-v0.3.3/Windows。复制时保留整个 Windows 文件夹 |
| `python Tools/package_ue.py` | 生成可分发的 Win64 ZIP，排除调试符号、日志和本地配置，校验 CRC |

重新生成前关闭编辑器。教学楼资产位于 `/Game/ASchool/Generated`，宿舍和场地资产位于 `/Game/ASchool/Residence`。脚本通过四个定位点校准 Blender 与 UE 的坐标，更新带 ASchoolGenerated 标签的对象。导入报告分别在 Saved/ASchoolImport.json 与 Saved/ASchoolCampus.json。

本机使用 UE 5.6.1 和 DX12。采用太阳级联阴影、天空光、屏幕空间反射和环境光遮蔽，关闭 Lumen、虚拟阴影贴图和网格距离场。标准教室有四盏矩形光源，自定义房间按尺寸布灯。走廊和室内灯随距离和楼层渐变。16 GB 内存环境建议关闭其他大型编辑器。

地面接触阴影与天花板灯晕由 `Tools/surfaces.py` 根据 JSON 布局近似生成到 `R_Contact.png`，通过第二套 UV 映射。它们不会跟随手动移动的桌椅或灯具变化。修改教学楼布局后重跑 Art、Import 和 Campus。窗外反光可能随视角变化。首次编译着色器时可能短暂卡顿。

## 当前边界

V0.3.3 按楼栋加载近景模型，碰撞数据、门窗状态、远景外壳和场地常驻。编辑器未运行游戏时看到的是简化外观。门窗状态不跨进程保存。暂未加入校区山水、真实校园测绘、多人或 NPC。首次实测建议记录层高、教室宽深、走廊净宽、每翼房间数、楼梯位置和一张带尺寸标注的楼层简图。
