# -*- coding: utf-8 -*-
"""
utils/window_effects.py
Windows 窗口特效：启用原生亚克力毛玻璃背景（Windows 11 22H2+）。

通过 DWM API 开启系统级亚克力（ACRYLIC）或模糊（BLUR）效果，
使窗口半透明区域能模糊显示桌面背景，实现「毛玻璃」质感。
在不支持的系统上优雅降级（返回 False，不改变现有样式）。
"""

import sys


def _is_windows():
    """判断是否运行在 Windows 平台。"""
    return sys.platform == "win32"


def enable_windows_acrylic(hwnd):
    """
    为指定窗口句柄启用 Windows 亚克力毛玻璃背景。
    :param hwnd: 窗口句柄（int，来自 winId()）
    :return: 是否成功启用
    """
    if not _is_windows():
        return False
    try:
        import ctypes

        hwnd_ptr = ctypes.c_void_p(int(hwnd))

        # ---- 方案一：Windows 11 22H2+ 原生亚克力（优先）----
        # DWMWA_SYSTEMBACKDROP_TYPE = 38
        # DWMSBT_MAINWINDOW = 1 (Mica), DWMSBT_TRANSIENTWINDOW = 2,
        # DWMSBT_ACRYLIC = 3
        backdrop = ctypes.c_int(3)  # DWMSBT_ACRYLIC
        ok = ctypes.windll.dwmapi.DwmSetWindowAttribute(
            hwnd_ptr, 38, ctypes.byref(backdrop),
            ctypes.sizeof(backdrop)) == 0
        if ok:
            return True

        # ---- 方案二：Windows 10 / 旧版，模糊背景 ----
        class DWM_BLURBEHIND(ctypes.Structure):
            _fields_ = [
                ("dwFlags", ctypes.c_int),
                ("fEnable", ctypes.c_bool),
                ("hRgnBlur", ctypes.c_void_p),
                ("fTransitionOnMaximized", ctypes.c_bool),
            ]

        # DWM_BB_ENABLE = 0x1
        bb = DWM_BLURBEHIND()
        bb.dwFlags = 0x1
        bb.fEnable = True
        bb.hRgnBlur = None
        ret = ctypes.windll.dwmapi.DwmEnableBlurBehindWindow(
            hwnd_ptr, ctypes.byref(bb)) == 0
        return ret
    except Exception:
        return False


def enable_windows_mica(hwnd):
    """
    为窗口启用 Mica 背景（可选）。返回是否成功。
    """
    if not _is_windows():
        return False
    try:
        import ctypes
        backdrop = ctypes.c_int(2)  # DWMSBT_MAINWINDOW
        return ctypes.windll.dwmapi.DwmSetWindowAttribute(
            ctypes.c_void_p(int(hwnd)), 38, ctypes.byref(backdrop),
            ctypes.sizeof(backdrop)) == 0
    except Exception:
        return False
