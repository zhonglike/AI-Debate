# -*- coding: utf-8 -*-
"""
core/debate_engine.py
辩论流程控制与 Prompt 构造模块。

职责：
1. 依据席位分配构造每一轮的发言顺序（正方/反方交替）。
2. 为每个模型构造完整 prompt（系统提示 + 历史对话 + 当前轮到）。
3. 在后台线程执行模型推理，处理超时、出错、连续超时移除等异常。
4. 维护辩论状态，触发自动保存与结果收集。
"""

import time
import datetime

from PyQt5.QtCore import QObject, QThread, pyqtSignal, QTimer

from utils.constants import (
    TEAM_PRO, TEAM_CON, TEAM_NAMES, TEAM_COLORS,
    SPEECH_TIMEOUT, MAX_TIMEOUT_STRIKES, MAX_ERROR_STRIKES,
    DEFAULT_MAX_ROUNDS, SPEECH_MAX_CHARS,
)
from utils.file_utils import save_autosave
from utils.logger import logger


class SpeechWorker(QThread):
    """
    单次模型发言工作线程。
    在后台线程中调用模型推理，避免阻塞 UI。
    """

    # 生成成功：携带 (内容, token数, 耗时秒)
    succeeded = pyqtSignal(str, int, float)
    # 生成出错：携带错误信息
    failed = pyqtSignal(str)

    def __init__(self, manager, path, prompt, params, parent=None):
        """初始化发言线程。"""
        super().__init__(parent)
        self._manager = manager
        self._path = path
        self._prompt = prompt
        self._params = params
        self._start = time.time()
        self._cancelled = False

    def cancel(self):
        """标记取消（结果将被丢弃）。"""
        self._cancelled = True

    def is_cancelled(self):
        """判断是否已被取消。"""
        return self._cancelled

    def run(self):
        """线程入口：执行文本生成。"""
        try:
            text, tokens = self._manager.generate(
                self._path, self._prompt, self._params)
            elapsed = time.time() - self._start
            if not self._cancelled:
                self.succeeded.emit(text, tokens, elapsed)
        except Exception as exc:
            if not self._cancelled:
                self.failed.emit(str(exc))


