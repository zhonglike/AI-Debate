# -*- coding: utf-8 -*-
"""
ui/main_window.py
主窗口：负责整体布局与用户交互。

包含顶部控制栏、中部玻璃会议桌（席位）、底部对话流，
以及模型加载、辩论流程、评判结果等完整交互逻辑。
"""

import os
import gc
import datetime

from PyQt5.QtCore import Qt, QTimer, QPropertyAnimation, QEasingCurve, pyqtSignal
from PyQt5.QtGui import QColor, QFont, QPalette
from PyQt5.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QFrame, QScrollArea, QGridLayout, QFileDialog, QMessageBox,
    QApplication, QMenu,
)

from utils.constants import (
    WINDOW_WIDTH, WINDOW_HEIGHT, MIN_WIDTH, MIN_HEIGHT, WINDOW_TITLE,
    COLOR_BG, COLOR_PRIMARY, COLOR_PRO, COLOR_CON, COLOR_INPUT_BG,
    COLOR_BOTTOM_BG, COLOR_DIVIDER, COLOR_TEXT, COLOR_TEXT_DIM,
    TOP_BAR_HEIGHT, MAX_BUBBLES, DEFAULT_MAX_ROUNDS, TEAM_PRO, TEAM_CON,
    SPEECH_TIMEOUT, SETTINGS_FILE, VERSION, GITHUB_REPO,
)
from utils.logger import logger
from utils import file_utils
from core.model_manager import ModelManager, is_llama_available
from core.debate_engine import DebateEngine

from ui.widgets.avatar_widget import AvatarWidget
from ui.widgets.bubble_widget import BubbleWidget
from ui.widgets.toast import ToastManager
from ui.model_library import ModelLibrarySidebar, DownloadCenterDialog
from ui.settings_dialog import SettingsDialog
from ui.judge_dialog import JudgeDialog
from utils.updater import UpdateCheckWorker


