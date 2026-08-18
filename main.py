# -*- coding: utf-8 -*-
"""
main.py
「AI辩论台」程序入口。

负责初始化 QApplication、安装全局异常钩子、创建主窗口并进入事件循环。
"""

import sys
import os

# 确保项目根目录在导入路径中
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PyQt5.QtWidgets import QApplication
from PyQt5.QtGui import QFont

from utils.constants import WINDOW_WIDTH, WINDOW_HEIGHT, FONT_FAMILIES
from utils.logger import logger, install_excepthook
from ui.main_window import MainWindow


def main():
    """程序主入口。"""
    # 安装全局异常钩子（未处理异常弹出友好对话框并记录日志）
    install_excepthook()
    logger.info("程序启动")

    app = QApplication(sys.argv)
    app.setApplicationName("AI辩论台")

    # 设置全局字体（含回退）
    font = QFont(FONT_FAMILIES[0], 14)
    app.setFont(font)

    # 高 DPI 支持
    try:
        app.setAttribute(QApplication.AA_EnableHighDpiScaling, True)
    except Exception:
        pass

    window = MainWindow()
    window.show()
    logger.info("主窗口已显示")

    exit_code = app.exec_()
    logger.info(f"程序退出，退出码 {exit_code}")
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
