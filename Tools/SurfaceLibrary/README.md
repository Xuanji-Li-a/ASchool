# 校园共享 PBR 材质库

在 UE 内容浏览器打开 `/Game/ASchool/Shared/Surfaces`。这里存放 [母材质和 10 张贴图](../../Content/ASchool/Shared/Surfaces)。新楼复用这些资源，在自己的 `Buildings/<楼号>/Materials` 下保存材质实例。只调整某栋楼的颜色或砖缝间距时，请修改该楼的配置。

| 纹理名 | 建议用途 |
|---|---|
| Facing、Upright | 外墙横贴面砖、阳台竖贴面砖 |
| Punch、Metal | 穿孔板表面、金属门窗框 |
| Brick、Ashlar | 错缝砖、块石 |
| Render、Paving | 涂料、室外铺装 |
| Tile、Wood | 室内瓷砖、家具木纹 |

## 调整友园 19 号楼

编辑 [Y19.json](../../Data/Buildings/Jiading/Y19.json) 的 `facade.surfaces`，按[参数说明](../../Docs/DormY19.md)修改对应部位，再运行 [BuildY19.bat](../../BuildY19.bat)。导入会覆盖生成的实例。直接在 UE 调色时，请把最终数值写回 JSON。

## 给其他建筑复用

1. 以 `M_AS_Surface` 为父材质创建实例，为 `PackedSurface` 选择 `T_AS_<纹理名>`。每张 1024² 贴图用 R 保存明暗、A 和 G 保存法线 X 和 Y、B 保存粗糙度变化。保留 Alpha，关闭 sRGB，压缩设为 Masks。
2. 用 `AnchorCm` 指定建筑世界原点（厘米），`BuildingAxis` 的前两项填写建筑局部 X 轴在世界 XY 平面的单位方向。用 `RepeatMetres` 设置整张贴图的重复长度（米）。这套投影适合静态直角墙面与地面。
3. 设置 `BaseTint`、`Roughness`、`Metallic` 和 `Relief`。批量导入可参考 [import_dorm.py](../Buildings/import_dorm.py) 对 `import_surfaces.build` 的调用，指定新楼的实例目录。

## 从源码恢复

共享 UE 资源随 Git 保存。只需重建临时 PNG 时，在仓库根目录使用已安装 NumPy 和 Pillow 的 Python 运行以下命令。

```powershell
python -m Tools.SurfaceLibrary.surface_maps
```

输出在 `Build/Shared/Surfaces`，无需提交。完整重建可运行 `BuildY19.bat`，会同步共享库并重建 19 号楼。增加纹理时，在 [FINISHES](./__init__.py) 末尾追加名称，在 [surface_maps.py](./surface_maps.py) 中实现对应生成规则。调整旧名称的顺序会改变随机种子。
