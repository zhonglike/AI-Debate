# -*- coding: utf-8 -*-
"""
ui/widgets/avatar_widget.py
头像席位控件。

实现圆形头像框、边框与光晕、空闲/思考/发言状态动画，
以及作为拖拽目标接收模型分配。
"""

from PyQt5.QtCore import Qt, pyqtSignal, QPropertyAnimation, QEasingCurve, QRectF
from PyQt5.QtGui import (
    QColor, QPixmap, QPainter, QPainterPath, QFont, QIcon,
)
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QLabel, QGraphicsDropShadowEffect,
)

from utils.constants import (
    COLOR_PRO, COLOR_CON, COLOR_TEXT, COLOR_TEXT_DIM, COLOR_BG,
)

# 头像直径
AVATAR_SIZE = 80
# 席位直径（含内边距）
WIDGET_SIZE = 100

# 状态定义
STATE_IDLE = "idle"
STATE_THINKING = "thinking"
STATE_SPEAKING = "speaking"


def _make_circle_pixmap(text_or_pixmap, size, bg_color):
    """
    生成圆形头像 pixmap。
    :param text_or_pixmap: 字符串（emoji/文字）或 QPixmap
    :param size: 直径
    :param bg_color: 背景色
    """
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)
    # 圆形背景
    painter.setBrush(QColor(bg_color))
    painter.setPen(Qt.NoPen)
    painter.drawEllipse(0, 0, size, size)
    if isinstance(text_or_pixmap, str):
        # 绘制 emoji 或文字
        painter.setPen(QColor(COLOR_TEXT))
        font = QFont()
        font.setPointSize(int(size * 0.5))
        painter.setFont(font)
        painter.drawText(QRectF(0, 0, size, size),
                         Qt.AlignCenter, text_or_pixmap)
    else:
        # 绘制图片，居中裁剪为圆形
        img = text_or_pixmap
        img = img.scaled(size - 6, size - 6, Qt.KeepAspectRatio,
                         Qt.SmoothTransformation)
        target = QPixmap(size - 6, size - 6)
        target.fill(Qt.transparent)
        p2 = QPainter(target)
        p2.setRenderHint(QPainter.Antialiasing)
        path = QPainterPath()
        path.addEllipse(0, 0, size - 6, size - 6)
        p2.setClipPath(path)
        p2.drawPixmap(0, 0, img)
        p2.end()
        # 贴到主 pixmap 中央
        x = (size - (size - 6)) // 2
        y = (size - (size - 6)) // 2
        painter.drawPixmap(x, y, target)
    painter.end()
    return pixmap


