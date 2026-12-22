"""Make a portable archive without local logs, editor previews or debug symbols."""
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

root = Path(__file__).resolve().parents[1]
game = root/'Build/UE-Win64-v0.2/Windows'
archive = root/'Releases/ASchool-UE5-V0.2-Win64.zip'
prefix = 'ASchool-UE5/'
readme = """ASchool V0.2  第一教学楼

完整解压后运行本目录的 ASchool.exe。需要 Windows x64、DX12 和支持 SM6 的显卡。
WASD 移动，Shift 快走，鼠标转头，E 开关门窗，R 回到入口，H 切换提示，Esc 退出。
F8 切换 60 帧、90 帧、不限帧。默认 60 帧，每次启动时重置。
进入门厅后向左右转，走廊两端是楼梯。首次运行可能需要等待着色器加载。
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
