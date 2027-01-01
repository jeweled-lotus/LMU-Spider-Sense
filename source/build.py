"""Run checks, then build the Windows app. Use --onefile for the portable EXE."""
import os
from pathlib import Path
import subprocess
import sys
import shutil
import zipfile

root=Path(__file__).resolve().parent
os.chdir(root)
def run(*args):
    subprocess.run([sys.executable, *args], check=True)


def portable():
    from about import VERSION
    from PyInstaller.utils.win32.versioninfo import (
        FixedFileInfo, StringFileInfo, StringStruct, StringTable, VarFileInfo,
        VarStruct, VSVersionInfo,
    )

    stage = root / "build" / "portable"
    stage.mkdir(parents=True, exist_ok=True)
    name = "LMU-Spider-Sense"
    version = tuple(map(int, VERSION.split("."))) + (0,)
    fields = {
        "ProductName": "LMU Spider Sense",
        "FileDescription": "LMU Spider Sense - Portable",
        "FileVersion": ".".join(map(str, version)),
        "ProductVersion": VERSION,
        "OriginalFilename": name + ".exe",
        "LegalCopyright": "GPL-3.0-or-later | Based on TinyPedal",
    }
    info = VSVersionInfo(
        ffi=FixedFileInfo(filevers=version, prodvers=version, flags=0, OS=0x40004, fileType=1),
        kids=[
            StringFileInfo([StringTable("040904B0", [StringStruct(k, v) for k, v in fields.items()])]),
            VarFileInfo([VarStruct("Translation", [1033, 1200])]),
        ],
    )
    resource = stage / "version.txt"
    resource.write_text(str(info), encoding="utf-8")
    # Ship the matching sources and notices even when the EXE is shared alone.
    archive = stage / "source.zip"
    files = [f for f in root.iterdir() if f.is_file() and
             f.suffix in {".py", ".ttf", ".ico", ".md", ".txt", ".spec", ".ps1", ".cs"}]
    for directory in ("docs", "tinypedal", "pyLMUSharedMemory"):
        files.extend(f for f in (root / directory).rglob("*") if f.is_file()
                     and "__pycache__" not in f.parts and f.suffix != ".pyc")
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as z:
        for f in sorted(files):
            z.write(f, f.relative_to(root))
    run("-m", "PyInstaller", "--noconfirm", "--onefile", "--windowed", "--noupx",
        "--name", name, "--icon", str(root / "spider.ico"), "--version-file", str(resource),
        "--add-data", f"{root / 'Roboto.ttf'};.", "--add-data", f"{archive};.",
        "--specpath", str(stage), str(root / "hud.py"))
    exe = root / "dist" / (name + ".exe")
    subprocess.run([str(exe), "--self-check"], check=True, timeout=60)
    print(exe)


os.environ["QT_QPA_PLATFORM"]="offscreen"
run("spider_icon.py")
for test in sorted(root.glob("test_*.py")):
    run(test.name)
if "--onefile" in sys.argv:
    portable()
    sys.exit(0)
run("-m","PyInstaller","--noconfirm","hud.spec")
dest=root/"dist"/"LMU Spider Sense"
subprocess.run([str(dest/"LMU Spider Sense.exe"),"--self-check"],check=True,timeout=30)
for file in ("LICENSE.txt","README.md"):
    shutil.copy2(root/file,dest/file)
shutil.copytree(root/"docs",dest/"docs",dirs_exist_ok=True)
source=dest/"source"
for name in ("docs","pyLMUSharedMemory","tinypedal"):
    shutil.copytree(root/name,source/name,dirs_exist_ok=True,ignore=shutil.ignore_patterns("__pycache__","*.pyc"))
for file in root.iterdir():
    if file.is_file() and file.suffix in (".py",".ttf",".spec",".ico",".md",".txt"):
        shutil.copy2(file,source/file.name)
print(dest)
