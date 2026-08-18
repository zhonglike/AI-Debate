# -*- coding: utf-8 -*-
"""
ui/widgets/toast.py
Toast 通知控件。

右上角弹出的轻量提示，3 秒后自动淡出消失。
"""

from PyQt5.QtCore import Qt, QPropertyAnimation, QEasingCurve, QTimer, QPoint
from PyQt5.QtWidgets import QWidget, QLabel, QHBoxLayout, QApplication

from utils.constants import COLOR_PRIMARY, COLOR_BG, COLOR_TEXT


class Toast(QWidget):
    """单条 Toast 提示。"""

    def __init__(self, text, parent=None, color=COLOR_PRIMARY):
        """初始化 Toast 提示。"""
        super().__init__(parent)
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Tool |
                            Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground)

        self._container = QLabel(text, self)
        self._container.setStyleSheet(
            f"background:{COLOR_BG};color:{COLOR_TEXT};"
            f"border:1px solid {color};border-radius:8px;"
            f"padding:10px 18px;font-size:13px;")
        self.adjustSize()

        # 淡入动画
        self._fade = QPropertyAnimation(self, b"windowOpacity", self)
        self._fade.setDuration(250)
        self._fade.setStartValue(0)
        self._fade.setEndValue(1)
        self._fade.setEasingCurve(QEasingCurve.OutCubic)
        self._fade.start()

        # 3 秒后淡出
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._fade_out)
        self._timer.start(3000)

    def _fade_out(self):
        """淡出并关闭。"""
        self._fade = QPropertyAnimation(self, b"windowOpacity", self)
        self._fade.setDuration(300)
        self._fade.setStartValue(self.windowOpacity())
        self._fade.setEndValue(0)
        self._fade.finished.connect(self.close)
        self._fade.start()

    def position_top_right(self):
        """将 Toast 定位到屏幕右上角。"""
        screen = QApplication.primaryScreen().availableGeometry()
        self.adjustSize()
        self.move(screen.right() - self.width() - 20,
                  screen.top() + 20)


class ToastManager:
    """管理多个 Toast 的显示。"""

    def show(self, parent, text, color=COLOR_PRIMARY):
        """
        显示一条 Toast。
        :param parent: 父窗口（用于定位）
        :param text: 提示文本
        :param color: 边框强调色
        """
        toast = Toast(text, parent, color)
        toast.position_top_right()
        toast.show()
        return toast
