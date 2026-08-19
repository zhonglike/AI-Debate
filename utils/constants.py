# -*- coding: utf-8 -*-
"""
utils/constants.py
常量定义模块：集中管理界面配色、默认参数、文件路径等全局常量，
保证各模块样式统一、易于维护。
"""

import os
import sys

# ----------------------------------------------------------------------
# 路径常量
# ----------------------------------------------------------------------
# 是否为 PyInstaller 打包运行环境
IS_FROZEN = bool(getattr(sys, "frozen", False))

if IS_FROZEN:
    # 打包后：
    #  - 可写数据目录（records/logs/models/settings.json）放在可执行文件旁
    #  - 只读资源（推荐模型清单、图标等）从 _MEIPASS 临时解压目录读取
    APP_DIR = os.path.dirname(os.path.abspath(sys.executable))
    RESOURCE_DIR = sys._MEIPASS
else:
    # 源码运行：程序根目录为本文件所在目录的上一级
    APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    RESOURCE_DIR = APP_DIR

# 记录保存目录
RECORDS_DIR = os.path.join(APP_DIR, "records")
# 日志保存目录
LOGS_DIR = os.path.join(APP_DIR, "logs")
# 模型存放目录（ai 文件夹，应用启动时自动扫描识别其中的模型文件）
MODELS_DIR = os.path.join(APP_DIR, "ai")
# 推荐模型清单文件（只读资源）
RECOMMENDED_MODELS_FILE = os.path.join(RESOURCE_DIR, "recommended_models.json")
# 用户设置文件
SETTINGS_FILE = os.path.join(APP_DIR, "settings.json")
# 自动保存临时文件
AUTOSAVE_FILE = os.path.join(APP_DIR, "autosave_temp.json")

# 确保必要的目录存在
for _d in (RECORDS_DIR, LOGS_DIR, MODELS_DIR):
    if not os.path.exists(_d):
        try:
            os.makedirs(_d, exist_ok=True)
        except OSError:
            pass

# ----------------------------------------------------------------------
# 窗口常量
# ----------------------------------------------------------------------
# 应用版本号
VERSION = "2.7-1"
# GitHub 仓库地址（用于检查更新）
GITHUB_REPO = "zhonglike/AI-Debate"
# 更新检查接口地址（GitHub 最新 Release）
GITHUB_LATEST_API = "https://api.github.com/repos/zhonglike/AI-Debate/releases/latest"

WINDOW_WIDTH = 1400
WINDOW_HEIGHT = 900
MIN_WIDTH = 1100
MIN_HEIGHT = 700
WINDOW_TITLE = f"AI辩论台 v{VERSION}"

# 顶部控制栏高度
TOP_BAR_HEIGHT = 80

# ----------------------------------------------------------------------
# 配色方案（米黄色暖色系，降低「AI 科技感」，更亲和）
# ----------------------------------------------------------------------
# 主背景色（暖米色）
COLOR_BG = "#F6F1E7"
# 主色调（暖陶土棕）
COLOR_PRIMARY = "#A97458"
# 正方（柔和的暖绿）
COLOR_PRO = "#6E9B77"
# 反方（暖陶土红）
COLOR_CON = "#C67A62"
# 输入框背景（浅暖米）
COLOR_INPUT_BG = "#EDE6D8"
# 底部区域背景（略深暖米）
COLOR_BOTTOM_BG = "#EFE9DC"
# 分割线颜色（暖灰棕）
COLOR_DIVIDER = "#D9CFBC"
# 文字颜色（浅色背景下用深暖棕，保证可读）
COLOR_TEXT = "#3E372F"
# 次要/占位文字（中暖棕灰）
COLOR_TEXT_DIM = "#8A7F6F"
# 彩色按钮上的文字（保持白色）
COLOR_BUTTON_TEXT = "#FFFFFF"
# 头像占位背景
COLOR_AVATAR_BG = "#DDD4C3"

# 头像光晕透明度
GLOW_IDLE_OPACITY = 0.3
GLOW_ACTIVE_OPACITY = 1.0

# ----------------------------------------------------------------------
# 字体
# ----------------------------------------------------------------------
FONT_FAMILIES = ["Microsoft YaHei UI", "PingFang SC", "sans-serif"]
FONT_SIZE = 14

# ----------------------------------------------------------------------
# 模型参数默认值（全局生效）
# ----------------------------------------------------------------------
DEFAULT_PARAMS = {
    "max_tokens": 512,          # 每次发言最大token数
    "temperature": 0.7,         # 随机性
    "top_p": 0.9,               # 核采样
    "repeat_penalty": 1.1,      # 重复惩罚
    "context_length": 2048,     # 上下文窗口
    "n_threads": 4,             # CPU线程数
}

# 参数取值范围
PARAM_RANGES = {
    "max_tokens": (64, 2048),
    "temperature": (0.1, 2.0),
    "top_p": (0.1, 1.0),
    "repeat_penalty": (1.0, 2.0),
    "context_length": (512, 8192),
    "n_threads": (1, 16),
}

# ----------------------------------------------------------------------
# 辩论相关常量
# ----------------------------------------------------------------------
DEFAULT_MAX_ROUNDS = 10        # 默认最大轮次
MAX_SEATS_PER_SIDE = 3         # 每方最多席位
MIN_MEMBERS_PER_SIDE = 1       # 每方最少成员
MAX_BUBBLES = 50               # 对话流最多保留气泡数
SPEECH_TIMEOUT = 30            # 模型单次推理超时（秒）
MAX_TIMEOUT_STRIKES = 3        # 连续超时达到该次数则询问是否移除
MAX_ERROR_STRIKES = 3          # 连续出错达到该次数则建议卸载
LOW_MEMORY_THRESHOLD_MB = 500  # 低内存警告阈值

# 发言长度上限（200字）
SPEECH_MAX_CHARS = 200

# ----------------------------------------------------------------------
# 评分范围
# ----------------------------------------------------------------------
SCORE_MIN = 1
SCORE_MAX = 10
SCORE_DEFAULT = 5

# 阵营标识
TEAM_PRO = "pro"
TEAM_CON = "con"
TEAM_NAMES = {TEAM_PRO: "正方", TEAM_CON: "反方"}
TEAM_COLORS = {TEAM_PRO: COLOR_PRO, TEAM_CON: COLOR_CON}
