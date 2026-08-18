# -*- coding: utf-8 -*-
"""
utils/logger.py
日志工具模块：提供全局日志记录功能，支持控制台输出与按日期写入日志文件。
"""

import os
import sys
import traceback
import datetime

from utils.constants import LOGS_DIR


class Logger:
    """简单日志器，将日志写入 logs 目录下的 error_YYYY-MM-DD.log 文件。"""

    _instance = None

    def __new__(cls):
        """单例模式，保证全局共用同一个日志器。"""
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        """初始化日志文件句柄（懒加载）。"""
        if self._initialized:
            return
        self._initialized = True
        self._file = None

    def _ensure_file(self):
        """确保日志文件已打开（按当天日期命名）。"""
        if self._file is None:
            date_str = datetime.date.today().strftime("%Y-%m-%d")
            path = os.path.join(LOGS_DIR, f"error_{date_str}.log")
            try:
                self._file = open(path, "a", encoding="utf-8")
            except OSError:
                self._file = None

    def write(self, level, message):
        """写入一条日志记录。"""
        timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        line = f"[{timestamp}] [{level}] {message}"
        # 同时输出到控制台
        try:
            print(line)
        except Exception:
            pass
        self._ensure_file()
        if self._file:
            try:
                self._file.write(line + "\n")
                self._file.flush()
            except Exception:
                pass

    def error(self, message):
        """记录错误级别日志。"""
        self.write("ERROR", message)

    def warning(self, message):
        """记录警告级别日志。"""
        self.write("WARN", message)

    def info(self, message):
        """记录信息级别日志。"""
        self.write("INFO", message)

    def exception(self, exc, message=""):
        """记录异常及其堆栈信息。"""
        stack = "".join(traceback.format_exception(
            type(exc), exc, exc.__traceback__))
        self.write("EXCEPTION", f"{message} {stack}")

    def close(self):
        """关闭日志文件。"""
        if self._file:
            try:
                self._file.close()
            except Exception:
                pass
            self._file = None


# 模块级单例实例
logger = Logger()


def install_excepthook():
    """
    安装全局异常钩子，捕获所有未处理异常。
    弹出友好错误对话框（若在GUI环境），并记录到日志文件。
    """
    def handler(exc_type, exc_value, exc_tb):
        # 忽略 KeyboardInterrupt
        if issubclass(exc_type, KeyboardInterrupt):
            sys.__excepthook__(exc_type, exc_value, exc_tb)
            return
        logger.exception(exc_value, "未处理异常")
        try:
            from PyQt5.QtWidgets import QApplication, QMessageBox
            app = QApplication.instance()
            if app is not None:
                QMessageBox.critical(
                    None,
                    "程序错误",
                    f"发生未处理的错误：\n{exc_value}\n\n详细信息已记录到日志文件。"
                )
        except Exception:
            pass

    sys.excepthook = handler
