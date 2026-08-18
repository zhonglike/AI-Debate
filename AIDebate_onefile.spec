# -*- mode: python ; coding: utf-8 -*-
"""
AIDebate_onefile.spec
PyInstaller 单文件打包配置：生成单个「AI辩论台.exe」。
"""

import os

project_root = os.path.abspath(os.getcwd())

a = Analysis(
    ["main.py"],
    pathex=[project_root],
    binaries=[],
    datas=[
        ("recommended_models.json", "."),
        ("assets", "assets"),
    ],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="AI辩论台",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon="assets/icons/app.ico",
)
