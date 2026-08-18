# -*- coding: utf-8 -*-
"""
core/judge_system.py
用户评判系统的评分逻辑与结果计算模块。

职责：
1. 从辩论记录中提取每个模型的发言清单。
2. 汇总用户对各次发言的评分，计算模型得分与阵营总分。
3. 判定获胜方。
"""

from utils.constants import TEAM_PRO, TEAM_CON, TEAM_NAMES


class JudgeSystem:
    """评判系统：负责发言归类与得分计算。"""

    def collect_speeches(self, record):
        """
        从辩论记录中提取每个阵营每个模型的发言。
        :param record: 记录数据字典
        :return: {team: {model_name: [dialogue, ...], ...}, ...}
        """
        result = {TEAM_PRO: {}, TEAM_CON: {}}
        for d in record.get("dialogues", []):
            team = d.get("team")
            if team not in result:
                continue
            name = d.get("model_name", "未知模型")
            result[team].setdefault(name, []).append(d)
        return result

    def get_member_meta(self, record):
        """
        提取各阵营成员的元信息（顺序、slot）。
        :return: {team: [{"model_name","slot","params"}, ...]}
        """
        result = {TEAM_PRO: [], TEAM_CON: []}
        teams = record.get("teams", {})
        for team_key in (TEAM_PRO, TEAM_CON):
            for m in teams.get(team_key, {}).get("members", []):
                result[team_key].append({
                    "model_name": m.get("model_name", ""),
                    "slot": m.get("slot", 1),
                    "params": m.get("params", "未知"),
                })
        return result

    def compute_result(self, record, ratings):
        """
        根据评分计算最终结果。
        :param record: 记录数据字典
        :param ratings: {dialogue_id: score}，dialogue_id 为对话在列表中的下标
        :return: 结果字典 {pro:{...}, con:{...}, winner}
        """
        dialogues = record.get("dialogues", [])
        speeches = self.collect_speeches(record)
        members_meta = self.get_member_meta(record)

        def team_result(team_key):
            """计算单个阵营的评分结果。"""
            members = []
            # 按 meta 中成员顺序排列，保证展示稳定
            for meta in members_meta[team_key]:
                name = meta["model_name"]
                speeches_for_model = speeches[team_key].get(name, [])
                # 该模型所有发言的评分
                detail_scores = []
                for d in speeches_for_model:
                    idx = dialogues.index(d)
                    score = ratings.get(idx, 0)
                    detail_scores.append(score)
                # 模型得分 = 已评分发言的平均值；若无评分则取已评分的均，若无任何发言则0
                scored = [s for s in detail_scores if s > 0]
                model_score = (sum(scored) / len(scored)) if scored else 0
                members.append({
                    "model_name": name,
                    "slot": meta["slot"],
                    "params": meta["params"],
                    "score": round(model_score, 2),
                    "details": detail_scores,
                })
            # 阵营总分 = 所有模型得分的平均值
            if members:
                average = sum(m["score"] for m in members) / len(members)
            else:
                average = 0
            return {"average": round(average, 2), "members": members}

        pro = team_result(TEAM_PRO)
        con = team_result(TEAM_CON)

        # 判定获胜方
        if pro["average"] > con["average"]:
            winner = TEAM_PRO
        elif con["average"] > pro["average"]:
            winner = TEAM_CON
        else:
            winner = None  # 平局

        return {
            "pro": pro,
            "con": con,
            "winner": winner,
        }

    def apply_to_record(self, record, result):
        """
        将计算结果写回记录数据，供保存使用。
        """
        record["scores"] = result
        return record