class LoadingOverlay(QLabel):
    """
    右下角旋转加载动画，用于模型加载/推理提示。
    """

    def __init__(self, parent=None):
        """初始化加载动画。"""
        super().__init__(parent)
        self._angle = 0
        self.setText("")
        self.setFixedSize(200, 40)
        self.setStyleSheet(
            f"color:{COLOR_TEXT};font-size:13px;"
            f"background:rgba(246,241,231,0.92);border-radius:8px;"
            f"padding:8px 12px;")
        self.hide()
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._rotate)
        self._timer.start(50)

    def _rotate(self):
        """旋转动画帧。"""
        if not self.isVisible():
            return
        self._angle = (self._angle + 15) % 360
        spin = "◜◠◝◞◡◟"
        idx = (self._angle // 60) % len(spin)
        self.setText(f" {spin[idx]} 正在加载模型...")

    def show_loading(self, text="正在加载模型..."):
        """显示加载动画。"""
        self._base_text = text
        self.setText(text)
        self.show()
        self.raise_()

    def hide_loading(self):
        """隐藏加载动画。"""
        self.hide()


class MainWindow(QMainWindow):
    """AI辩论台主窗口。"""

    def __init__(self):
        """初始化主窗口。"""
        super().__init__()
        self.setWindowTitle(WINDOW_TITLE)
        self.resize(WINDOW_WIDTH, WINDOW_HEIGHT)
        self.setMinimumSize(MIN_WIDTH, MIN_HEIGHT)

        # 核心对象
        self._manager = ModelManager.instance()
        self._engine = DebateEngine(self._manager, self)
        self._toast = ToastManager()

        # 席位映射：team -> {slot: AvatarWidget}
        self._seats = {TEAM_PRO: {}, TEAM_CON: {}}
        # 模型路径 -> (team, slot) 反查
        self._path_to_seat = {}

        # 状态
        self._in_debate = False
        self._last_result = None
        self._last_record = None

        # 毛玻璃效果：支持则启用，否则降级为纯色背景
        self._glass_enabled = False

        # 侧边栏是否展开
        self._sidebar_visible = False
        # 待自动加载后分配的席位 (team, slot, path)
        self._pending_assignment = None

        self._build_ui()
        self._connect_signals()
        self._install_shortcuts()
        self._check_autosave()

    # ==================================================================
    # 界面构建
    # ==================================================================
    def _build_ui(self):
        """构建主窗口界面。"""
        central = QWidget()
        self.setCentralWidget(central)
        outer = QVBoxLayout(central)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        self._build_top_bar(outer)
        self._build_middle(outer, 7)
        self._build_bottom(outer, 3)

        # 模型库侧边栏（覆盖在主界面右侧）
        self._sidebar = ModelLibrarySidebar(self._manager, self)
        self._sidebar.setVisible(False)
        self._sidebar.raise_()

        # 加载动画
        self._loading = LoadingOverlay(self)
        self._loading.hide()

    def _build_top_bar(self, outer):
        """构建顶部控制栏。"""
        bar = QWidget()
        bar.setFixedHeight(TOP_BAR_HEIGHT)
        bar.setStyleSheet(f"background:{COLOR_BG};")
        self._top_bar = bar
        lay = QHBoxLayout(bar)
        lay.setContentsMargins(24, 12, 24, 12)
        lay.setSpacing(16)
        lay.setAlignment(Qt.AlignCenter)

        # 话题输入框
        self._topic_edit = QLineEdit()
        self._topic_edit.setPlaceholderText("请输入今日辩论话题...")
        self._topic_edit.setFixedWidth(500)
        self._topic_edit.setStyleSheet(
            f"QLineEdit {{ background:{COLOR_INPUT_BG}; color:{COLOR_TEXT};"
            f" border:none; border-radius:20px; padding:10px 18px;"
            f" font-size:14px; }}"
            f"QLineEdit:focus {{ border:2px solid {COLOR_PRIMARY}; }}")
        self._topic_edit.textChanged.connect(self._update_start_button)
        lay.addWidget(self._topic_edit)

        # 开始辩论按钮（圆形）
        self._start_btn = QPushButton("▶")
        self._start_btn.setFixedSize(50, 50)
        self._start_btn.setCursor(Qt.PointingHandCursor)
        self._start_btn.setStyleSheet(
            f"QPushButton {{ background:{COLOR_PRIMARY}; color:white;"
            f" border:none; border-radius:25px; font-size:20px; }}"
            f"QPushButton:hover {{ background:#BC8769; }}"
            f"QPushButton:disabled {{ background:#D9CFBC; color:{COLOR_TEXT_DIM}; }}")
        self._start_btn.clicked.connect(self._toggle_start)
        lay.addWidget(self._start_btn)

        # 齿轮设置按钮
        settings_btn = QPushButton("⚙️")
        settings_btn.setFixedSize(40, 40)
        settings_btn.setCursor(Qt.PointingHandCursor)
        settings_btn.setToolTip("设置")
        settings_btn.setStyleSheet(
            f"QPushButton {{ background:{COLOR_INPUT_BG}; color:{COLOR_TEXT};"
            f" border:none; border-radius:20px; font-size:18px; }}"
            f"QPushButton:hover {{ background:#D9CFBC; }}")
        settings_btn.clicked.connect(self._open_settings)
        lay.addWidget(settings_btn)

        # 模型库按钮
        lib_btn = QPushButton("📦")
        lib_btn.setFixedSize(40, 40)
        lib_btn.setCursor(Qt.PointingHandCursor)
        lib_btn.setToolTip("模型库")
        lib_btn.setStyleSheet(
            f"QPushButton {{ background:{COLOR_INPUT_BG}; color:{COLOR_TEXT};"
            f" border:none; border-radius:20px; font-size:18px; }}"
            f"QPushButton:hover {{ background:#D9CFBC; }}")
        lib_btn.clicked.connect(self._toggle_sidebar)
        lay.addWidget(lib_btn)

        # 轮次显示（辩论中显示）
        self._round_label = QLabel("")
        self._round_label.setStyleSheet(
            f"color:{COLOR_TEXT};background:rgba(62,55,47,0.08);"
            f"border-radius:10px;padding:4px 14px;font-size:14px;")
        lay.addWidget(self._round_label)

        outer.addWidget(bar)

    def _build_middle(self, outer, stretch):
        """构建中部玻璃会议桌与席位。"""
        table = QFrame()
        table.setObjectName("glassTable")
        table.setStyleSheet(
            f"QFrame#glassTable {{ background:rgba(255,255,255,0.55);"
            f" border:none; border-radius:16px; margin:10px; }}")
        self._table = table
        lay = QVBoxLayout(table)
        lay.setContentsMargins(20, 16, 20, 16)
        lay.setSpacing(4)

        # 轮次标签（悬浮在分割线上方）
        self._round_center_label = QLabel("")
        self._round_center_label.setAlignment(Qt.AlignCenter)
        self._round_center_label.setStyleSheet(
            f"color:{COLOR_TEXT};background:rgba(62,55,47,0.08);"
            f"border-radius:10px;padding:4px 18px;font-size:15px;")
        lay.addWidget(self._round_center_label, alignment=Qt.AlignHCenter)

        # 结果横幅（评判后显示）
        self._banner = QLabel("")
        self._banner.setAlignment(Qt.AlignCenter)
        self._banner.setWordWrap(True)
        self._banner.setStyleSheet(
            f"color:{COLOR_TEXT};font-size:24px;font-weight:bold;"
            f"background:transparent;")
        self._banner.hide()
        lay.addWidget(self._banner)

        # 席位网格：3行，每行 [反方 | 分割 | 正方]
        grid = QWidget()
        grid_layout = QGridLayout(grid)
        grid_layout.setContentsMargins(0, 0, 0, 0)
        grid_layout.setHorizontalSpacing(60)
        grid_layout.setVerticalSpacing(16)
        grid_layout.setColumnStretch(0, 1)
        grid_layout.setColumnStretch(1, 0)
        grid_layout.setColumnStretch(2, 1)

        # 垂直发光分割线
        self._divider = QFrame()
        self._divider.setFixedWidth(2)
        self._divider.setStyleSheet(
            f"background:rgba(169,116,88,0.5);border:none;")
        grid_layout.addWidget(self._divider, 0, 1, 3, 1, Qt.AlignCenter)

        for slot in (1, 2, 3):
            # 反方（左）
            con_avatar = AvatarWidget("con", slot)
            self._seats[TEAM_CON][slot] = con_avatar
            grid_layout.addWidget(con_avatar, slot - 1, 0, Qt.AlignHCenter)

            # 正方（右）
            pro_avatar = AvatarWidget("pro", slot)
            self._seats[TEAM_PRO][slot] = pro_avatar
            grid_layout.addWidget(pro_avatar, slot - 1, 2, Qt.AlignHCenter)

        lay.addWidget(grid, 1)
        outer.addWidget(table, stretch)

    def _build_bottom(self, outer, stretch):
        """构建底部对话流展示区。"""
        bottom = QWidget()
        bottom.setStyleSheet(f"background:{COLOR_BOTTOM_BG};")
        self._bottom = bottom
        lay = QVBoxLayout(bottom)
        lay.setContentsMargins(16, 8, 16, 8)
        lay.setSpacing(6)

        # 顶部分隔线
        divider = QFrame()
        divider.setFixedHeight(1)
        divider.setStyleSheet(f"background:{COLOR_DIVIDER};")
        lay.addWidget(divider)

        # 头部行：标题 + token统计
        head = QHBoxLayout()
        title = QLabel("💬 对话流")
        title.setStyleSheet(f"color:{COLOR_TEXT};font-size:13px;font-weight:bold;")
        head.addWidget(title)
        head.addStretch(1)
        self._token_label = QLabel("总Token: 0 · 本轮: 0 · 速度: 0/s")
        self._token_label.setStyleSheet(
            f"color:{COLOR_TEXT_DIM};font-size:12px;")
        head.addWidget(self._token_label)
        lay.addLayout(head)

        # 滚动对话区
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet(
            f"QScrollArea {{ background:transparent; border:none; }}"
            f"QScrollBar:vertical {{ background:{COLOR_BOTTOM_BG}; width:10px;"
            f" border:none; }}"
            f"QScrollBar::handle:vertical {{ background:#C9BFA9;"
            f" border-radius:5px; }}")
        self._dialogue_container = QWidget()
        self._dialogue_container.setStyleSheet("background:transparent;")
        self._dialogue_layout = QVBoxLayout(self._dialogue_container)
        self._dialogue_layout.setContentsMargins(8, 4, 8, 4)
        self._dialogue_layout.setSpacing(4)
        self._dialogue_layout.addStretch(1)
        scroll.setWidget(self._dialogue_container)
        lay.addWidget(scroll, 1)

        outer.addWidget(bottom, stretch)

    # ==================================================================
    # 信号连接
    # ==================================================================
    def _connect_signals(self):
        """连接核心信号。"""
        # 模型管理
        self._manager.model_loaded.connect(self._on_model_loaded)
        self._manager.model_load_failed.connect(self._on_model_load_failed)

        # 席位交互
        for team in (TEAM_PRO, TEAM_CON):
            for slot, avatar in self._seats[team].items():
                avatar.clicked.connect(
                    lambda t=team, s=slot: self._on_seat_clicked(t, s))
                avatar.model_dropped.connect(
                    lambda path, t=team, s=slot:
                    self._on_model_assigned(t, s, path))
                avatar.unload_requested.connect(
                    lambda t=team, s=slot: self._unload_seat_model(t, s))
                avatar.replace_requested.connect(
                    lambda t=team, s=slot: self._replace_seat_model(t, s))
                avatar.info_requested.connect(
                    lambda t=team, s=slot: self._show_seat_info(t, s))

        # 侧边栏
        self._sidebar.add_model_requested.connect(self._add_model_from_file)
        self._sidebar.download_requested.connect(self._open_download_center)
        self._sidebar.model_clicked.connect(self._on_library_model_clicked)
        self._sidebar.unload_requested.connect(self._manager.unload_model)

        # 辩论引擎
        self._engine.dialogue_emitted.connect(self._on_dialogue)
        self._engine.system_message.connect(self._on_system_message)
        self._engine.round_changed.connect(self._on_round_changed)
        self._engine.model_thinking.connect(self._on_model_thinking)
        self._engine.model_speaking.connect(self._on_model_speaking)
        self._engine.model_done.connect(self._on_model_done)
        self._engine.token_stats.connect(self._on_token_stats)
        self._engine.debate_finished.connect(self._on_debate_finished)
        self._engine.confirm_remove_requested.connect(
            self._on_confirm_remove)

    def _install_shortcuts(self):
        """安装键盘快捷键。"""
        from PyQt5.QtWidgets import QShortcut
        from PyQt5.QtGui import QKeySequence

        QShortcut(QKeySequence("Ctrl+N"), self, activated=self._new_debate)
        QShortcut(QKeySequence("Ctrl+S"), self, activated=self._save_record)
        QShortcut(QKeySequence("Ctrl+E"), self, activated=self._end_debate)
        QShortcut(QKeySequence("Space"), self, activated=self._toggle_pause)
        QShortcut(QKeySequence("Esc"), self, activated=self._close_dialog)

    # ==================================================================
    # 话题与开始按钮
    # ==================================================================
    def _update_start_button(self):
        """根据话题与席位分配更新开始按钮状态。"""
        has_topic = bool(self._topic_edit.text().strip())
        ready = has_topic and self._has_both_sides()
        self._start_btn.setEnabled(ready)
        if not has_topic:
            self._start_btn.setToolTip("请先输入话题")
        elif not self._has_both_sides():
            self._start_btn.setToolTip("每方至少分配1个模型")
        else:
            self._start_btn.setToolTip("开始辩论")

    def _has_both_sides(self):
        """判断双方是否都至少有一个已分配模型。"""
        return (self._count_assigned(TEAM_PRO) >= 1 and
                self._count_assigned(TEAM_CON) >= 1)

    def _count_assigned(self, team):
        """统计某方已分配模型的席位数量。"""
        return sum(1 for s in self._seats[team].values()
                   if s.has_model())

    def _toggle_start(self):
        """开始/结束辩论。"""
        if self._in_debate:
            self._end_debate()
            return
        topic = self._topic_edit.text().strip()
        if not topic:
            self._toast.show(self, "请先输入话题")
            return
        if not self._has_both_sides():
            self._toast.show(self, "每方至少分配1个模型")
            return
        self._start_debate(topic)

    def _start_debate(self, topic):
        """启动辩论。"""
        if not is_llama_available():
            QMessageBox.warning(
                self, "无法开始",
                "llama-cpp-python 未安装，无法进行模型推理。\n"
                "请运行：pip install llama-cpp-python")
            return
        # 收集双方成员
        pro_team = self._collect_team(TEAM_PRO)
        con_team = self._collect_team(TEAM_CON)
        if not pro_team or not con_team:
            return

        # 读取最大轮次设置
        settings = file_utils.load_json(SETTINGS_FILE, {})
        max_rounds = int(settings.get("max_rounds", DEFAULT_MAX_ROUNDS))

        self._clear_dialogue()
        self._hide_result_banner()
        self._in_debate = True
        self._round_label.setText("辩论中")
        self._start_btn.setText("■")
        self._start_btn.setToolTip("结束辩论")
        self._start_btn.setStyleSheet(
            f"QPushButton {{ background:#C67A62; color:white;"
            f" border:none; border-radius:25px; font-size:20px; }}"
            f"QPushButton:hover {{ background:#D48B72; }}")
        self._topic_edit.setEnabled(False)

        self._engine.start(topic, pro_team, con_team, max_rounds)

    def _collect_team(self, team):
        """收集某方已分配席位的模型信息。"""
        members = []
        for slot in sorted(self._seats[team]):
            avatar = self._seats[team][slot]
            info = avatar.get_model()
            if info:
                members.append({
                    "path": info["path"],
                    "name": info["name"],
                    "slot": slot,
                    "params": info.get("params", "未知"),
                    "active": True,
                })
        return members

    def _end_debate(self):
        """结束辩论。"""
        if self._in_debate:
            self._engine.request_stop()
        self._reset_controls()

    def _toggle_pause(self):
        """暂停/继续辩论。"""
        if not self._in_debate:
            return
        if self._engine.is_paused():
            self._engine.resume()
            self._toast.show(self, "辩论继续")
        else:
            self._engine.pause()
            self._toast.show(self, "辩论已暂停")

    def _new_debate(self):
        """开始新辩论（清空数据，保留模型）。"""
        if self._in_debate:
            self._engine.request_stop()
        self._reset_controls()
        self._clear_dialogue()
        self._hide_result_banner()
        self._topic_edit.clear()
        self._topic_edit.setEnabled(True)
        # 清空席位
        for team in (TEAM_PRO, TEAM_CON):
            for avatar in self._seats[team].values():
                avatar.clear_model()
        self._path_to_seat.clear()
        self._last_result = None
        self._last_record = None
        self._update_start_button()
        self._toast.show(self, "已开始新辩论")

    def _reset_controls(self):
        """复位控制按钮。"""
        self._in_debate = False
        self._round_label.setText("")
        self._start_btn.setText("▶")
        self._start_btn.setStyleSheet(
            f"QPushButton {{ background:{COLOR_PRIMARY}; color:white;"
            f" border:none; border-radius:25px; font-size:20px; }}"
            f"QPushButton:hover {{ background:#BC8769; }}"
            f"QPushButton:disabled {{ background:#D9CFBC; "
            f"color:{COLOR_TEXT_DIM}; }}")
        self._topic_edit.setEnabled(True)
        self._update_start_button()

    # ==================================================================
    # 模型分配与席位管理
    # ==================================================================
    def _on_seat_clicked(self, team, slot):
        """点击席位：分配模型（无模型时弹出模型选择）。"""
        avatar = self._seats[team][slot]
        if avatar.has_model():
            return
        self._prompt_assign(team, slot)

    def _on_library_model_clicked(self, path):
        """模型库卡片被点击：提示选择席位。
        已加载模型直接分配；ai 文件夹中未加载的模型自动加载后再分配。
        """
        if self._in_debate:
            self._toast.show(self, "辩论进行中，无法分配")
            return
        info = self._manager.get_model(path)
        if info is None:
            # 可能是 ai 文件夹中未加载的可用模型
            available = self._manager.scan_models_dir()
            if not any(a["path"] == path for a in available):
                self._toast.show(self, "模型未加载或已卸载")
                return
        # 弹出选择席位
        menu = QMenu(self)
        for team in (TEAM_PRO, TEAM_CON):
            for slot in sorted(self._seats[team]):
                avatar = self._seats[team][slot]
                label = f"{'正方' if team==TEAM_PRO else '反方'}{slot}号"
                if avatar.has_model():
                    label += f"（{avatar.get_model()['name']}）"
                act = menu.addAction(f"分配到 {label}")
                act._team = team
                act._slot = slot
        action = menu.exec_(self._sidebar.mapToGlobal(
            self._sidebar.rect().topRight()))
        if action:
            self._on_model_assigned(action._team, action._slot, path)

    def _prompt_assign(self, team, slot):
        """弹出模型分配选择（含已加载与 ai 文件夹自动识别的可用模型）。"""
        models = self._manager.get_all_models()
        available = self._manager.scan_models_dir()
        if not models and not available:
            QMessageBox.information(
                self, "提示",
                "尚未加载任何模型。\n点击右上角「📦 模型库」添加或下载模型。")
            return
        menu = QMenu(self)
        # 已加载模型
        for info in models:
            act = menu.addAction(f"✅ {info['name']}（{info.get('params','未知')}）")
            act._path = info["path"]
        if available:
            if models:
                menu.addSeparator()
            for a in available:
                act = menu.addAction(
                    f"📁 {a['name']}（{a.get('params','未知')}·"
                    f"{a.get('size_mb',0)}MB）")
                act._path = a["path"]
        action = menu.exec_(self._seats[team][slot].mapToGlobal(
            self._seats[team][slot].rect().center()))
        if action:
            self._on_model_assigned(team, slot, action._path)

    def _on_model_assigned(self, team, slot, path):
        """将模型分配到指定席位。
        若模型未加载（位于 ai 文件夹），则自动加载后再分配。
        """
        if self._in_debate:
            self._toast.show(self, "辩论进行中，无法修改席位")
            return
        avatar = self._seats[team][slot]
        info = self._manager.get_model(path)
        if info is not None:
            # 已加载，直接分配
            self._do_assign(team, slot, path)
            return
        # 未加载：检查是否在 ai 文件夹可用模型中，自动加载
        available = self._manager.scan_models_dir()
        matched = next((a for a in available if a["path"] == path), None)
        if matched is None:
            self._toast.show(self, "模型未加载或已卸载")
            return
        # 记录待分配席位，后台加载后自动分配
        self._pending_assignment = (team, slot, path)
        self._toast.show(self, f"正在加载模型「{matched['name']}」...")
        self._loading.show_loading(f"正在加载模型 {matched['name']}...")
        self._manager.load_model(path)

    def _do_assign(self, team, slot, path):
        """执行席位分配（模型已加载）。"""
        avatar = self._seats[team][slot]
        info = self._manager.get_model(path)
        if info is None:
            return
        # 若席位已有模型，确认替换
        if avatar.has_model():
            old = avatar.get_model()
            ret = QMessageBox.question(
                self, "替换模型",
                f"该席位已有模型「{old['name']}」，是否替换为「{info['name']}」？")
            if ret != QMessageBox.Yes:
                return
            # 解除旧映射
            if old["path"] in self._path_to_seat:
                del self._path_to_seat[old["path"]]

        avatar.set_model(info)
        # 记录映射
        self._path_to_seat[path] = (team, slot)
        self._manager.set_slot_label(
            path, f"{'正方' if team==TEAM_PRO else '反方'}{slot}号")
        self._update_start_button()
        self._toast.show(self, f"已分配 {info['name']} 到"
                              f"{'正方' if team==TEAM_PRO else '反方'}{slot}号")

    def _unload_seat_model(self, team, slot):
        """卸载某席位的模型。"""
        avatar = self._seats[team][slot]
        if not avatar.has_model():
            return
        path = avatar.get_model()["path"]
        self._manager.unload_model(path)
        avatar.clear_model()
        if path in self._path_to_seat:
            del self._path_to_seat[path]
        self._update_start_button()

    def _replace_seat_model(self, team, slot):
        """替换某席位的模型。"""
        self._unload_seat_model(team, slot)
        self._prompt_assign(team, slot)

    def _show_seat_info(self, team, slot):
        """查看某席位模型信息。"""
        avatar = self._seats[team][slot]
        info = avatar.get_model()
        if not info:
            return
        path = info["path"]
        model = self._manager.get_model(path)
        load_time = model.get("load_time", 0) if model else 0
        QMessageBox.information(
            self, "模型信息",
            f"模型名称：{info.get('name', '')}\n"
            f"路径：{info.get('path', '')}\n"
            f"参数量：{info.get('params', '未知')}\n"
            f"上下文长度：{info.get('context_length', '未知')}\n"
            f"加载耗时：{load_time:.1f} 秒" if isinstance(load_time, (int, float))
            else "加载耗时：未知")

    # ==================================================================
    # 模型加载处理
    # ==================================================================
    def _add_model_from_file(self):
        """从文件对话框加载模型。"""
        if self._in_debate:
            self._toast.show(self, "辩论进行中，无法加载模型")
            return
        path, _ = QFileDialog.getOpenFileName(
            self, "选择模型文件", "",
            "模型文件 (*.gguf *.onnx *.bin);;所有文件 (*)")
        if not path:
            return
        self._manager.load_model(path)
        self._loading.show_loading()

    def _on_model_loaded(self, info):
        """模型加载成功。"""
        self._loading.hide_loading()
        self._toast.show(self, f"模型「{info['name']}」加载成功")
        self._sidebar.refresh()
        # 若存在待自动分配的席位，加载成功后自动分配
        if self._pending_assignment is not None:
            team, slot, path = self._pending_assignment
            self._pending_assignment = None
            if path == info["path"]:
                self._do_assign(team, slot, path)

    def _on_model_load_failed(self, path, error):
        """模型加载失败。"""
        self._loading.hide_loading()
        logger.error(f"模型加载失败: {path} - {error}")
        # 清空待自动分配席位
        if self._pending_assignment is not None and \
                self._pending_assignment[2] == path:
            self._pending_assignment = None
        msg = f"无法加载该模型：{error}"
        ret = QMessageBox.critical(
            self, "加载失败",
            msg + "\n请确认文件完整或从推荐列表重新下载。",
            QMessageBox.Retry | QMessageBox.Cancel)
        if ret == QMessageBox.Retry:
            self._manager.load_model(path)

    # ==================================================================
    # 辩论回调
    # ==================================================================
    def _on_dialogue(self, dialogue):
        """新发言回调：添加到对话流。"""
        team = dialogue["team"]
        color = COLOR_PRO if team == TEAM_PRO else COLOR_CON
        bubble = BubbleWidget(
            team, dialogue["model_name"], dialogue["content"],
            dialogue["timestamp"], color)
        self._dialogue_layout.insertWidget(
            self._dialogue_layout.count() - 1, bubble)
        self._prune_dialogue()

    def _on_system_message(self, text, color):
        """系统消息回调。"""
        ts = datetime.datetime.now().strftime("%H:%M:%S")
        bubble = BubbleWidget("system", "", text, ts, color)
        self._dialogue_layout.insertWidget(
            self._dialogue_layout.count() - 1, bubble)
        self._prune_dialogue()

    def _prune_dialogue(self):
        """限制对话流气泡数量。"""
        count = self._dialogue_layout.count() - 1  # 去掉末尾 stretch
        while count > MAX_BUBBLES:
            item = self._dialogue_layout.takeAt(0)
            w = item.widget()
            if w:
                w.deleteLater()
            count -= 1

    def _clear_dialogue(self):
        """清空对话流。"""
        while self._dialogue_layout.count() > 1:
            item = self._dialogue_layout.takeAt(0)
            w = item.widget()
            if w:
                w.deleteLater()

    def _on_round_changed(self, round_num):
        """轮次变更回调。"""
        self._round_center_label.setText(f"第 {round_num} 轮")

    def _on_model_thinking(self, path):
        """模型思考回调。"""
        self._set_seat_state(path, "thinking")

    def _on_model_speaking(self, path):
        """模型发言回调。"""
        self._set_seat_state(path, "speaking")

    def _on_model_done(self, path):
        """模型发言结束。"""
        self._set_seat_state(path, "idle")

    def _set_seat_state(self, path, state):
        """设置某模型对应席位状态。"""
        pair = self._path_to_seat.get(path)
        if pair:
            team, slot = pair
            self._seats[team][slot].set_state(state)

    def _on_token_stats(self, total, round_tokens, tps):
        """token 统计回调。"""
        self._token_label.setText(
            f"总Token: {total} · 本轮: {round_tokens} · 速度: {tps:.1f}/s")

    def _on_confirm_remove(self, name, callback):
        """询问是否移除连续超时模型。"""
        ret = QMessageBox.question(
            self, "模型连续超时",
            f"{name} 已连续3轮超时，是否将其移出辩论？",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes)
        # keep=True 表示保留（No），keep=False 表示移除（Yes）
        callback(ret == QMessageBox.No)

    def _on_debate_finished(self, record):
        """辩论结束回调：弹出评判窗口。"""
        self._in_debate = False
        self._reset_controls()
        # 复位所有席位状态
        for team in (TEAM_PRO, TEAM_CON):
            for avatar in self._seats[team].values():
                avatar.set_state("idle")

        # 若某方全部被移除，直接判定胜负
        if not record.get("teams", {}).get("pro", {}).get("members") or \
           not record.get("teams", {}).get("con", {}).get("members"):
            self._handle_forfeit(record)
            return

        # 弹出评判窗口
        judge = JudgeDialog(record, self)
        judge.result_ready.connect(self._on_judge_result)
        judge.exec_()

    def _handle_forfeit(self, record):
        """处理某一方被全部移除导致的自动判负。"""
        teams = record["teams"]
        if not teams["pro"]["members"]:
            winner = "con"
        elif not teams["con"]["members"]:
            winner = "pro"
        else:
            winner = None
        record["scores"]["winner"] = winner
        winner_txt = {"pro": "正方", "con": "反方"}.get(winner, "平局")
        self._show_result_banner(winner_txt, record)
        self._last_record = record

    def _on_judge_result(self, result, record):
        """收到评判结果。"""
        winner = result["winner"]
        winner_txt = {"pro": "正方", "con": "反方"}.get(winner, "平局")
        self._show_result_banner(winner_txt, record)
        self._last_record = record

    def _hide_result_banner(self):
        """隐藏结果横幅与操作按钮。"""
        self._banner.hide()
        if getattr(self, "_banner_row_widget", None) is not None:
            self._banner_row_widget.hide()

    def _show_result_banner(self, winner_txt, record):
        """显示结果横幅与操作按钮。"""
        pro_avg = record.get("scores", {}).get("pro", {}).get("average", 0)
        con_avg = record.get("scores", {}).get("con", {}).get("average", 0)
        self._banner.setText(
            f"🏆 {winner_txt} 获胜！\n"
            f"正方总分：{pro_avg} vs 反方总分：{con_avg}")
        self._banner.show()

        # 显示操作按钮（保存 / 新辩论 / 导出）
        from PyQt5.QtWidgets import QPushButton as PB
        row = QHBoxLayout()
        row.setAlignment(Qt.AlignCenter)
        row.setSpacing(20)
        save_btn = PB("保存辩论记录")
        export_btn = PB("导出为文本")
        new_btn = PB("开始新辩论")
        for b in (save_btn, export_btn, new_btn):
            b.setStyleSheet(
                f"QPushButton {{ background:{COLOR_PRIMARY}; color:white;"
                f" border:none; border-radius:8px; padding:8px 16px;"
                f" font-size:14px; }}"
                f"QPushButton:hover {{ background:#BC8769; }}")
        save_btn.clicked.connect(self._save_record)
        export_btn.clicked.connect(self._export_text)
        new_btn.clicked.connect(self._new_debate)
        row.addWidget(save_btn)
        row.addWidget(export_btn)
        row.addWidget(new_btn)
        self._banner_row_widget = QWidget()
        self._banner_row_widget.setStyleSheet("background:transparent;")
        self._banner_row_widget.setLayout(row)
        self._banner_row_widget.show()

        # 插入到中部区域
        from PyQt5.QtWidgets import QVBoxLayout as VL
        parent = self._banner.parentWidget()
        lay = parent.layout()
        # 在横幅后插入操作按钮行
        idx = lay.indexOf(self._banner)
        lay.insertWidget(idx + 1, self._banner_row_widget)

    # ==================================================================
    # 保存 / 导出 / 下载
    # ==================================================================
    def _save_record(self):
        """保存辩论记录。"""
        record = self._last_record
        if not record:
            self._toast.show(self, "暂无辩论记录可保存")
            return
        path = file_utils.save_record(record)
        if path:
            self._toast.show(self, f"已保存：{os.path.basename(path)}")
        else:
            QMessageBox.warning(self, "保存失败", "记录保存失败。")

    def _export_text(self):
        """导出为文本。"""
        record = self._last_record
        if not record:
            self._toast.show(self, "暂无辩论记录可导出")
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "导出辩论记录", "辩论记录.txt", "文本文件 (*.txt)")
        if path:
            if not path.endswith(".txt"):
                path += ".txt"
            if file_utils.export_record_to_text_file(record, path):
                self._toast.show(self, f"已导出：{os.path.basename(path)}")
            else:
                QMessageBox.warning(self, "导出失败", "文本导出失败。")

    def _open_download_center(self):
        """打开推荐模型下载中心。"""
        dl = DownloadCenterDialog(self)
        dl.exec_()
        self._sidebar.refresh()

    # ==================================================================
    # 设置 / 侧边栏
    # ==================================================================
    def _open_settings(self):
        """打开设置面板。"""
        dlg = SettingsDialog(self._manager, self)
        dlg.exec_()
        # 参数可能改变，刷新开始按钮（无影响，但保持一致性）
        self._update_start_button()

    def _toggle_sidebar(self):
        """切换模型库侧边栏显示。"""
        if self._sidebar_visible:
            self._hide_sidebar()
        else:
            self._show_sidebar()

    def _show_sidebar(self):
        """显示侧边栏。"""
        self._sidebar.setVisible(True)
        self._sidebar.raise_()
        self._sidebar.move(self.width() - 300, 0)
        self._sidebar.resize(300, self.height())
        self._sidebar_visible = True

    def _hide_sidebar(self):
        """隐藏侧边栏。"""
        self._sidebar.setVisible(False)
        self._sidebar_visible = False

    def _close_dialog(self):
        """关闭当前对话框（Esc）。"""
        active = QApplication.activeModalWidget()
        if active:
            active.reject()
        else:
            # 关闭侧边栏
            self._hide_sidebar()

    # ==================================================================
    # 自动保存恢复
    # ==================================================================
    def _check_autosave(self):
        """启动时检查自动保存文件，询问是否恢复。"""
        data = file_utils.load_autosave()
        if not data or not data.get("dialogues"):
            return
        ret = QMessageBox.question(
            self, "恢复未完成辩论",
            "检测到上一次未完成的辩论，是否恢复？")
        if ret != QMessageBox.Yes:
            file_utils.clear_autosave()
            return
        self._restore_autosave(data)

    def _restore_autosave(self, data):
        """恢复未完成的辩论（将对话加载到对话流并重新加载模型席位）。"""
        self._topic_edit.setText(data.get("topic", ""))
        self._topic_edit.setEnabled(False)
        # 加载对话
        self._clear_dialogue()
        for d in data.get("dialogues", []):
            team = d["team"]
            color = COLOR_PRO if team == TEAM_PRO else COLOR_CON
            bubble = BubbleWidget(team, d["model_name"], d["content"],
                                  d["timestamp"], color)
            self._dialogue_layout.insertWidget(
                self._dialogue_layout.count() - 1, bubble)
        self._prune_dialogue()
        self._last_record = data
        self._in_debate = False
        self._update_start_button()
        self._toast.show(self, "已恢复上次辩论记录（仅查看）")

    # ==================================================================
    # 窗口事件
    # ==================================================================
    def showEvent(self, event):
        """窗口显示时尝试启用毛玻璃背景（支持则启用，否则降级）。"""
        super().showEvent(event)
        # 启用 Windows 亚克力毛玻璃；成功后切换为半透明背景样式
        try:
            from utils.window_effects import enable_windows_acrylic
            if enable_windows_acrylic(int(self.winId())):
                self._glass_enabled = True
                self.setAttribute(Qt.WA_TranslucentBackground, True)
                self._apply_glass(True)
        except Exception:
            self._glass_enabled = False
        # 启动后延迟检查更新（避免阻塞界面显示）
        QTimer.singleShot(1500, self._start_update_check)

    # ------------------------------------------------------------------
    # 检查更新
    # ------------------------------------------------------------------
    def _start_update_check(self):
        """后台检查 GitHub 是否有新版本。"""
        if getattr(self, "_update_checked", False):
            return
        self._update_checked = True
        worker = UpdateCheckWorker(self)
        worker.checked.connect(self._on_update_checked)
        worker.failed.connect(self._on_update_check_failed)
        self._update_worker = worker
        worker.start()

    def _on_update_checked(self, latest, need, body, url):
        """收到更新检查结果。"""
        if not need:
            return
        # 有新版，提示用户更新
        ret = QMessageBox.question(
            self, "发现新版本",
            f"检测到新版本 v{latest}（当前 v{VERSION}）。\n\n"
            f"更新内容：\n{(body[:300] if body else '（无说明）')}\n\n"
            f"是否前往下载更新？",
            QMessageBox.Yes | QMessageBox.No)
        if ret == QMessageBox.Yes:
            self._open_update_url(url)

    def _on_update_check_failed(self, msg):
        """更新检查失败（离线等），静默处理。"""
        logger.info(f"检查更新失败: {msg}")

    def _open_update_url(self, url):
        """打开更新下载地址。"""
        try:
            from PyQt5.QtGui import QDesktopServices
            from PyQt5.QtCore import QUrl
            if url:
                QDesktopServices.openUrl(QUrl(url))
            else:
                QDesktopServices.openUrl(QUrl(f"https://github.com/"
                                              f"{GITHUB_REPO}/releases"))
        except Exception as exc:
            logger.error(f"打开更新地址失败: {exc}")

    def _apply_glass(self, enabled):
        """根据毛玻璃是否启用，切换三区域的背景透明度。
        启用时使用半透明背景让亚克力模糊透出；否则用纯色。
        """
        if enabled:
            # 半透明暖米色，透出毛玻璃模糊效果
            self._top_bar.setStyleSheet("background:rgba(246,241,231,150);")
            self._table.setStyleSheet(
                "QFrame#glassTable { background:rgba(255,255,255,120);"
                " border:none; border-radius:16px; margin:10px; }")
            self._bottom.setStyleSheet("background:rgba(239,233,220,150);")
        else:
            # 纯色背景（默认）
            self._top_bar.setStyleSheet(f"background:{COLOR_BG};")
            self._table.setStyleSheet(
                f"QFrame#glassTable {{ background:rgba(255,255,255,0.55);"
                f" border:none; border-radius:16px; margin:10px; }}")
            self._bottom.setStyleSheet(f"background:{COLOR_BOTTOM_BG};")

    def resizeEvent(self, event):
        """窗口大小变化时调整侧边栏与加载动画位置。"""
        super().resizeEvent(event)
        if self._sidebar_visible:
            self._sidebar.move(self.width() - 300, 0)
            self._sidebar.resize(300, self.height())
        # 加载动画定位右下角
        self._loading.move(self.width() - 210, self.height() - 50)

    def closeEvent(self, event):
        """关闭窗口。"""
        # 若辩论进行中，提示
        if self._in_debate:
            ret = QMessageBox.question(
                self, "确认退出",
                "辩论正在进行中，是否结束并退出？")
            if ret != QMessageBox.Yes:
                event.ignore()
                return
            self._engine.request_stop()
        # 卸载所有模型释放内存
        for info in self._manager.get_all_models():
            self._manager.unload_model(info["path"])
        gc.collect()
        event.accept()
