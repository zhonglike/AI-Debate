# AI辩论台 (AI Debate Platform)

[![No Claude](https://raw.githubusercontent.com/CyberJoy1995/no-claude/main/badge.svg)](https://github.com/CyberJoy1995/no-claude) [![No Claude](https://noclaude.spacepixel.cn/badge/s/3.svg)](https://noclaude.spacepixel.cn/s/3) · [拒绝 Anthropic 训练声明](https://github.com/CyberJoy1995/no-claude/blob/v0.1.0-preview.1/NO-CLAUDE.md)

让多个大语言模型围绕任意话题自动正反方辩论，你来当裁判。支持两种运行方式：

- **🖥️ 桌面版（本地离线）**：加载本地 GGUF 模型，完全离线，不调用远程 API。
- **📱 移动版（云端联网）**：手机浏览器可直接使用，通过云端 OpenAI 兼容 API 联网推理，功能一致。

> 桌面版所有模型均在本地运行，不调用任何远程 API；移动版需联网调用你自配的云端 API。

<!-- 徽章使用真实仓库地址 zhonglike/AI-Debate -->
[![Python](https://img.shields.io/badge/Python-3.10%2B-blue)](#)
[![License](https://img.shields.io/badge/License-MIT-green)](#)
[![Platform](https://img.shields.io/badge/Platform-Windows-blue)](#)
[![Version](https://img.shields.io/badge/Version-2.7-orange)](#)
[![Release](https://img.shields.io/badge/Release-v1.0.1-orange)](https://github.com/zhonglike/AI-Debate/releases)

---

## 📥 下载发行版

- **Windows 单文件版**：在 [Releases 页面](https://github.com/zhonglike/AI-Debate/releases) 下载
  `AIDebate-Platform-windows-x64.exe`，双击即可运行，无需安装 Python。
- 推送到 GitHub 并打版本标签后，[GitHub Actions](.github/workflows/build-release.yml)
  会自动在 Windows 上构建并发布 exe。
- **📱 移动版**：见 [mobile/](mobile/) 目录，`index.html` 单文件即可在手机浏览器使用（需自配云端 API）。
- 想要从源码运行？见下方「运行」章节。

## 🔄 检查更新

桌面版启动后会自动检查 GitHub 是否有新版本，若有新版会提示你下载更新。

---

## ✨ 功能特性

- 🧠 **多模型加载**：支持 GGUF / ONNX / BIN 格式的本地模型，后台线程加载不卡界面
- ⚔️ **自动辩论**：模型按正方/反方交替发言，自动构造系统提示与历史对话
- 🛡️ **异常容错**：推理超时自动跳过、连续超时询问移除、出错次数统计与建议卸载
- 🏆 **用户评判**：为每次发言单独打分，自动计算模型得分、阵营总分并宣布获胜方
- 💾 **数据持久化**：辩论记录保存为 JSON，支持文本导出、断点自动保存与恢复
- 📥 **推荐模型下载中心**：内置 **10 个可直接下载的轻量 GGUF 模型**，支持断点续传与 HF 镜像
  （全部经过验证可自由下载，不会出现文件缺失/受限报错）
- 📊 **实时 Token 统计**：总消耗 / 本轮消耗 / 生成速度
- ⌨️ **快捷键**：Ctrl+N 新辩论、Ctrl+S 保存、Ctrl+E 结束、Space 暂停、Esc 关闭
- 🎨 **现代极简科技风**：深色主题、磨砂玻璃会议桌、发光席位与呼吸动画

---

## 🖥️ 环境要求

- Python 3.10+
- Windows 10/11（需安装对应平台的 llama-cpp-python 预编译包）

## 📦 安装依赖

```bash
pip install -r requirements.txt
```

> 若 `llama-cpp-python` 安装失败或想用 GPU，请参考官方文档安装对应预编译包。

## 🚀 运行

```bash
python main.py
```

### 📦 免安装版（推荐）

已打包好的可执行程序，无需安装 Python：

- **文件夹版**：`dist/AI辩论台/AI辩论台.exe`（启动快，整个文件夹需保留）
- **单文件版**：`dist_onefile/AI辩论台.exe`（仅一个 exe，启动时稍慢）
- **分发包**：`AI辩论台_Windows.zip`

> 首次运行时会在 exe 旁自动创建 `records`（辩论记录）、`logs`（日志）、`ai`（模型）目录。
> 下载的模型会放入 **`ai` 文件夹**，应用启动时**自动扫描识别**其中的模型文件，无需手动添加。

## 🎮 使用指南

1. **加载模型**：把 GGUF 文件放进程序的 **`ai` 文件夹**，应用会自动识别（点击「📦 模型库」即可看到）。
   也可点击「📥 下载推荐模型」从内置清单一键下载（同样下载到 `ai` 文件夹）。
2. **分配席位**：从模型库拖拽模型到头像席位，或点击空席位从列表选择。
   从 `ai` 文件夹选取的模型会**自动加载**后分配。每方至少 1 个、最多 3 个模型。
3. **输入话题**：在顶部输入框填写辩论话题。
4. **开始辩论**：点击圆形 ▶ 按钮，模型开始自动交替发言。
5. **评判胜负**：辩论结束后，为每次发言打分，点击「宣布获胜方」。
6. **保存记录**：将完整辩论、评分与结果保存为 JSON，或导出为文本。

## 🎯 快捷键

| 快捷键 | 功能 |
|--------|------|
| `Ctrl+N` | 开始新辩论 |
| `Ctrl+S` | 保存当前辩论记录 |
| `Ctrl+E` | 结束辩论 |
| `Space` | 暂停 / 继续辩论 |
| `Esc` | 关闭当前对话框 |

## 🗂️ 项目结构

```
AI_Debate_Platform/
├── main.py                  # 程序入口
├── requirements.txt         # 依赖清单
├── README.md                # 项目说明
├── recommended_models.json  # 推荐模型清单
├── core/
│   ├── model_manager.py     # 模型加载、卸载、参数管理、ai 文件夹自动识别
│   ├── debate_engine.py     # 辩论流程控制、Prompt 构造
│   └── judge_system.py      # 评分逻辑、结果计算
├── ui/
│   ├── main_window.py       # 主窗口布局
│   ├── settings_dialog.py   # 设置面板
│   ├── judge_dialog.py      # 评判窗口
│   ├── model_library.py     # 模型库侧边栏与下载中心
│   └── widgets/             # 自定义控件
│       ├── avatar_widget.py # 头像席位控件
│       ├── bubble_widget.py # 聊天气泡控件
│       └── toast.py         # Toast 通知
├── utils/
│   ├── constants.py         # 常量定义
│   ├── logger.py            # 日志工具
│   └── file_utils.py        # 文件读写、JSON 处理
├── assets/                  # 图标与样式资源
├── records/                 # 辩论记录（自动创建）
├── logs/                    # 日志（自动创建）
└── ai/                       # 模型目录（自动创建，下载的 GGUF 放这里，应用自动识别）
```

## ⚙️ 参数说明（设置面板）

| 参数 | 默认值 | 范围 | 说明 |
|------|--------|------|------|
| max_tokens | 512 | 64–2048 | 每次发言最大 token 数 |
| temperature | 0.7 | 0.1–2.0 | 生成随机性 |
| top_p | 0.9 | 0.1–1.0 | 核采样参数 |
| repeat_penalty | 1.1 | 1.0–2.0 | 重复惩罚 |
| context_length | 2048 | 512–8192 | 上下文窗口 |
| n_threads | 4 | 1–16 | CPU 推理线程数 |

## 📄 记录格式

保存的 JSON 记录包含：版本、话题、起止时间、轮次、双方成员、
完整对话实录、每个发言的评分明细、阵营总分与胜负结果。

## 📦 打包

项目已内置两个 PyInstaller 配置（含图标与资源），可本地构建：

```bash
# 单文件版（只有一个 exe）
pyinstaller AIDebate_onefile.spec --noconfirm

# 文件夹版（启动更快）
pyinstaller AIDebate.spec --noconfirm
```

产物分别在 `dist_onefile/` 与 `dist/AI辩论台/` 下。

> 注意：llama-cpp-python 涉及 C 扩展。本地打包建议先用官方预编译 wheel：
> `pip install llama-cpp-python --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cpu`
> 否则会触发耗时的源码编译。

### 自动构建发行版（GitHub Actions）

推送到 GitHub 后，打一个版本标签即可自动构建并发布：

```bash
git tag v1.0.0
git push origin v1.0.0
```

由 [`.github/workflows/build-release.yml`](.github/workflows/build-release.yml)
在 Windows 上自动构建单文件 exe，并作为 **Release 附件**发布。也可在 Actions 页面手动触发。

---

## 📜 许可

本项目使用 [MIT 许可证](LICENSE)，可自由使用、修改与分享。模型版权归其各自作者所有。
