"""Run checks in the current environment, then create a Windows folder build."""
import os
from pathlib import Path
import subprocess
import sys
import shutil

root=Path(__file__).resolve().parent
os.chdir(root)
def run(*args):
    subprocess.run([sys.executable, *args], check=True)

os.environ["QT_QPA_PLATFORM"]="offscreen"
run("spider_icon.py")
for test in sorted(root.glob("test_*.py")):
    run(test.name)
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
