# -*- coding: utf-8 -*-
"""
ui/model_library.py
模型库侧边栏与推荐模型下载中心。

侧边栏展示已加载模型列表（卡片），支持拖拽分配到席位、
点击添加模型、打开下载中心。
"""

import os

from PyQt5.QtCore import Qt, pyqtSignal, QMimeData, QThread, QTimer
from PyQt5.QtGui import QDrag, QPixmap, QColor
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QFrame,
    QScrollArea, QDialog, QTableWidget, QTableWidgetItem, QHeaderView,
    QProgressBar, QMessageBox, QCheckBox,
)

from utils.constants import (
    COLOR_BG, COLOR_PRIMARY, COLOR_INPUT_BG, COLOR_TEXT, COLOR_TEXT_DIM,
    COLOR_DIVIDER, MODELS_DIR, RECOMMENDED_MODELS_FILE,
)
from utils.logger import logger
from utils import file_utils


# ----------------------------------------------------------------------
# 下载工作线程
# ----------------------------------------------------------------------
class DownloadWorker(QThread):
    """
    单个模型文件的后台下载线程。
    支持断点续传（Range 请求）与 HF 镜像。
    """

    # 进度：携带 (模型名, 已完成字节, 总字节)
    progress = pyqtSignal(str, int, int)
    # 完成：携带 (模型名, 文件路径)
    finished_ok = pyqtSignal(str, str)
    # 失败：携带 (模型名, 错误信息)
    failed = pyqtSignal(str, str)

    def __init__(self, model_info, target_dir, use_mirror, parent=None):
        """初始化下载线程。"""
        super().__init__(parent)
        self._info = model_info
        self._target_dir = target_dir
        self._use_mirror = use_mirror
        self._name = model_info["name"]
        self._cancelled = False

    def cancel(self):
        """请求取消下载。"""
        self._cancelled = True

    def run(self):
        """线程入口：执行分块下载。"""
        try:
            import requests
            repo = self._info["hf_repo"]
            filename = self._info["filename"]
            if self._use_mirror:
                url = f"https://hf-mirror.com/{repo}/resolve/main/{filename}"
            else:
                url = f"https://huggingface.co/{repo}/resolve/main/{filename}"

            headers = {"User-Agent": "Mozilla/5.0"}
            local_path = os.path.join(self._target_dir, filename)
            temp_path = local_path + ".part"

            # 断点续传：读取已下载字节数
            downloaded = 0
            if os.path.exists(temp_path):
                downloaded = os.path.getsize(temp_path)
                headers["Range"] = f"bytes={downloaded}-"

            # 先探测文件是否存在 / 获取总大小（避免"缺少文件"报错模糊）
            try:
                head = requests.head(url, headers=headers,
                                     allow_redirects=True, timeout=30)
                if head.status_code in (401, 403):
                    self.failed.emit(
                        self._name,
                        "该模型需要登录或授权（gated），无法匿名下载。\n"
                        "请更换推荐列表中的其他模型。")
                    return
                if head.status_code in (404,):
                    self.failed.emit(
                        self._name,
                        f"找不到模型文件：{filename}\n该文件可能已被移除或改名。")
                    return
                if head.status_code != 200:
                    self.failed.emit(
                        self._name, f"服务器返回异常状态：{head.status_code}")
                    return
                total = int(head.headers.get("Content-Length", 0))
            except requests.exceptions.Timeout:
                self.failed.emit(self._name, "连接 Hugging Face 超时，请检查网络或改用镜像。")
                return
            except Exception as exc:
                # 网络不可达（HF 被墙等）
                self.failed.emit(
                    self._name,
                    f"无法连接下载服务器：{exc}\n若访问慢/失败，可在设置中开启「HF 镜像」。")
                return

            if downloaded >= total > 0:
                # 已下载完成，直接改名
                os.replace(temp_path, local_path)
                self.finished_ok.emit(self._name, local_path)
                return

            with requests.get(url, headers=headers, stream=True,
                              timeout=120) as r:
                r.raise_for_status()
                mode = "ab" if downloaded > 0 else "wb"
                with open(temp_path, mode) as f:
                    for chunk in r.iter_content(chunk_size=1024 * 256):
                        if self._cancelled:
                            f.flush()
                            os.fsync(f.fileno())
                            return
                        if chunk:
                            f.write(chunk)
                            downloaded += len(chunk)
                            self.progress.emit(
                                self._name, downloaded, total)

            if not self._cancelled:
                os.replace(temp_path, local_path)
                self.finished_ok.emit(self._name, local_path)
        except Exception as exc:
            self.failed.emit(self._name, str(exc))


