# -*- coding: utf-8 -*-
"""
ui/settings_dialog.py
设置面板对话框。

包含模型生成参数调节（max_tokens、temperature、top_p、repeat_penalty、
context_length、n_threads），每个参数带「恢复默认」按钮，
底部有「重置全部」「应用」按钮，并显示资源监控信息。
"""

import os

from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QDoubleSpinBox, QSpinBox,
    QPushButton, QGroupBox, QFormLayout, QFrame, QCheckBox, QComboBox,
)

from utils.constants import (
    COLOR_BG, COLOR_PRIMARY, COLOR_INPUT_BG, COLOR_TEXT, COLOR_TEXT_DIM,
    COLOR_DIVIDER, DEFAULT_PARAMS, PARAM_RANGES,
)
from utils.logger import logger


def _get_memory_mb():
    """粗略获取当前进程可用内存（MB）。失败时返回 None。"""
    try:
        import ctypes
        from ctypes import wintypes
        class MEMORYSTATUSEX(ctypes.Structure):
            _fields_ = [
                ("dwLength", wintypes.DWORD),
                ("dwMemoryLoad", wintypes.DWORD),
                ("ullTotalPhys", ctypes.c_ulonglong),
                ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong),
                ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong),
                ("ullAvailVirtual", ctypes.c_ulonglong),
                ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
            ]
        stat = MEMORYSTATUSEX()
        stat.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat)):
            return stat.ullAvailPhys / (1024 * 1024)
        return None
    except Exception:
        return None


