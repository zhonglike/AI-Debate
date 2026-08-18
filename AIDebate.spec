# -*- mode: python ; coding: utf-8 -*-
"""
AIDebate.spec
PyInstaller 打包配置：将「AI辩论台」打包为可执行程序。

使用方式：
    pyinstaller AIDebate.spec

打包说明：
  - windowed（无控制台窗口）
  - 附带 recommended_models.json 与 assets/ 资源
  - records/logs/models 由程序在运行时于可执行文件旁自动创建
"""

import os

# 项目根目录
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
    [],
    exclude_binaries=True,
    name="AI辩论台",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon="assets/icons/app.ico",
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="AI辩论台",
)