class DebateEngine(QObject):
    """
    辩论引擎。
    通过信号与 UI 解耦，UI 只负责监听信号更新界面。
    """

    # 新的发言条目：携带 dialogue dict
    dialogue_emitted = pyqtSignal(dict)
    # 系统消息：携带 (消息文本, 颜色)
    system_message = pyqtSignal(str, str)
    # 轮次变更：携带当前轮次
    round_changed = pyqtSignal(int)
    # 模型进入思考状态：携带 (路径)
    model_thinking = pyqtSignal(str)
    # 模型开始发言：携带 (路径)
    model_speaking = pyqtSignal(str)
    # 模型发言结束
    model_done = pyqtSignal(str)
    # 成员被移除：携带 (模型名)
    member_removed = pyqtSignal(str)
    # 辩论结束：携带最终记录数据字典
    debate_finished = pyqtSignal(dict)
    # token 统计：携带 (总token, 当前轮token, 每秒token)
    token_stats = pyqtSignal(int, int, float)
    # 询问是否移除连续超时模型：携带 (模型名, 回调)
    confirm_remove_requested = pyqtSignal(str, object)

    def __init__(self, model_manager, parent=None):
        """初始化辩论引擎。"""
        super().__init__(parent)
        self._manager = model_manager

        # 辩论配置
        self._topic = ""
        self._teams = {TEAM_PRO: [], TEAM_CON: []}  # 席位 -> dict
        self._max_rounds = DEFAULT_MAX_ROUNDS

        # 运行状态
        self._running = False
        self._paused = False
        self._stop_requested = False
        self._current_round = 0
        self._turn_index = 0

        # 数据
        self._dialogues = []
        self._start_time = None
        self._end_time = None

        # 统计
        self._total_tokens = 0
        self._round_tokens = 0
        self._round_start_time = None

        # 异常计数：path -> 超时次数 / 出错次数
        self._timeout_strikes = {}
        self._error_strikes = {}
        # 等待用户确认移除的挂起模型
        self._pending_removal = None

        # 当前说话线程
        self._worker = None
        self._timeout_timer = None
        self._current_path = None

    # ------------------------------------------------------------------
    # 状态查询
    # ------------------------------------------------------------------
    def is_running(self):
        """判断辩论是否进行中。"""
        return self._running

    def is_paused(self):
        """判断辩论是否已暂停。"""
        return self._paused

    def get_round(self):
        """返回当前轮次。"""
        return self._current_round

    def get_dialogues(self):
        """返回当前对话记录副本。"""
        return list(self._dialogues)

    def get_teams(self):
        """返回当前阵营配置副本。"""
        return {TEAM_PRO: list(self._teams[TEAM_PRO]),
                TEAM_CON: list(self._teams[TEAM_CON])}

    def get_topic(self):
        """返回辩论话题。"""
        return self._topic

    def get_tokens(self):
        """返回当前 token 统计。"""
        return self._total_tokens, self._round_tokens

    # ------------------------------------------------------------------
    # 开始 / 暂停 / 停止
    # ------------------------------------------------------------------
    def start(self, topic, pro_team, con_team, max_rounds):
        """
        开始一场辩论。
        :param topic: 话题（必填）
        :param pro_team: 正方席位列表 [{"path","name","slot"},...]
        :param con_team: 反方席位列表
        :param max_rounds: 最大轮次
        """
        self._topic = topic
        self._teams = {TEAM_PRO: list(pro_team), TEAM_CON: list(con_team)}
        self._max_rounds = max(1, int(max_rounds))
        self._running = True
        self._paused = False
        self._stop_requested = False
        self._current_round = 0
        self._turn_index = 0
        self._dialogues = []
        self._start_time = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self._end_time = None
        self._total_tokens = 0
        self._round_tokens = 0
        self._timeout_strikes = {}
        self._error_strikes = {}
        self._pending_removal = None

        self._emit_token_stats()
        # 进入第一轮
        self._begin_round()

    def pause(self):
        """暂停辩论（当前发言完成后再停下）。"""
        if self._running:
            self._paused = True

    def resume(self):
        """继续辩论。"""
        if self._running and self._paused:
            self._paused = False
            self._start_next()

    def request_stop(self):
        """请求结束辩论（正在进行的发言会被取消）。"""
        self._stop_requested = True
        if self._worker is not None:
            self._worker.cancel()
        if self._timeout_timer is not None:
            self._timeout_timer.stop()
        self._finish_debate()

    # ------------------------------------------------------------------
    # 内部流程控制
    # ------------------------------------------------------------------
    def _active_members(self, team):
        """返回某阵营仍在席的成员列表。"""
        return [m for m in self._teams[team] if m.get("active", True)]

    def _begin_round(self):
        """开始新一轮。"""
        # 检查是否达到最大轮次
        if self._current_round >= self._max_rounds:
            self._finish_debate()
            return
        self._current_round += 1
        self._round_tokens = 0
        self._round_start_time = time.time()
        self._turn_index = 0
        self.round_changed.emit(self._current_round)
        logger.info(f"=== 第 {self._current_round} 轮开始 ===")
        self._process_round()

    def _build_round_plan(self):
        """
        构造当前轮的发言计划（交替顺序）。
        规则：轮内发言对数为双方活跃成员数的较大值；
        成员不足的一方按顺序循环复用，保证交替。
        返回 [(team, member), ...] 的有序列表。
        """
        pro = self._active_members(TEAM_PRO)
        con = self._active_members(TEAM_CON)
        if not pro or not con:
            return []
        pairs = max(len(pro), len(con))
        plan = []
        for i in range(pairs):
            if pro:
                plan.append((TEAM_PRO, pro[i % len(pro)]))
            if con:
                plan.append((TEAM_CON, con[i % len(con)]))
        return plan

    def _process_round(self):
        """处理当前轮。"""
        # 暂停时不自动推进（由 resume 触发）
        if self._paused:
            return
        if self._stop_requested:
            self._finish_debate()
            return

        plan = self._build_round_plan()
        if not plan:
            # 某一方已空，自动判负
            self._finish_debate()
            return

        if self._turn_index >= len(plan):
            # 本轮全部发言完毕
            self._round_complete()
            return

        team, member = plan[self._turn_index]
        self._speak(team, member)

    def _speak(self, team, member):
        """安排一个成员发言。"""
        path = member["path"]
        name = member.get("name", path)
        slot = member.get("slot", 1)
        self._current_path = path
        self._manager.set_model_busy(path, True)
        self.model_thinking.emit(path)

        # 构造 prompt
        prompt = self._build_prompt(team, name)
        params = {"max_tokens": int(self._manager.get_params()["max_tokens"])}

        # 启动发言线程
        self._worker = SpeechWorker(
            self._manager, path, prompt, params, parent=self)
        self._worker.succeeded.connect(self._on_speech_success)
        self._worker.failed.connect(self._on_speech_failed)

        # 超时定时器
        self._timeout_timer = QTimer(self)
        self._timeout_timer.setSingleShot(True)
        self._timeout_timer.timeout.connect(
            lambda: self._on_speech_timeout(name))
        self._timeout_timer.start(SPEECH_TIMEOUT * 1000)

        self._worker.start()

    def _on_speech_success(self, content, tokens, elapsed):
        """发言成功回调。"""
        self._stop_timeout_timer()
        if self._stop_requested:
            self._finish_debate()
            return
        if self._current_path is None:
            return
        path = self._current_path
        team, member = self._find_member_by_path(path)
        name = member.get("name", path) if member else path
        slot = member.get("slot", 1) if member else 1

        # 统计 token
        self._total_tokens += tokens
        self._round_tokens += tokens
        elapsed_sec = max(elapsed, 0.01)
        tps = self._total_tokens / elapsed_sec if elapsed_sec > 0 else 0

        # 记录发言
        content = content.strip()
        if len(content) > SPEECH_MAX_CHARS * 4:
            content = content[: SPEECH_MAX_CHARS * 4]
        dialogue = {
            "round": self._current_round,
            "turn": self._turn_index + 1,
            "team": team,
            "slot": slot,
            "model_name": name,
            "content": content,
            "timestamp": datetime.datetime.now().strftime("%H:%M:%S"),
        }
        self._dialogues.append(dialogue)
        self.dialogue_emitted.emit(dialogue)
        self._emit_token_stats(tps)

        self._manager.set_model_busy(path, False)
        self.model_speaking.emit(path)
        QTimer.singleShot(600, lambda p=path: self.model_done.emit(p))

        self._finish_turn()
        # 延迟触发下一回合，让 UI 有时间刷新
        QTimer.singleShot(300, self._start_next)

    def _on_speech_failed(self, error):
        """发言出错回调。"""
        self._stop_timeout_timer()
        if self._stop_requested:
            self._finish_debate()
            return
        if self._current_path is None:
            return
        path = self._current_path
        member = self._find_member_by_path(path)
        name = member.get("name", path) if member else path

        # 记录错误次数
        self._error_strikes[path] = self._error_strikes.get(path, 0) + 1
        self._timeout_strikes[path] = 0
        self.system_message.emit(
            f"{name} 推理出错：{error}", TEAM_COLORS.get(TEAM_CON, "#EF4444"))
        logger.error(f"模型 {name} 推理出错: {error}")

        self._manager.set_model_busy(path, False)
        self.model_done.emit(path)

        if self._error_strikes[path] >= MAX_ERROR_STRIKES:
            self.system_message.emit(
                f"警告：{name} 已连续出错 {MAX_ERROR_STRIKES} 次，建议卸载该模型。",
                "#F59E0B")

        self._finish_turn()
        QTimer.singleShot(300, self._start_next)

    def _on_speech_timeout(self, name):
        """发言超时回调。"""
        if self._worker is not None:
            self._worker.cancel()
        if self._current_path is None:
            return
        path = self._current_path
        self._manager.set_model_busy(path, False)

        # 记录超时次数
        self._timeout_strikes[path] = self._timeout_strikes.get(path, 0) + 1
        self._error_strikes[path] = 0
        self.system_message.emit(
            f"{name} 超时未响应，已跳过本轮", "#9CA3AF")
        logger.info(f"{name} 本轮超时，已跳过")
        self.model_done.emit(path)

        # 连续超时达到阈值，请求确认是否移除
        if self._timeout_strikes[path] >= MAX_TIMEOUT_STRIKES:
            self._pending_removal = path
            # 使用信号通知 UI 弹窗，并传入回调
            self.confirm_remove_requested.emit(
                name, lambda keep: self._on_remove_decision(path, name, keep))
        else:
            self._finish_turn()
            QTimer.singleShot(300, self._start_next)

    def _on_remove_decision(self, path, name, keep):
        """
        处理用户对连续超时模型的移除决定。
        :param keep: True 保留，False 移除
        """
        self._pending_removal = None
        if keep:
            # 保留但不清零（提示词要求计数器不清零）
            self.system_message.emit(f"{name} 被保留，继续参与辩论。", "#9CA3AF")
        else:
            self._remove_member(path, name)
        self._finish_turn()
        QTimer.singleShot(300, self._start_next)

    def _remove_member(self, path, name):
        """将某成员移出辩论。"""
        for team_key in (TEAM_PRO, TEAM_CON):
            for m in self._teams[team_key]:
                if m.get("path") == path:
                    m["active"] = False
        self.system_message.emit(f"{name} 已被移出辩论。", "#9CA3AF")
        self.member_removed.emit(name)
        logger.info(f"{name} 已移出辩论")

    def _find_member_by_path(self, path):
        """根据路径查找成员所属阵营及成员信息。"""
        for team_key in (TEAM_PRO, TEAM_CON):
            for m in self._teams[team_key]:
                if m.get("path") == path:
                    return team_key, m
        return TEAM_PRO, None

    def _finish_turn(self):
        """推进当前轮次的下一位发言者。"""
        self._turn_index += 1
        self._current_path = None

    def _start_next(self):
        """开始下一位发言者。"""
        if self._stop_requested:
            self._finish_debate()
            return
        if self._paused:
            return
        self._process_round()

    def _round_complete(self):
        """本轮结束，自动保存并进入下一轮。"""
        # 自动保存当前进度
        self._save_autosave()
        self._begin_round()

    def _save_autosave(self):
        """将当前辩论进度写入自动保存文件。"""
        data = self._build_record_data(winner=None)
        save_autosave(data)

    # ------------------------------------------------------------------
    # Prompt 构造
    # ------------------------------------------------------------------
    def _build_prompt(self, team, my_name):
        """
        为指定阵营的模型构造完整 prompt。
        :param team: 阵营（pro/con）
        :param my_name: 当前发言模型名称
        """
        team_name = TEAM_NAMES[team]
        # 队友（同阵营除自己外）
        teammates = [m.get("name") for m in self._teams[team]
                     if m.get("active", True)
                     and m.get("name") != my_name]
        # 对手（对方阵营所有活跃成员）
        opponent_team = TEAM_CON if team == TEAM_PRO else TEAM_PRO
        opponents = [m.get("name") for m in self._teams[opponent_team]
                     if m.get("active", True)]

        system_prompt = (
            "[系统提示]\n"
            f"你是一位专业的辩论选手。你所在的阵营是{team_name}。\n"
            f"你的队友有：{('、'.join(teammates)) if teammates else '无'}\n"
            f"你的对手有：{('、'.join(opponents)) if opponents else '无'}\n"
            f"当前辩论话题：{self._topic}\n"
            "辩论规则：\n"
            "1. 你必须围绕话题展开论述，不得偏离主题\n"
            "2. 你可以反驳对方的观点，也可以支持或补充己方队友的观点\n"
            f"3. 每次发言控制在{SPEECH_MAX_CHARS}字以内\n"
            "4. 保持礼貌和理性，禁止人身攻击\n"
            "5. 用中文发言\n"
        )

        # 拼接历史对话（保留最近，受上下文窗口限制）
        history = self._build_history(team)
        turn_prompt = f"[当前轮到]\n请{my_name}（{team_name}）发言：\n"
        return system_prompt + "\n[历史对话]\n" + history + "\n" + turn_prompt

    def _build_history(self, current_team):
        """
        拼接历史对话，格式为「模型名称 (阵营): 发言内容」。
        根据 context_length 动态截断，保留最近且不超预算的对话。
        """
        if not self._dialogues:
            return "（本场辩论刚开始，暂无历史对话）"

        context_length = int(self._manager.get_params()["context_length"])
        max_tokens = int(self._manager.get_params()["max_tokens"])
        # 为系统提示与回复保留 token 预算，剩余用于历史
        # 粗略估算：每字约 1 token
        budget_chars = max(200, (context_length - max_tokens) * 2)
        lines = []
        total_chars = 0
        # 从最新往旧遍历，拼装后反转
        for d in reversed(self._dialogues):
            team_name = TEAM_NAMES[d["team"]]
            line = f"{d['model_name']} ({team_name}): {d['content']}"
            line_len = len(line) + 1
            if total_chars + line_len > budget_chars and lines:
                break
            lines.append(line)
            total_chars += line_len
        return "\n".join(reversed(lines))

    # ------------------------------------------------------------------
    # 结果与统计
    # ------------------------------------------------------------------
    def _emit_token_stats(self, tps=0):
        """发送 token 统计信号。"""
        self.token_stats.emit(self._total_tokens, self._round_tokens, tps)

    def _stop_timeout_timer(self):
        """停止超时定时器。"""
        if self._timeout_timer is not None:
            try:
                self._timeout_timer.stop()
            except Exception:
                pass
            self._timeout_timer = None

    def _finish_debate(self):
        """结束辩论并收集结果。"""
        if not self._running:
            return
        self._running = False
        self._paused = False
        self._stop_timeout_timer()
        if self._worker is not None:
            self._worker.cancel()
        if self._current_path is not None:
            self._manager.set_model_busy(self._current_path, False)
            self._current_path = None
        self._end_time = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        data = self._build_record_data(winner=None)
        self.debate_finished.emit(data)
        logger.info("辩论结束")

    def _build_record_data(self, winner):
        """
        构造辩论记录数据（JSON 结构，符合第八章节格式）。
        :param winner: 胜方阵营；None 表示未知（由评判系统决定）
        """
        pro_members = [m for m in self._teams[TEAM_PRO]]
        con_members = [m for m in self._teams[TEAM_CON]]
        return {
            "version": "1.0",
            "topic": self._topic,
            "start_time": self._start_time,
            "end_time": self._end_time or "",
            "max_rounds": self._max_rounds,
            "actual_rounds": self._current_round,
            "teams": {
                "pro": {"members": [
                    {"slot": m.get("slot", 1),
                     "model_name": m.get("name", ""),
                     "params": m.get("params", "未知")} for m in pro_members
                ]},
                "con": {"members": [
                    {"slot": m.get("slot", 1),
                     "model_name": m.get("name", ""),
                     "params": m.get("params", "未知")} for m in con_members
                ]},
            },
            "dialogues": self._dialogues,
            "scores": {
                "pro": {"average": 0, "members": []},
                "con": {"average": 0, "members": []},
                "winner": winner,
            },
            "stats": {
                "total_tokens": self._total_tokens,
            },
        }
