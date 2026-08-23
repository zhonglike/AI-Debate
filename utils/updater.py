# -*- coding: utf-8 -*-
"""
utils/updater.py
版本更新检查模块。

启动时在后台线程查询 GitHub 最新 Release 版本号，
与当前版本比较，若有新版则提示用户更新。
"""

import re

from PyQt5.QtCore import QThread, pyqtSignal

from utils.constants import VERSION, GITHUB_LATEST_API
from utils.logger import logger


def parse_version(text):
    """
    从版本字符串（如 "2.7"、"v2.7"、"2.7.1"）解析出可比较的数字元组。
    无法解析时返回 None。
    """
    m = re.search(r"(\d+(?:\.\d+)*)", str(text))
    if not m:
        return None
    parts = [int(x) for x in m.group(1).split(".")]
    # 补齐到相同长度方便比较
    while len(parts) < 3:
        parts.append(0)
    return tuple(parts[:3])


def is_newer(latest_tag, current_version):
    """
    判断 GitHub 最新版本是否比当前版本新。
    :param latest_tag: 远端最新标签（如 "v2.8"）
    :param current_version: 当前版本号（如 "2.7"）
    :return: 有新版返回 True；无法判断返回 False
    """
    latest = parse_version(latest_tag)
    cur = parse_version(current_version)
    if latest is None or cur is None:
        return False
    return latest > cur


class UpdateCheckWorker(QThread):
    """
    后台检查更新线程。
    """

    # 检查完成：携带 (最新版本号, 是否需要更新, 更新说明, 下载地址)
    checked = pyqtSignal(str, bool, str, str)
    # 检查失败（离线等）
    failed = pyqtSignal(str)

    def __init__(self, parent=None):
        """初始化。"""
        super().__init__(parent)
        self._current_version = VERSION

    def run(self):
        """线程入口：查询 GitHub 最新 Release。"""
        try:
            import requests
            resp = requests.get(GITHUB_LATEST_API, timeout=15,
                                headers={"User-Agent": "AIDebate-Updater"})
            if resp.status_code != 200:
                self.failed.emit(f"服务器返回状态 {resp.status_code}")
                return
            data = resp.json()
            tag = data.get("tag_name", "")
            name = data.get("name", tag)
            body = data.get("body", "")
            # 下载地址：优先取第一个 exe 资产，否则跳转 Release 页
            assets = data.get("assets", [])
            download_url = next(
                (a["browser_download_url"] for a in assets
                 if a["name"].lower().endswith((".exe", ".zip"))),
                data.get("html_url", ""))
            need = is_newer(tag, self._current_version)
            self.checked.emit(tag, need, body or "", download_url)
        except Exception as exc:
            self.failed.emit(str(exc))
            logger.info(f"检查更新失败: {exc}")
