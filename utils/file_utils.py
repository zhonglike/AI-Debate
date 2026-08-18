# -*- coding: utf-8 -*-
"""
utils/file_utils.py
文件读写与 JSON 处理工具模块：提供记录保存、加载、文本导出等通用方法。
"""

import os
import json
import datetime

from utils.constants import RECORDS_DIR, AUTOSAVE_FILE


def ensure_dir(path):
    """确保目录存在，若不存在则递归创建。"""
    if not os.path.exists(path):
        try:
            os.makedirs(path, exist_ok=True)
        except OSError:
            pass


def save_json(data, path):
    """
    将数据保存为 JSON 文件。
    :param data: 可序列化数据
    :param path: 目标文件路径
    :return: 是否成功
    """
    try:
        ensure_dir(os.path.dirname(path) or ".")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        return True
    except Exception:
        return False


def load_json(path, default=None):
    """
    从 JSON 文件读取数据。
    :param path: 文件路径
    :param default: 读取失败时的默认值
    """
    if default is None:
        default = {}
    try:
        if not os.path.exists(path):
            return default
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def build_record_filename(topic):
    """
    构造辩论记录文件名：辩论记录_{话题}_{日期时间}.json
    话题中不合法的文件名字符会被替换为下划线。
    """
    safe_topic = "".join(
        c if (c.isalnum() or c in "-_ ") else "_" for c in topic
    ).strip()
    if len(safe_topic) > 30:
        safe_topic = safe_topic[:30]
    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    return os.path.join(RECORDS_DIR, f"辩论记录_{safe_topic}_{timestamp}.json")


def save_record(data):
    """
    保存完整辩论记录到 records 目录。
    :param data: 记录数据字典
    :return: 保存的文件路径，失败返回 None
    """
    topic = data.get("topic", "未知话题")
    path = build_record_filename(topic)
    if save_json(data, path):
        return path
    return None


def save_autosave(data):
    """保存自动备份文件（每轮辩论结束时调用）。"""
    return save_json(data, AUTOSAVE_FILE)


def load_autosave():
    """读取自动备份文件，不存在时返回 None。"""
    if not os.path.exists(AUTOSAVE_FILE):
        return None
    return load_json(AUTOSAVE_FILE)


def clear_autosave():
    """删除自动备份文件。"""
    try:
        if os.path.exists(AUTOSAVE_FILE):
            os.remove(AUTOSAVE_FILE)
    except OSError:
        pass


def export_record_to_text(data):
    """
    将辩论记录导出为纯文本。
    :param data: 记录数据字典
    :return: 文本字符串（UTF-8，LF 换行）
    """
    lines = []
    lines.append(f"辩论话题：{data.get('topic', '')}")
    lines.append(f"开始时间：{data.get('start_time', '')}")
    lines.append(f"结束时间：{data.get('end_time', '')}")
    lines.append(f"实际轮次：{data.get('actual_rounds', 0)}")
    lines.append("")

    teams = data.get("teams", {})
    lines.append("【正方成员】")
    for m in teams.get("pro", {}).get("members", []):
        lines.append(f"  {m.get('model_name', '')}（{m.get('params', '未知')}）")
    lines.append("【反方成员】")
    for m in teams.get("con", {}).get("members", []):
        lines.append(f"  {m.get('model_name', '')}（{m.get('params', '未知')}）")
    lines.append("")

    lines.append("【辩论实录】")
    for d in data.get("dialogues", []):
        team = "正方" if d.get("team") == "pro" else "反方"
        lines.append(f"[{d.get('timestamp', '')}] {team}{d.get('slot', '')}号 "
                     f"{d.get('model_name', '')}（第{d.get('round', 0)}轮）:")
        lines.append(f"  {d.get('content', '')}")
        lines.append("")

    scores = data.get("scores", {})
    winner = scores.get("winner", "")
    winner_txt = {"pro": "正方", "con": "反方"}.get(winner, "平局")
    lines.append("=" * 30)
    lines.append(f"获胜方：{winner_txt}")
    lines.append(f"正方总分：{scores.get('pro', {}).get('average', 0)}"
                 f" vs 反方总分：{scores.get('con', {}).get('average', 0)}")
    return "\n".join(lines)


def export_record_to_text_file(data, path):
    """将记录导出为 UTF-8 / LF 换行的文本文件。"""
    text = export_record_to_text(data)
    try:
        ensure_dir(os.path.dirname(path) or ".")
        # newline="" 防止 Windows 把 \n 转成 \r\n，保证 LF
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(text)
        return True
    except Exception:
        return False
