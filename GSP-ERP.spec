# -*- mode: python ; coding: utf-8 -*-
# GSP-ERP.spec — spec onefile.
import os
from pathlib import Path
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

ROOT = Path(SPECPATH).resolve().parent
ASSETS_DIR = ROOT / "assets"
ICON_PATH = ASSETS_DIR / "app.ico"

datas = collect_data_files("customtkinter") + collect_data_files("tkinter")
if ICON_PATH.is_file():
    sep = os.pathsep
    datas.append((str(ASSETS_DIR), "assets"))

hiddenimports = (
    collect_submodules("customtkinter")
    + collect_submodules("tkinter")
    + collect_submodules("pyodbc")
    + ["PIL._tkinter_finder", "PIL.Image", "PIL.ImageTk"]
)

a = Analysis(
    ["main.py"],
    pathex=[],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=None,
    noarchive=False,
)
pyz = PYZ(a.pure, a.zipped_data, cipher=None)
exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name="GSP-ERP",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    runtime_tmpdir=None,   # isi "." bila ingin extract ke folder exe
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(ICON_PATH) if ICON_PATH.is_file() else None,
)