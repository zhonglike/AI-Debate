# -*- coding: utf-8 -*-
"""
core/__init__.py
核心逻辑包初始化模块。
"""

from core.model_manager import ModelManager, is_llama_available
from core.debate_engine import DebateEngine
from core.judge_system import JudgeSystem

__all__ = ["ModelManager", "DebateEngine", "JudgeSystem", "is_llama_available"]
