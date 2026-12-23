"""Build and verify a portable Windows player from the local build."""
import zipfile
from pathlib import Path

root = Path(__file__).resolve().parents[1]
files = ['ASchool.exe', 'Content/Generated/teaching_01.scene', 'Play.bat',
         'Tools/generate.py', 'Tools/layout.py', 'Data/teaching_01.json', 'README.md']
archive = root / 'Releases' / 'ASchool-V0.3.1-Win64.zip'
archive.parent.mkdir(exist_ok=True)
with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED) as z:
    for name in files:
        z.write(root / name, name)
with zipfile.ZipFile(archive) as z:
    if z.testzip() or z.namelist() != files:
        raise RuntimeError("Archive verification failed")
print(archive, archive.stat().st_size, 'bytes')
