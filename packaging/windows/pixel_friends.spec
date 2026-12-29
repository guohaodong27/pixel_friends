# -*- mode: python ; coding: utf-8 -*-
"""像素朋友 Windows 打包：pf.exe（CLI）+ pf-desktop.exe（桌面，无控制台）共享一个 onedir。"""
import os
from PyInstaller.utils.hooks import collect_submodules

HERE = SPECPATH
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
ICO = os.path.join(HERE, "pixel_friends.ico")

a = Analysis(
    [os.path.join(HERE, "entry.py")],
    pathex=[os.path.join(ROOT, "src")],
    binaries=[],
    datas=[],
    hiddenimports=collect_submodules("console_pet"),
    hookspath=[],
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe_cli = EXE(pyz, a.scripts, [], exclude_binaries=True,
              name="pf", console=True, icon=ICO, upx=False)
exe_gui = EXE(pyz, a.scripts, [], exclude_binaries=True,
              name="pf-desktop", console=False, icon=ICO, upx=False)
exe_chat = EXE(pyz, a.scripts, [], exclude_binaries=True,
               name="pf-chat", console=True, icon=ICO, upx=False)
exe_chat_alias = EXE(pyz, a.scripts, [], exclude_binaries=True,
                     name="pf_chat", console=True, icon=ICO, upx=False)
coll = COLLECT(exe_cli, exe_gui, exe_chat, exe_chat_alias, a.binaries, a.datas,
               name="PixelFriends", upx=False)