# ----------------------------------------------------------------------
# 下载中心窗口
# ----------------------------------------------------------------------
class DownloadCenterDialog(QDialog):
    """
    推荐模型下载中心。
    以表格列出 recommended_models.json 中的模型，支持勾选、批量下载、
    独立进度条、全选/取消/开始下载/关闭。
    """

    def __init__(self, parent=None):
        """初始化下载中心。"""
        super().__init__(parent)
        self.setWindowTitle("下载推荐模型")
        self.setModal(True)
        self.resize(820, 620)
        self.setStyleSheet(self._build_style())

        self._models = self._load_recommended()
        self._workers = {}
        self._checks = {}
        self._progress_bars = {}
        self._status_items = {}

        self._build_ui()
        self._populate_table()

    # ------------------------------------------------------------------
    def _build_style(self):
        """构造样式。"""
        return f"""
        QDialog {{ background: {COLOR_BG}; }}
        QLabel {{ color: {COLOR_TEXT}; font-size: 14px; }}
        QTableWidget {{
            background: {COLOR_INPUT_BG}; color: {COLOR_TEXT};
            border: 1px solid {COLOR_DIVIDER}; border-radius: 8px;
            gridline-color: {COLOR_DIVIDER}; font-size: 13px;
        }}
        QHeaderView::section {{
            background: #3A3A55; color: {COLOR_TEXT};
            border: none; padding: 6px; font-size: 13px;
        }}
        QProgressBar {{
            background: {COLOR_INPUT_BG}; border: 1px solid {COLOR_DIVIDER};
            border-radius: 6px; height: 16px; text-align: center;
            color: {COLOR_TEXT};
        }}
        QProgressBar::chunk {{ background: {COLOR_PRIMARY}; border-radius: 6px; }}
        QPushButton {{
            background: {COLOR_PRIMARY}; color: {COLOR_TEXT};
            border: none; border-radius: 8px; padding: 8px 18px;
            font-size: 14px;
        }}
        QPushButton:hover {{ background: #8B5CF6; }}
        QPushButton#secondary {{
            background: {COLOR_INPUT_BG}; border: 1px solid {COLOR_DIVIDER};
        }}
        QCheckBox {{ color: {COLOR_TEXT}; font-size: 14px; }}
        """

    def _load_recommended(self):
        """加载推荐模型清单。"""
        data = file_utils.load_json(RECOMMENDED_MODELS_FILE, [])
        return data if isinstance(data, list) else []

    def _build_ui(self):
        """构建界面。"""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(10)

        title = QLabel("📥 推荐模型（HuggingFace GGUF 量化版）")
        title.setStyleSheet("font-size:16px;font-weight:bold;")
        layout.addWidget(title)

        if not self._models:
            layout.addWidget(QLabel("未找到推荐模型清单，请检查 "
                                    "recommended_models.json。"))
            close_btn = QPushButton("关闭")
            close_btn.clicked.connect(self.reject)
            layout.addWidget(close_btn, alignment=Qt.AlignCenter)
            return

        # 表格
        self._table = QTableWidget(len(self._models), 5)
        self._table.setHorizontalHeaderLabels(
            ["选择", "模型名称", "大小", "最低内存", "下载状态"])
        self._table.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.Stretch)
        self._table.verticalHeader().setVisible(False)
        self._table.setSelectionMode(QTableWidget.NoSelection)
        layout.addWidget(self._table, 1)

        # 底部按钮
        btn_row = QHBoxLayout()
        self._select_all_btn = QPushButton("全选")
        self._select_all_btn.setObjectName("secondary")
        self._select_all_btn.clicked.connect(self._toggle_select_all)
        start_btn = QPushButton("开始下载")
        start_btn.clicked.connect(self._start_download)
        cancel_btn = QPushButton("取消")
        cancel_btn.setObjectName("secondary")
        cancel_btn.clicked.connect(self.reject)
        btn_row.addWidget(self._select_all_btn)
        btn_row.addStretch(1)
        btn_row.addWidget(start_btn)
        btn_row.addWidget(cancel_btn)
        layout.addLayout(btn_row)

    def _populate_table(self):
        """填充表格数据。"""
        from PyQt5.QtWidgets import QTableWidgetItem, QWidget
        for row, model in enumerate(self._models):
            # 选择复选框
            check = QCheckBox()
            check.setChecked(False)
            self._checks[row] = check
            check_widget = QWidget()
            check_layout = QHBoxLayout(check_widget)
            check_layout.setContentsMargins(0, 0, 0, 0)
            check_layout.setAlignment(Qt.AlignCenter)
            check_layout.addWidget(check)
            self._table.setCellWidget(row, 0, check_widget)

            # 名称
            name_item = QTableWidgetItem(model["name"])
            name_item.setToolTip(model.get("description", ""))
            self._table.setItem(row, 1, name_item)

            # 大小
            size_mb = model.get("size_mb", 0)
            size_text = f"{size_mb} MB" if size_mb else "未知"
            self._table.setItem(row, 2, QTableWidgetItem(size_text))

            # 最低内存
            self._table.setItem(
                row, 3, QTableWidgetItem(f"{model.get('min_ram_gb', '?')} GB"))

            # 进度条
            bar = QProgressBar()
            bar.setRange(0, 100)
            bar.setValue(0)
            bar.setFormat("未开始")
            bar_widget = QWidget()
            bar_layout = QHBoxLayout(bar_widget)
            bar_layout.setContentsMargins(6, 2, 6, 2)
            bar_layout.addWidget(bar)
            self._table.setCellWidget(row, 4, bar_widget)
            self._progress_bars[row] = bar

    def _toggle_select_all(self):
        """全选 / 取消全选。"""
        all_checked = all(c.isChecked() for c in self._checks.values())
        for c in self._checks.values():
            c.setChecked(not all_checked)
        self._select_all_btn.setText("取消全选" if not all_checked else "全选")

    def _start_download(self):
        """启动所选模型的下载。"""
        os.makedirs(MODELS_DIR, exist_ok=True)
        from utils.file_utils import load_json
        from utils.constants import SETTINGS_FILE
        settings = load_json(SETTINGS_FILE, {})
        use_mirror = bool(settings.get("hf_mirror", False))

        started = 0
        for row, model in enumerate(self._models):
            if row not in self._checks:
                continue
            if not self._checks[row].isChecked():
                continue
            if row in self._workers and self._workers[row].isRunning():
                continue
            self._start_one(row, model, use_mirror)
            started += 1

        if started == 0:
            QMessageBox.information(self, "提示", "请先勾选要下载的模型。")

    def _start_one(self, row, model, use_mirror):
        """启动单个模型下载。"""
        worker = DownloadWorker(model, MODELS_DIR, use_mirror, self)
        self._workers[row] = worker
        self._progress_bars[row].setFormat("下载中 0%")
        worker.progress.connect(
            lambda name, done, total, r=row: self._on_progress(r, done, total))
        worker.finished_ok.connect(
            lambda name, path, r=row: self._on_finished(r, name))
        worker.failed.connect(
            lambda name, err, r=row: self._on_failed(r, name, err))
        worker.start()

    def _on_progress(self, row, done, total):
        """更新进度条。"""
        bar = self._progress_bars.get(row)
        if not bar:
            return
        if total > 0:
            pct = int(done / total * 100)
            bar.setValue(pct)
            bar.setFormat(f"下载中 {pct}%")
        else:
            bar.setFormat(f"已下载 {done//(1024*1024)} MB")

    def _on_finished(self, row, name):
        """下载完成回调。"""
        bar = self._progress_bars.get(row)
        if bar:
            bar.setValue(100)
            bar.setFormat("完成")
        if row in self._workers:
            self._workers.pop(row)
        logger.info(f"模型下载完成: {name}")

    def _on_failed(self, row, name, error):
        """下载失败回调。"""
        bar = self._progress_bars.get(row)
        if bar:
            bar.setFormat("失败")
        if row in self._workers:
            self._workers.pop(row)
        logger.error(f"模型下载失败: {name} - {error}")
        QMessageBox.warning(self, "下载失败",
                            f"{name} 下载失败：\n{error}")


