# -*- coding: utf-8 -*-
"""
ui/widgets/bubble_widget.py
聊天气泡控件。

正方气泡靠右对齐（翡翠绿、右箭头），反方靠左（珊瑚红、左箭头），
气泡上方显示模型名称与时间戳。
"""

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QPainter, QColor, QPainterPath, QFont
from PyQt5.QtWidgets import QWidget, QVBoxLayout, QLabel

from utils.constants import (
    COLOR_PRO, COLOR_CON, COLOR_TEXT, COLOR_TEXT_DIM, COLOR_BUTTON_TEXT,
)

# 箭头大小
ARROW = 8
# 圆角
RADIUS = 8


class BubbleWidget(QWidget):
    """单条聊天气泡。"""

    def __init__(self, team, model_name, content, timestamp,
                 color_override=None, parent=None):
        """
        :param team: 阵营（pro=右对齐绿色 / con=左对齐红色），
                     其他值表示系统消息（居中灰色）。
        :param model_name: 模型名称（系统消息时为空）
        :param content: 发言内容
        :param timestamp: 时间戳字符串
        :param color_override: 自定义气泡颜色（用于系统消息）
        """
        super().__init__(parent)
        self._team = team
        self._is_system = team not in (COLOR_PRO, COLOR_CON) and \
            team not in ("pro", "con")
        # 判断系统消息：阵营为系统保留色或内容颜色时
        if team not in ("pro", "con") and not self._is_system:
            self._is_system = True
        self._color = QColor(color_override or
                             (COLOR_PRO if team == "pro" else COLOR_CON))
        if self._is_system:
            self._color = QColor(color_override or "#4B5563")
        self._align_right = (team == "pro")

        self._build_ui(model_name, content, timestamp)
        self.setAttribute(Qt.WA_TranslucentBackground)

    def _build_ui(self, model_name, content, timestamp):
        """构建气泡内容。"""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 6, 20, 6)
        layout.setSpacing(2)

        # 头部：模型名称（粗体） + 时间戳（浅色小字）
        if model_name:
            header = QLabel(model_name)
            header.setStyleSheet(
                f"color:{COLOR_BUTTON_TEXT};font-weight:bold;font-size:13px;"
                f"background:transparent;")
            header.setAlignment(Qt.AlignLeft if not self._align_right
                                else Qt.AlignRight)
            layout.addWidget(header)

        ts_label = QLabel(timestamp)
        ts_label.setStyleSheet(
            f"color:rgba(255,255,255,0.85);font-size:11px;"
            f"background:transparent;")
        ts_label.setAlignment(Qt.AlignLeft if not self._align_right
                              else Qt.AlignRight)
        layout.addWidget(ts_label)

        # 内容
        body = QLabel(content)
        body.setWordWrap(True)
        body.setStyleSheet(
            f"color:{COLOR_BUTTON_TEXT};font-size:14px;background:transparent;")
        body.setAlignment(Qt.AlignLeft if not self._align_right
                          else Qt.AlignRight)
        layout.addWidget(body)

        self._max_width = 620

    def paintEvent(self, event):
        """绘制气泡背景（带箭头尾巴）。"""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        rect = self.rect().adjusted(ARROW, 0, -ARROW, 0)

        # 气泡主体圆角矩形
        path = QPainterPath()
        path.addRoundedRect(rect, RADIUS, RADIUS)
        painter.fillPath(path, self._color)

        # 箭头尾巴
        if self._align_right:
            arrow_tip_x = rect.right() + ARROW - 2
            arrow_y = rect.top() + 16
            tri = QPainterPath()
            tri.moveTo(rect.right(), arrow_y)
            tri.lineTo(arrow_tip_x, arrow_y + ARROW)
            tri.lineTo(rect.right() - ARROW, arrow_y + ARROW)
            tri.closeSubpath()
            painter.fillPath(tri, self._color)
        else:
            arrow_tip_x = rect.left() - ARROW + 2
            arrow_y = rect.top() + 16
            tri = QPainterPath()
            tri.moveTo(rect.left(), arrow_y)
            tri.lineTo(arrow_tip_x, arrow_y + ARROW)
            tri.lineTo(rect.left() + ARROW, arrow_y + ARROW)
            tri.closeSubpath()
            painter.fillPath(tri, self._color)
        painter.end()
