# 工程目录与提交清单

日常从仓库根目录打开 Layout.bat、PlayJiading.bat、PlayY19.bat。重建宿舍使用 BuildY19.bat，走测使用 CheckY19.bat。UE5.bat、PlayUE5.bat 负责原示例校园，Build.bat 和 Play.bat 供旧版原生预览及打包使用。

| 位置 | 内容与处理方式 |
|---|---|
| Data/Buildings、Tools/Buildings | 宿舍配置、生成器、导入、测试。按版本一起提交 |
| [Tools/SurfaceLibrary](../Tools/SurfaceLibrary/README.md) | 共享材质生成与导入脚本。提交源码和 UE 资源，排除 Build/Shared/Surfaces 下的 PNG 缓存 |
| Source/ASchool/Dorm*.cpp 和 DormMode.h | 宿舍运行代码与门窗交互。新增源文件也要纳入 Git |
| Content/ASchool/Buildings/Y19、Content/ASchool/Shared/Surfaces | 独立关卡、配套材质及实例、共享 PBR 母材质与贴图。一起保存，避免材质引用缺失 |
| Data/Jiading、Content/ASchool/Jiading、Content/Generated/jiading* | 校园标定、嘉定白模、地图与碰撞快照。公开前核对来源和再分发许可。重建 Y19 需要 Data/Jiading/campus.json |
| [Tools/Launchers](../Tools/Launchers) | [底图](../Tools/Launchers/JiadingMap.bat)、[轮廓](../Tools/Launchers/JiadingBuildings.bat)、[路网](../Tools/Launchers/JiadingNetwork.bat) 和 [旧布局示例](../Tools/Launchers/LayoutDemo.bat) 入口。提取时仍从仓库根目录读取本地 blend |
| Docs/Fieldwork | 可分享的空白记录工具。原始照片、已填写数据另存根目录 Fieldwork 或 Local |
| Preview/Y19、Saved、Build | 离屏截图、日志、平面和碰撞测试路线等本机输出，已忽略。上一版截图在 Preview/Y19/V0.6.1 |
| Art、Binaries、Intermediate、DerivedDataCache、Releases、tmp、output | 本机中间产物、缓存、打包及导出目录，已忽略。实地测绘打印版仍在 output/pdf |
| Config、Native、ASchool.uproject、.gitattributes、.gitignore | 工程设置、原生源码、UE 项目和仓库规则，保留在原位 |

## 公开前核对

- 在根目录执行 `git status --short -uall`，区分先前留存的校园修改和独立宿舍改动。对照依赖分组提交，尤其检查新的地图、材质和 C++ 文件。
- 运行 `python -m unittest Tools.Buildings.test_dorm -v` 和 CheckY19.bat。干净克隆先运行 BuildY19.bat。
- 检查 `git diff --cached --stat` 和 `git diff --cached --name-only`，确认无原始模型、参考照片、测量记录、个人路径或凭据。忽略规则不会移除已经被 Git 跟踪的文件。
- 公开仓库需要单独确认第三方模型、派生数据及底图的许可。在许可未确认前保留本地副本，不自动推送。