# ----------------------------------------------------------------------
# 模型库侧边栏
# ----------------------------------------------------------------------
class ModelLibrarySidebar(QFrame):
    """
    已加载模型列表侧边栏（右侧滑出）。
    列出已加载模型卡片，支持拖拽、点击分配、添加模型、打开下载中心。
    """

    # 添加模型请求（弹出文件选择）
    add_model_requested = pyqtSignal()
    # 打开下载中心请求
    download_requested = pyqtSignal()
    # 模型卡片被点击（请求分配）
    model_clicked = pyqtSignal(str)
    # 卸载某模型请求
    unload_requested = pyqtSignal(str)

    def __init__(self, model_manager, parent=None):
        """初始化侧边栏。"""
        super().__init__(parent)
        self._manager = model_manager
        self.setFixedWidth(300)
        self.setStyleSheet(f"""
            ModelLibrarySidebar {{ background: {COLOR_INPUT_BG};
                border-left: 1px solid {COLOR_DIVIDER}; }}
            QLabel {{ color: {COLOR_TEXT}; }}
            QPushButton {{
                background: {COLOR_PRIMARY}; color: {COLOR_TEXT};
                border: none; border-radius: 8px; padding: 8px; font-size: 14px;
            }}
            QPushButton#add {{
                background: {COLOR_INPUT_BG}; border: 1px solid {COLOR_DIVIDER};
            }}
            QScrollArea {{ border: none; background: transparent; }}
            QFrame#card {{
                background: {COLOR_BG}; border: 1px solid {COLOR_DIVIDER};
                border-radius: 8px;
            }}
            """)
        self._build_ui()
        # 监听模型加载/卸载以刷新列表
        model_manager.model_loaded.connect(self.refresh)
        model_manager.model_unloaded.connect(self.refresh)

    def _build_ui(self):
        """构建界面。"""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)

        title = QLabel("📦 已加载模型列表")
        title.setStyleSheet("font-size:15px;font-weight:bold;")
        layout.addWidget(title)

        # 滚动列表
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        self._list_container = QWidget()
        self._list_layout = QVBoxLayout(self._list_container)
        self._list_layout.setContentsMargins(0, 0, 0, 0)
        self._list_layout.setSpacing(8)
        self._list_layout.addStretch(1)
        scroll.setWidget(self._list_container)
        layout.addWidget(scroll, 1)

        # 添加模型按钮
        add_btn = QPushButton("＋ 添加模型")
        add_btn.setObjectName("add")
        add_btn.clicked.connect(self.add_model_requested.emit)
        layout.addWidget(add_btn)

        # 下载推荐模型按钮
        dl_btn = QPushButton("📥 下载推荐模型")
        dl_btn.clicked.connect(self.download_requested.emit)
        layout.addWidget(dl_btn)

        self.refresh()

    def refresh(self):
        """刷新模型列表：扫描 ai 文件夹可用模型 + 已加载模型。"""
        # 清空旧卡片（保留末尾 stretch）
        while self._list_layout.count() > 1:
            item = self._list_layout.takeAt(0)
            w = item.widget()
            if w:
                w.deleteLater()

        # ---- 区域一：ai 文件夹自动识别的可用模型 ----
        available = self._manager.scan_models_dir()
        if available:
            header = QLabel("📁 ai 文件夹（自动识别）")
            header.setStyleSheet(
                f"color:{COLOR_TEXT_DIM};font-size:12px;font-weight:bold;"
                f"padding-top:6px;")
            self._list_layout.insertWidget(
                self._list_layout.count() - 1, header)
            for info in available:
                card = self._make_card(info, available=True)
                self._list_layout.insertWidget(
                    self._list_layout.count() - 1, card)

        # ---- 区域二：已加载模型 ----
        models = self._manager.get_all_models()
        if models:
            header = QLabel("⚡ 已加载模型")
            header.setStyleSheet(
                f"color:{COLOR_TEXT_DIM};font-size:12px;font-weight:bold;"
                f"padding-top:6px;")
            self._list_layout.insertWidget(
                self._list_layout.count() - 1, header)
            for info in models:
                card = self._make_card(info, available=False)
                self._list_layout.insertWidget(
                    self._list_layout.count() - 1, card)

        # 空状态提示
        if not available and not models:
            empty = QLabel("ai 文件夹中暂无模型\n\n可点击下方「添加模型」\n"
                           "或「📥 下载推荐模型」")
            empty.setAlignment(Qt.AlignCenter)
            empty.setStyleSheet(f"color:{COLOR_TEXT_DIM};font-size:13px;"
                                f"padding:20px;")
            self._list_layout.insertWidget(0, empty)

    def _make_card(self, info, available=False):
        """构造单个模型卡片（可拖拽）。
        :param info: 模型信息
        :param available: 是否为 ai 文件夹中未加载的可用模型
        """
        card = QFrame()
        card.setObjectName("card")
        card.setCursor(Qt.PointingHandCursor)
        card.setFixedHeight(64)

        lay = QHBoxLayout(card)
        lay.setContentsMargins(10, 6, 6, 6)
        lay.setSpacing(8)

        text_col = QVBoxLayout()
        name = QLabel(info.get("name", "模型"))
        name.setStyleSheet("font-size:13px;font-weight:bold;")
        text_col.addWidget(name)
        if available:
            meta = QLabel(f"{info.get('params', '未知')} · "
                          f"{info.get('size_mb', 0)} MB · 未加载")
            meta.setStyleSheet(f"color:{COLOR_TEXT_DIM};font-size:11px;")
        else:
            meta = QLabel(f"{info.get('params', '未知')} · "
                          f"{info.get('status', '就绪')}")
            meta.setStyleSheet(f"color:{COLOR_TEXT_DIM};font-size:11px;")
        text_col.addWidget(meta)
        lay.addLayout(text_col, 1)

        if not available:
            # 已加载模型才显示卸载按钮
            unload_btn = QPushButton("×")
            unload_btn.setFixedSize(24, 24)
            unload_btn.setStyleSheet(
                f"background:transparent;color:{COLOR_TEXT_DIM};"
                f"border:none;font-size:16px;")
            unload_btn.clicked.connect(
                lambda _, p=info["path"]: self.unload_requested.emit(p))
            lay.addWidget(unload_btn)

        # 点击分配（可用模型点击后自动加载并分配）
        card.mousePressEvent = \
            lambda e, p=info["path"]: self._on_card_click(e, p)

        # 拖拽
        card.mouseMoveEvent = \
            lambda e, p=info["path"], n=info.get("name", ""): \
            self._start_drag(e, p, n)
        card.setAttribute(Qt.WA_TransparentForMouseEvents, False)
        return card

    def _on_card_click(self, event, path):
        """卡片点击：转发分配请求。"""
        if event.button() == Qt.LeftButton:
            self.model_clicked.emit(path)

    def _start_drag(self, event, path, name):
        """开始拖拽模型卡片。"""
        if not (event.buttons() & Qt.LeftButton):
            return
        drag = QDrag(self)
        mime = QMimeData()
        mime.setData("application/x-model-path", path.encode("utf-8"))
        drag.setMimeData(mime)
        # 跟随的小卡片
        pixmap = QPixmap(120, 40)
        pixmap.fill(QColor(COLOR_PRIMARY))
        drag.setPixmap(pixmap)
        drag.exec_(Qt.CopyAction)
