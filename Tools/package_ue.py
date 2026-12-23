"""Make a portable archive without local logs, editor previews or debug symbols."""
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

root = Path(__file__).resolve().parents[1]
game = root/'Build/UE-Win64-v0.5.3/Windows'
archive = root/'Releases/ASchool-UE5-V0.5.3-Win64.zip'
prefix = 'ASchool-UE5/'
readme = """ASchool V0.5.3  校园道路与环境试玩版

完整解压后运行本目录的 ASchool.exe。需要 Windows x64、DX12 和支持 SM6 的显卡。
WASD 移动，Shift 快走，鼠标转头，E 开关门窗，R 回到入口，H 切换提示，Esc 退出。
F8 切换 60 帧、90 帧、不限帧。默认 60 帧，每次启动时重置。
起点位于西侧的斜交路口。沿左前方铺砖小路穿过广场，可进入 L 形楼 WestHall 的首层大厅。
路口向西走，转向南即可到达 26 车位停车场。按 L 切换附近路灯的实时照明，日间灯罩保持发光。
两条河各有 5 座桥，需从桥面过河。沿中央主路向北可到 A1 教学楼，楼梯在走廊两端。
另有 24 栋教学楼和宿舍楼，走近后自动加载室内。离开再返回时门窗保留开关状态，退出游戏后重置。
沿用低鼠标灵敏度。首次启动可能需要等待着色器加载。
"""


def main():
    for name in ('ASchool.exe','ASchool/Binaries/Win64/ASchool.exe',
                 'ASchool/Content/Paks/ASchool-Windows.ucas'):
        if not (game/name).is_file():
            raise FileNotFoundError(game/name)
    archive.parent.mkdir(exist_ok=True)
    temp = archive.with_suffix('.zip.partial')
    with ZipFile(temp, 'w', ZIP_DEFLATED, compresslevel=2) as out:
        for f in sorted(game.rglob('*')):
            name = f.relative_to(game).as_posix()
            if not f.is_file() or f.suffix.lower()=='.pdb' or name.startswith((
                'ASchool/Saved/', 'ASchool/Preview/', 'Manifest_', 'Engine/Extras/GPUDumpViewer/')):
                continue
            out.write(f, prefix+name)
        out.writestr(prefix+'Readme.txt',readme.encode('utf-8-sig'))
    with ZipFile(temp) as z:
        bad = z.testzip()
        if bad:
            raise RuntimeError('CRC failed: '+bad)
        print('CRC OK',len(z.namelist()),'files')
    temp.replace(archive)
    print(archive,archive.stat().st_size,'bytes')


if __name__ == '__main__':
    main()