class AvatarWidget(QWidget):
    """
    圆形头像席位。
    通过 set_team / set_model / set_state 控制显示，
    通过拖拽接收模型分配，通过点击/右键触发菜单。
    """

    # 被点击（无模型时请求分配）
    clicked = pyqtSignal()
    # 模型被拖拽放入
    model_dropped = pyqtSignal(str)
    # 卸载请求
    unload_requested = pyqtSignal()
    # 替换请求
    replace_requested = pyqtSignal()
    # 查看信息请求
    info_requested = pyqtSignal()

    def __init__(self, team, slot, parent=None):
        """
        :param team: 阵营（pro/con）
        :param slot: 席位编号（1-3）
        """
        super().__init__(parent)
        self._team = team
        self._slot = slot
        self._team_color = COLOR_PRO if team == "pro" else COLOR_CON
        self._state = STATE_IDLE
        self._model = None  # dict: {path, name, params}

        self.setFixedSize(WIDGET_SIZE, WIDGET_SIZE + 24)
        self.setAcceptDrops(True)

        self._build_ui()
        self._init_glow()
        self._init_animation()
        self.clear_model()

    # ------------------------------------------------------------------
    # UI 构建
    # ------------------------------------------------------------------
    def _build_ui(self):
        """构建控件布局。"""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        layout.setAlignment(Qt.AlignCenter)

        # 头像容器（用于放置光晕效果）
        self._avatar_label = QLabel(self)
        self._avatar_label.setFixedSize(AVATAR_SIZE, AVATAR_SIZE)
        self._avatar_label.setAlignment(Qt.AlignCenter)
        self._avatar_label.setCursor(Qt.PointingHandCursor)
        self._avatar_label.mousePressEvent = self._on_label_press

        # 名称标签
        self._name_label = QLabel(self)
        self._name_label.setAlignment(Qt.AlignCenter)
        self._name_label.setFont(_make_font(12))
        self._name_label.setStyleSheet(f"color:{COLOR_TEXT};"
                                       f"background:transparent;")
        self._name_label.setTextFormat(Qt.PlainText)

        layout.addWidget(self._avatar_label, 0, Qt.AlignCenter)
        layout.addWidget(self._name_label, 0, Qt.AlignCenter)

    def _init_glow(self):
        """初始化光晕（阴影）效果。"""
        self._glow = QGraphicsDropShadowEffect(self._avatar_label)
        self._glow.setBlurRadius(12)
        self._glow.setOffset(0, 0)
        color = QColor(self._team_color)
        color.setAlphaF(0.3)
        self._glow.setColor(color)
        self._avatar_label.setGraphicsEffect(self._glow)

    def _init_animation(self):
        """初始化状态动画（呼吸 / 闪烁）。"""
        self._anim = QPropertyAnimation(self._glow, b"blurRadius", self)
        self._anim.setDuration(2000)
        self._anim.setEasingCurve(QEasingCurve.InOutSine)
        self._anim.finished.connect(self._on_anim_finished)

    # ------------------------------------------------------------------
    # 对外接口
    # ------------------------------------------------------------------
    def set_team(self, team):
        """设置阵营并刷新颜色。"""
        self._team = team
        self._team_color = COLOR_PRO if team == "pro" else COLOR_CON
        color = QColor(self._team_color)
        color.setAlphaF(0.3)
        self._glow.setColor(color)
        if self._model:
            self._render_avatar()

    def set_model(self, model_info):
        """
       设置该席位绑定的模型。
        :param model_info: dict，含 path/name/params/avatar 等
        """
        self._model = model_info
        self._render_avatar()

    def get_model(self):
        """返回绑定的模型信息。"""
        return self._model

    def has_model(self):
        """判断席位是否已绑定模型。"""
        return self._model is not None

    def clear_model(self):
        """清空席位（恢复占位状态）。"""
        self._model = None
        self._avatar_label.setPixmap(
            _make_circle_pixmap("🤖", AVATAR_SIZE, "#DDD4C3"))
        self._name_label.setText(f"{'正' if self._team == 'pro' else '反'}方"
                                 f"{self._slot}号（未分配）")
        self._name_label.setStyleSheet(
            f"color:{COLOR_TEXT_DIM};background:transparent;")
        self.set_state(STATE_IDLE)

    def set_state(self, state):
        """
        设置头像状态。
        :param state: idle / thinking / speaking
        """
        self._state = state
        self._anim.stop()
        base_alpha = 0.3
        base_blur = 12
        if state == STATE_IDLE:
            base_alpha = 0.3
            base_blur = 12
        elif state == STATE_THINKING:
            base_alpha = 0.6
            base_blur = 16
        elif state == STATE_SPEAKING:
            base_alpha = 1.0
            base_blur = 22

        color = QColor(self._team_color)
        color.setAlphaF(base_alpha)
        self._glow.setColor(color)
        self._glow.setBlurRadius(base_blur)

        if state == STATE_IDLE:
            return

        # 启动呼吸 / 闪烁动画
        self._anim_loops = 0
        self._target_blur = base_blur
        if state == STATE_THINKING:
            self._anim.setDuration(2000)
            self._animate_blur(base_blur, base_blur + 6)
        elif state == STATE_SPEAKING:
            self._anim.setDuration(500)
            self._animate_blur(base_blur, base_blur + 10)

    def get_state(self):
        """返回当前状态。"""
        return self._state

    def get_slot(self):
        """返回席位编号。"""
        return self._slot

    def _animate_blur(self, start, end):
        """执行一次模糊半径动画。"""
        self._anim.setStartValue(start)
        self._anim.setEndValue(end)
        self._anim.start()

    def _on_anim_finished(self):
        """动画结束时反向来回，形成呼吸/闪烁效果。"""
        if self._state == STATE_IDLE:
            return
        current = self._anim.endValue()
        new_target = self._target_blur if current != self._target_blur else (
            self._target_blur + (8 if self._state == STATE_SPEAKING else 6))
        self._anim.setStartValue(current)
        self._anim.setEndValue(new_target)
        self._anim.start()

    # ------------------------------------------------------------------
    # 渲染
    # ------------------------------------------------------------------
    def _render_avatar(self):
        """根据模型信息渲染头像。"""
        if not self._model:
            self.clear_model()
            return
        avatar = self._model.get("avatar")
        if avatar:
            pixmap = _make_circle_pixmap(avatar, AVATAR_SIZE, "#DDD4C3")
        else:
            pixmap = _make_circle_pixmap("🤖", AVATAR_SIZE, "#DDD4C3")
        self._avatar_label.setPixmap(pixmap)
        self._name_label.setText(self._model.get("name", "模型"))
        self._name_label.setStyleSheet(
            f"color:{COLOR_TEXT};background:transparent;")

    def _on_label_press(self, event):
        """头像点击处理。"""
        if event.button() == Qt.LeftButton:
            self.clicked.emit()
        event.accept()

    # ------------------------------------------------------------------
    # 右键菜单
    # ------------------------------------------------------------------
    def contextMenuEvent(self, event):
        """右键弹出菜单。"""
        if not self._model:
            return
        from PyQt5.QtWidgets import QMenu
        menu = QMenu(self)
        act_info = menu.addAction("查看模型信息")
        act_replace = menu.addAction("替换模型")
        act_unload = menu.addAction("卸载模型")
        action = menu.exec_(event.globalPos())
        if action == act_unload:
            self.unload_requested.emit()
        elif action == act_replace:
            self.replace_requested.emit()
        elif action == act_info:
            self.info_requested.emit()

    # ------------------------------------------------------------------
    # 拖拽接收
    # ------------------------------------------------------------------
    def dragEnterEvent(self, event):
        """拖拽进入。"""
        if event.mimeData().hasFormat("application/x-model-path"):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self, event):
        """拖拽释放。"""
        data = event.mimeData()
        if data.hasFormat("application/x-model-path"):
            path = bytes(data.data("application/x-model-path")).decode("utf-8")
            self.model_dropped.emit(path)
            event.acceptProposedAction()


def _make_font(size):
    """创建界面字体。"""
    from PyQt5.QtGui import QFont
    from utils.constants import FONT_FAMILIES
    return QFont(FONT_FAMILIES[0], size)
