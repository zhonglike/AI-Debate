# -*- coding: utf-8 -*-
"""
ui/judge_dialog.py
用户评判窗口。

左侧显示正方各模型发言摘要与评分滑块，右侧对称显示反方，
底部显示平均分与「宣布获胜方」按钮。
"""

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QGroupBox, QScrollArea,
    QWidget, QSlider, QPushButton, QFrame, QMessageBox,
)

from utils.constants import (
    COLOR_BG, COLOR_PRIMARY, COLOR_PRO, COLOR_CON, COLOR_INPUT_BG,
    COLOR_TEXT, COLOR_TEXT_DIM, COLOR_DIVIDER, TEAM_PRO, TEAM_CON,
    SCORE_MIN, SCORE_MAX, SCORE_DEFAULT,
)
from core.judge_system import JudgeSystem


class _ScoreSlider(QWidget):
    """
    单个发言的评分滑块：上方显示评分数字，下方为滑块。
    """

    def __init__(self, parent=None):
        """初始化评分控件。"""
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)

        self._value_label = QLabel(str(SCORE_DEFAULT))
        self._value_label.setAlignment(Qt.AlignCenter)
        self._value_label.setStyleSheet(
            f"color:{COLOR_TEXT};font-size:14px;font-weight:bold;")
        layout.addWidget(self._value_label)

        self._slider = QSlider(Qt.Horizontal)
        self._slider.setRange(SCORE_MIN, SCORE_MAX)
        self._slider.setValue(SCORE_DEFAULT)
        self._slider.valueChanged.connect(
            lambda v: self._value_label.setText(str(v)))
        layout.addWidget(self._slider)

    def value(self):
        """返回当前评分。"""
        return self._slider.value()