class SettingsDialog(QDialog):
    """
    设置面板。修改参数后需点击「应用」才生效。
    """

    def __init__(self, model_manager, parent=None):
        """初始化设置面板。"""
        super().__init__(parent)
        self._manager = model_manager
        self.setWindowTitle("设置")
        self.setModal(True)
        self.setStyleSheet(self._build_style())
        self.resize(520, 620)

        # 读取当前参数与设置
        self._params = dict(model_manager.get_params())
        self._settings = self._load_settings()

        self._build_ui()
        self._populate()
        self._start_resource_timer()

    # ------------------------------------------------------------------
    # 界面构建
    # ------------------------------------------------------------------
    def _build_style(self):
        """构造 QSS 样式。"""
        return f"""
        QDialog {{ background: {COLOR_BG}; }}
        QLabel {{ color: {COLOR_TEXT}; font-size: 14px; }}
        QGroupBox {{
            color: {COLOR_TEXT}; font-size: 14px; font-weight: bold;
            border: 1px solid {COLOR_DIVIDER}; border-radius: 8px;
            margin-top: 12px; padding-top: 8px;
        }}
        QGroupBox::title {{ subcontrol-origin: margin; left: 12px; }}
        QDoubleSpinBox, QSpinBox {{
            background: {COLOR_INPUT_BG}; color: {COLOR_TEXT};
            border: 1px solid {COLOR_DIVIDER}; border-radius: 6px;
            padding: 4px; font-size: 14px;
        }}
        QPushButton {{
            background: {COLOR_PRIMARY}; color: {COLOR_TEXT};
            border: none; border-radius: 8px; padding: 8px 16px;
            font-size: 14px;
        }}
        QPushButton:hover {{ background: #8B5CF6; }}
        QPushButton#secondary {{
            background: {COLOR_INPUT_BG}; border: 1px solid {COLOR_DIVIDER};
        }}
        QPushButton#small {{
            background: transparent; border: none; padding: 2px 6px;
            font-size: 14px; color: {COLOR_TEXT_DIM};
        }}
        QCheckBox {{ color: {COLOR_TEXT}; font-size: 14px; }}
        QComboBox {{
            background: {COLOR_INPUT_BG}; color: {COLOR_TEXT};
            border: 1px solid {COLOR_DIVIDER}; border-radius: 6px;
            padding: 4px; font-size: 14px;
        }}
        QFrame#divider {{ background: {COLOR_DIVIDER}; max-height: 1px; }}
        """

    def _build_ui(self):
        """构建参数编辑控件。"""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(10)

        # 常规设置
        general_box = QGroupBox("常规设置")
        gen_form = QFormLayout(general_box)
        self._lang_combo = QComboBox()
        self._lang_combo.addItems(["中文", "English"])
        self._lang_combo.setCurrentText(
            "English" if self._settings.get("language") == "en" else "中文")
        gen_form.addRow("界面语言", self._lang_combo)

        self._mirror_check = QCheckBox("使用 HF 镜像下载（hf-mirror.com）")
        self._mirror_check.setChecked(
            bool(self._settings.get("hf_mirror", False)))
        gen_form.addRow("", self._mirror_check)

        self._auto_rounds = QSpinBox()
        self._auto_rounds.setRange(1, 50)
        self._auto_rounds.setValue(
            int(self._settings.get("max_rounds", 10)))
        gen_form.addRow("最大轮次", self._auto_rounds)
        layout.addWidget(general_box)

        # 模型生成参数
        params_box = QGroupBox("模型参数（全局生效，仅对后续发言有效）")
        params_form = QVBoxLayout(params_box)
        self._param_widgets = {}
        self._build_param_row(params_form, "max_tokens", "每次发言最大 token 数",
                              True, DEFAULT_PARAMS, PARAM_RANGES)
        self._build_param_row(params_form, "temperature", "随机性 (temperature)",
                              False, DEFAULT_PARAMS, PARAM_RANGES)
        self._build_param_row(params_form, "top_p", "核采样 (top_p)",
                              False, DEFAULT_PARAMS, PARAM_RANGES)
        self._build_param_row(params_form, "repeat_penalty", "重复惩罚",
                              False, DEFAULT_PARAMS, PARAM_RANGES)
        self._build_param_row(params_form, "context_length", "上下文窗口大小",
                              True, DEFAULT_PARAMS, PARAM_RANGES)
        self._build_param_row(params_form, "n_threads", "CPU 推理线程数",
                              True, DEFAULT_PARAMS, PARAM_RANGES)

        reset_all_btn = QPushButton("↺ 重置全部")
        reset_all_btn.setObjectName("secondary")
        reset_all_btn.clicked.connect(self._reset_all)
        params_form.addWidget(reset_all_btn, alignment=Qt.AlignRight)
        layout.addWidget(params_box, 1)

        # 资源监控
        resource_box = QGroupBox("资源监控")
        res_form = QFormLayout(resource_box)
        self._mem_label = QLabel("—")
        res_form.addRow("可用内存", self._mem_label)
        self._count_label = QLabel("—")
        res_form.addRow("已加载模型数", self._count_label)
        layout.addWidget(resource_box)

        # 分隔线
        divider = QFrame()
        divider.setObjectName("divider")
        layout.addWidget(divider)

        # 底部按钮
        btn_row = QHBoxLayout()
        btn_row.addStretch(1)
        cancel_btn = QPushButton("取消")
        cancel_btn.setObjectName("secondary")
        cancel_btn.clicked.connect(self.reject)
        apply_btn = QPushButton("应用")
        apply_btn.clicked.connect(self._apply)
        btn_row.addWidget(cancel_btn)
        btn_row.addWidget(apply_btn)
        layout.addLayout(btn_row)

    def _build_param_row(self, parent_layout, key, label, is_int,
                         defaults, ranges):
        """构建单个参数行。"""
        row = QHBoxLayout()
        text_label = QLabel(label)
        text_label.setFixedWidth(220)
        row.addWidget(text_label)

        lo, hi = ranges[key]
        if is_int:
            spin = QSpinBox()
            spin.setRange(int(lo), int(hi))
            spin.setValue(int(self._params.get(key, defaults[key])))
        else:
            spin = QDoubleSpinBox()
            spin.setRange(float(lo), float(hi))
            spin.setSingleStep(0.05)
            spin.setDecimals(2)
            spin.setValue(float(self._params.get(key, defaults[key])))
        spin.setFixedWidth(120)
        row.addWidget(spin)

        reset_btn = QPushButton("↺")
        reset_btn.setObjectName("small")
        reset_btn.setToolTip("恢复默认")
        reset_btn.clicked.connect(
            lambda _, k=key, s=spin, d=defaults: self._reset_param(s, d, k))
        row.addWidget(reset_btn)
        row.addStretch(1)

        self._param_widgets[key] = spin
        parent_layout.addLayout(row)

    def _populate(self):
        """用当前参数填充控件。"""
        defaults = DEFAULT_PARAMS
        for key, spin in self._param_widgets.items():
            spin.setValue(self._params.get(key, defaults[key]))

    def _reset_param(self, spin, defaults, key):
        """恢复单个参数为默认值。"""
        spin.setValue(defaults[key])

    def _reset_all(self):
        """重置所有参数为默认值。"""
        for key, spin in self._param_widgets.items():
            spin.setValue(DEFAULT_PARAMS[key])

    def _collect_params(self):
        """从控件收集当前参数。"""
        params = {}
        for key, spin in self._param_widgets.items():
            params[key] = spin.value()
        return params

    def _apply(self):
        """应用参数与常规设置。"""
        params = self._collect_params()
        self._manager.set_params(params)
        settings = self._load_settings()
        settings["language"] = "en" if self._lang_combo.currentText() == \
            "English" else "zh"
        settings["hf_mirror"] = self._mirror_check.isChecked()
        settings["max_rounds"] = self._auto_rounds.value()
        self._save_settings(settings)
        self.accept()

    # ------------------------------------------------------------------
    # 设置文件读写
    # ------------------------------------------------------------------
    def _load_settings(self):
        """加载用户设置。"""
        from utils.file_utils import load_json
        from utils.constants import SETTINGS_FILE
        return load_json(SETTINGS_FILE, {})

    def _save_settings(self, settings):
        """保存用户设置。"""
        from utils.file_utils import save_json
        from utils.constants import SETTINGS_FILE
        save_json(settings, SETTINGS_FILE)

    # ------------------------------------------------------------------
    # 资源监控
    # ------------------------------------------------------------------
    def _start_resource_timer(self):
        """启动资源刷新定时器。"""
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._refresh_resources)
        self._timer.start(1500)
        self._refresh_resources()

    def _refresh_resources(self):
        """刷新内存与模型数量显示。"""
        mem = _get_memory_mb()
        if mem is not None:
            self._mem_label.setText(f"{mem:.0f} MB")
        else:
            self._mem_label.setText("无法读取")
        count = len(self._manager.get_all_models())
        self._count_label.setText(f"{count} 个")
        # 内存过低警告
        try:
            from utils.constants import LOW_MEMORY_THRESHOLD_MB
            if mem is not None and mem < LOW_MEMORY_THRESHOLD_MB:
                self._mem_label.setStyleSheet(
                    f"color:#EF4444;font-size:14px;")
        except Exception:
            pass