class JudgeDialog(QDialog):
    """
    评判窗口。收集用户评分并计算胜负。
    """

    # 评分完成：携带 (结果字典, 记录字典)
    result_ready = pyqtSignal(dict, dict)

    def __init__(self, record, parent=None):
        """初始化评判窗口。"""
        super().__init__(parent)
        self._record = record
        self._judge = JudgeSystem()
        # dialogue 下标 -> 评分滑块
        self._sliders = {}
        # 阵营 -> [ (成员元信息, 平均分标签, [dialogue下标]) ]
        self._team_summary = {TEAM_PRO: [], TEAM_CON: []}

        self.setWindowTitle("请评判胜负")
        self.setModal(True)
        self.resize(1000, 700)
        self.setStyleSheet(self._build_style())

        self._build_ui()
        self._populate()

    # ------------------------------------------------------------------
    def _build_style(self):
        """构造样式。"""
        return f"""
        QDialog {{ background: {COLOR_BG}; }}
        QLabel {{ color: {COLOR_TEXT}; font-size: 14px; }}
        QGroupBox {{
            color: {COLOR_TEXT}; font-size: 14px; font-weight: bold;
            border: 1px solid {COLOR_DIVIDER}; border-radius: 8px;
            margin-top: 10px; padding: 8px;
        }}
        QGroupBox::title {{
            subcontrol-origin: margin; left: 12px; padding: 0 4px;
            background: {COLOR_BG};
        }}
        QScrollArea {{ border: none; background: transparent; }}
        QSlider::groove:horizontal {{
            height: 6px; background: {COLOR_INPUT_BG};
            border-radius: 3px;
        }}
        QSlider::handle:horizontal {{
            background: {COLOR_PRIMARY}; width: 16px; height: 16px;
            margin: -5px 0; border-radius: 8px;
        }}
        QPushButton {{
            background: {COLOR_PRIMARY}; color: {COLOR_TEXT};
            border: none; border-radius: 8px; padding: 10px 20px;
            font-size: 15px; font-weight: bold;
        }}
        QPushButton:hover {{ background: #8B5CF6; }}
        QPushButton:disabled {{ background: {COLOR_DIVIDER}; }}
        QFrame#divider {{ background: {COLOR_DIVIDER}; }}
        QLabel#round {{ color: {COLOR_TEXT_DIM}; font-size: 12px; }}
        """

    def _build_ui(self):
        """构建整体布局。"""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 12)
        layout.setSpacing(10)

        # 话题标题
        topic_label = QLabel(f"辩论话题：{self._record.get('topic', '')}")
        topic_label.setStyleSheet("font-size:16px;font-weight:bold;")
        topic_label.setWordWrap(True)
        layout.addWidget(topic_label)

        # 中央双栏
        middle = QHBoxLayout()
        middle.setSpacing(12)

        # 正方栏
        pro_box = QGroupBox("正方评分")
        pro_box.setStyleSheet(f"QGroupBox {{ border-color: {COLOR_PRO}; }}")
        pro_layout = QVBoxLayout(pro_box)
        pro_scroll = self._make_scroll()
        pro_layout.addWidget(pro_scroll)
        self._pro_avg_label = QLabel("正方平均分：0.0")
        self._pro_avg_label.setStyleSheet(
            f"color:{COLOR_PRO};font-size:15px;font-weight:bold;")
        pro_layout.addWidget(self._pro_avg_label)
        middle.addWidget(pro_box, 4)

        # 分隔竖线
        divider = QFrame()
        divider.setObjectName("divider")
        divider.setFixedWidth(1)
        middle.addWidget(divider)

        # 反方栏
        con_box = QGroupBox("反方评分")
        con_box.setStyleSheet(f"QGroupBox {{ border-color: {COLOR_CON}; }}")
        con_layout = QVBoxLayout(con_box)
        con_scroll = self._make_scroll()
        con_layout.addWidget(con_scroll)
        self._con_avg_label = QLabel("反方平均分：0.0")
        self._con_avg_label.setStyleSheet(
            f"color:{COLOR_CON};font-size:15px;font-weight:bold;")
        con_layout.addWidget(self._con_avg_label)
        middle.addWidget(con_box, 4)

        layout.addLayout(middle, 1)

        # 底部：宣布获胜按钮
        bottom = QHBoxLayout()
        bottom.addStretch(1)
        self._announce_btn = QPushButton("宣布获胜方 🏆")
        self._announce_btn.clicked.connect(self._announce)
        bottom.addWidget(self._announce_btn)
        bottom.addStretch(1)
        layout.addLayout(bottom)

        self._pro_scroll_content = pro_scroll
        self._con_scroll_content = con_scroll

    def _make_scroll(self):
        """创建可滚动容器。"""
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        content = QWidget()
        v = QVBoxLayout(content)
        v.setContentsMargins(4, 4, 4, 4)
        v.setSpacing(8)
        v.addStretch(1)
        scroll.setWidget(content)
        scroll._content_layout = v
        return scroll

    def _populate(self):
        """填充评分面板。"""
        speeches = self._judge.collect_speeches(self._record)
        meta = self._judge.get_member_meta(self._record)
        dialogues = self._record.get("dialogues", [])

        for team_key, scroll in ((TEAM_PRO, self._pro_scroll_content),
                                 (TEAM_CON, self._con_scroll_content)):
            layout = scroll._content_layout
            for m in meta[team_key]:
                name = m["model_name"]
                model_speeches = speeches[team_key].get(name, [])
                panel = QGroupBox(
                    f"{'正方' if team_key == TEAM_PRO else '反方'}"
                    f"{m['slot']}号 - {name} - 共发言{len(model_speeches)}次")
                panel.setCheckable(True)
                panel.setChecked(True)
                panel.setToolTip("点击标题折叠/展开")
                panel.toggled.connect(
                    lambda checked, p=panel: self._toggle_panel(p, checked))
                inner = QVBoxLayout(panel)
                indices = []
                for d in model_speeches:
                    row = QVBoxLayout()
                    round_label = QLabel(
                        f"第 {d['round']} 轮（{d['timestamp']}）")
                    round_label.setObjectName("round")
                    row.addWidget(round_label)
                    content_label = QLabel(d["content"])
                    content_label.setWordWrap(True)
                    content_label.setStyleSheet(
                        f"color:{COLOR_TEXT};font-size:13px;")
                    row.addWidget(content_label)
                    slider = _ScoreSlider()
                    row.addWidget(slider)
                    inner.addLayout(row)
                    # 记录 dialogue 下标
                    idx = dialogues.index(d)
                    self._sliders[idx] = slider
                    indices.append(idx)
                self._team_summary[team_key].append((m, len(model_speeches),
                                                     indices))
                # 折叠面板（inner 已是 panel 的布局，仅需插入 panel）
                layout.insertWidget(layout.count() - 1, panel)

    # ------------------------------------------------------------------
    def _toggle_panel(self, panel, checked):
        """折叠/展开面板内容（仅显示/隐藏子控件，标题始终可见）。"""
        for child in panel.findChildren(QWidget):
            # 跳过面板本身的标题栏（QLabel 属于 QGroupBox 内部）
            if child is panel:
                continue
            child.setVisible(checked)

    def _announce(self):
        """汇总评分并宣布获胜方。"""
        # 收集评分
        ratings = {}
        for idx, slider in self._sliders.items():
            ratings[idx] = slider.value()

        result = self._judge.compute_result(self._record, ratings)
        # 应用回记录
        self._judge.apply_to_record(self._record, result)

        winner = result["winner"]
        pro_avg = result["pro"]["average"]
        con_avg = result["con"]["average"]
        if winner is None:
            winner_txt = "平局"
        else:
            winner_txt = "正方" if winner == TEAM_PRO else "反方"

        QMessageBox.information(
            self, "评判结果",
            f"🏆 {winner_txt} 获胜！\n\n"
            f"正方总分：{pro_avg} vs 反方总分：{con_avg}")

        self.result_ready.emit(result, self._record)
        self.accept()
