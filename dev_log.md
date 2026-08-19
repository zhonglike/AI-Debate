# 开发日志 (dev_log.md)

记录「AI辩论台」开发进度。每次自主开发完成后更新，供用户下次查看。

---

## 开发阶段：核心功能全部完成

### 已实现功能

**模型管理模块 (`core/model_manager.py`)**
- ✅ 后台线程（QThread）加载 GGUF/ONNX/BIN 模型，不阻塞 UI
- ✅ 单例管理，防止同一模型文件重复加载
- ✅ 模型卸载与显式内存释放（del + gc.collect）
- ✅ 全局生成参数管理（max_tokens/temperature/top_p/repeat_penalty/context_length/n_threads）
- ✅ 模型名称/参数量智能提取，加载耗时统计

**辩论引擎 (`core/debate_engine.py`)**
- ✅ 正方/反方交替发言，成员数不足时循环复用保持交替
- ✅ 完整 Prompt 构造（系统提示 + 历史对话 + 当前轮到）
- ✅ 历史对话按 context_length 动态截断
- ✅ 30 秒超时跳过、连续 3 轮超时询问移除、出错次数统计
- ✅ 轮次自动保存、实时 Token 统计
- ✅ 暂停/继续/结束控制

**评判系统 (`core/judge_system.py`)**
- ✅ 按模型归类发言，逐条评分（1-10）
- ✅ 模型得分 = 已评分发言平均值，阵营总分 = 模型均分
- ✅ 自动判定获胜方（含平局）

**界面 (`ui/`)**
- ✅ 现代极简科技风深色主题，严格遵循配色规范
- ✅ 玻璃会议桌、垂直发光分割线、轮次悬浮标签
- ✅ 发光头像席位（空闲/思考/发言动画）与拖拽分配
- ✅ 聊天气泡对话流（正方右/反方左/系统灰），最多保留 50 条
- ✅ 模型库侧边栏、设置面板、评判窗口
- ✅ 推荐模型下载中心（断点续传、HF 镜像）
- ✅ Toast 通知、加载动画、键盘快捷键
- ✅ 自动保存恢复、记录保存/导出、结果横幅

### 测试情况
- ✅ 全部模块语法编译通过（py_compile）
- ✅ utils/core/ui 导入冒烟测试通过
- ✅ 评判系统评分与胜负判定逻辑测试通过
- ✅ 辩论引擎轮次规划（2v1 → P1,C1,P2,C1）与 Prompt 构造测试通过
- ✅ 完整辩论循环端到端测试通过（假模型，1 轮 4 次发言）
- ✅ 主窗口实例化、席位分配、开始按钮使能、新辩论重置测试通过
- ✅ 记录 JSON 结构校验通过（与第八章节格式一致），保存/文本导出测试通过
- ✅ llama-cpp-python 0.3.35 预编译包安装成功，`create_completion` API 兼容确认

### 修复记录
- 修正 ModelManager 单例与 QObject 初始化冲突（改用 instance() 工厂方法）
- 修正新辩论时未隐藏上一局结果操作按钮的问题
- 修正评判窗口成员面板布局冲突（inner 布局重复插入）
- 新增折叠面板收起内容功能
- 兼容 llama-cpp-python 新旧版本构造参数（model_path / model）
- 兼容新版 llama_cpp 不导出 LlamaError 的问题

### 待办 / 已知说明
- ⏳ 真实 GGUF 模型端到端辩论测试：需用户通过「模型库 → 下载推荐模型」或本地添加 GGUF 文件后进行
- 高级功能（回放、多语言切换、自定义头像）为 P1 尽力实现项，核心框架已预留接口
- 依赖已全部安装：PyQt5 / numpy / huggingface_hub / requests / llama-cpp-python(0.3.35)

### 打包进度（Exe）
- ✅ 已用 PyInstaller 打包成功，可直接运行的版本位于 `dist/AI辩论台/AI辩论台.exe`
- ✅ 适配 PyInstaller 冻结模式：`recommended_models.json`、`assets` 打包为只读资源，
     `records/logs/models/settings.json` 在运行时于 exe 旁自动创建
- ✅ 生成 `assets/icons/app.ico` 作为程序图标（Pillow 绘制）
- ✅ 测试 exe 可正常启动运行
- ✅ 单文件版（onefile）构建完成：`dist_onefile/AI辩论台.exe`（64.9MB，单个 exe 直接运行）
- ✅ 免安装文件夹版：`dist/AI辩论台/AI辩论台.exe`（连同 DLL 共 153MB，启动更快）
- ✅ 分发包：`AI辩论台_Windows.zip`（66.6MB）
- 📌 说明：由于 llama-cpp-python 体积较大，单文件版启动时会先解压到临时目录（略慢），
     文件夹版启动更快；两者功能完全一致

### ai 文件夹自动识别（新增）
- ✅ 模型下载目录已改为程序旁的 **`ai` 文件夹**
- ✅ 应用启动/打开模型库时**自动扫描 `ai` 文件夹**，识别其中的 `.gguf/.onnx/.bin` 模型
- ✅ 模型库侧边栏新增「ai 文件夹（自动识别）」区域，显示未加载的可用模型
- ✅ 从 ai 文件夹选取或拖拽未加载模型时，应用**自动加载后**分配席位

### GitHub 发布进度（⚠️ 存在阻塞）
- ✅ 已创建远程仓库 `zhonglike/AI-Debate-Platform`（默认分支 main）
- ✅ 本地 git 仓库就绪，6 次提交，工作区干净
- ✅ 已配置 GitHub Actions 自动构建发行版工作流 + 一键发布脚本 `publish.ps1`
- ⚠️ **阻塞**：从本开发环境无法上传代码，两个原因叠加：
  1. **网络**：`github.com:443` 不可达（被墙 IP `20.205.243.166`），`git push` 无法建立连接；
     但 `api.github.com`、`ssh.github.com` 可达。
  2. **token 权限**：当前提供的 PAT 对新仓库 **无写入权限**（Git Data API、Contents API 均 403）。
     该 token 只能读取仓库，无法创建 blob/文件/提交/发布。
- 📌 解锁方法（任选其一，之后即可一键发布）：
  - **方法 A**：重新生成一个**有写权限的 token**（经典 PAT 勾选 `repo` 作用域，
    或 fine-grained PAT 选「All repositories」+「Contents: read and write」），
    设置 `$env:GITHUB_TOKEN='新token'` 后运行 `python github_push_api.py`
    （走可达的 api.github.com，绕过 github.com 网络封锁）。
  - **方法 B**：在能正常访问 github.com 的网络环境里，运行 `git push -u origin main` + `git tag v1.0.0` + `git push origin v1.0.0`。
- 📌 一旦代码上传成功，GitHub Actions 会自动在 Windows 构建单文件 exe 并发布 Release。

### GitHub 发布进度（更新）
- ✅ **网络已解决**：发现本机系统代理 `127.0.0.1:10090`，`git config --global http.proxy` 后 git 可连 github.com。
- ✅ **代码已成功推送**：`master -> main`，仓库含全部源码。
- ✅ 新的有写权限 token（`ghp_` 经典 PAT，`repo` 作用域）已用于推送。
- ✅ `v1.0.0` 标签已推送，**GitHub Actions 自动构建发行版**（首次因中文文件名编码问题失败，已修复为通配符查找 exe）。
- ⚠️ **协作者**：`Easontunjia` 在 GitHub 上不存在（搜索 0 结果），暂无法添加为协作者，需确认正确用户名。
- ✅ **毛玻璃背景**已实现：Windows 11 原生亚克力，不支持时降级为纯色。
- ✅ 仓库已改名 **`zhonglike/AI-Debate`**（中文名 GitHub 不支持，中文放进了描述）；Easontun（去掉 jia）已接受共创邀请。

### v2.7 版本改动
- ✅ 版本号升级为 **2.7**（窗口标题、版本常量）
- ✅ **外观改为米黄色暖色系**：深色紫科技风 → 暖米色，降低「AI 味」，文字改深色保证可读
- ✅ **检查更新功能**：启动后后台查 GitHub 最新 Release，有新版提示下载更新（`utils/updater.py`）
- ✅ **手机端移动版**（`mobile/index.html`）：单文件、响应式、功能与桌面版一致，
     通过可配置的 OpenAI 兼容云端 API 联网推理；重命名席位即启用发言人；逐条评分判胜负
- ✅ 一键下载清单已改为 11 个可自由下载模型，下载前校验文件存在并给出清晰错误提示
- ✅ 检查更新发现新版时改为**直接打开发布页**（去掉确认弹窗）
- ✅ **安卓 APK** 已生成并上传 v2.7 Release（`AIDebate-Platform-v2.7.apk`）
- ✅ v2.7 Release 已发布（Windows exe + 安卓 APK）

### 本地交付说明
| 交付物 | 位置 |
|--------|------|
| 安卓 APK | `E:\AIvs\AI辩论台_v2.7.apk`（上传至 GitHub v2.7 Release） |
| 手机端网页版 | `E:\AIvs\mobile\index.html`（单文件，可直接发朋友/托管） |
| 桌面 Windows 版 | GitHub v2.7 Release `AIDebate-Platform-windows-x64.exe` |
| 桌面源码/打包 | 项目根目录，PyInstaller 用 `AIDebate.spec` / `AIDebate_onefile.spec` |
| 安卓工程源码 | `E:\AIvs\android\`（免 Gradle 手动打包，`aapt2/d8/apksigner`） |

- 安卓 APK 由 `android/` 工程 + `mobile/index.html` 打包，签名密钥为 `android/release.keystore`（已 gitignore，勿外泄）。
- 重新打 APK 步骤见 `android/README.md`（或重建指令）。

### v2.7-1 版本
- 版本号更新为 2.7-1（桌面 VERSION、移动版、安卓 versionName=2.7-1 / versionCode=271）
- 2.7-1 APK 已重建（带图标 + DeepSeek 预设）：\E:\AIvs\AI辩论台_v2.7-1.apk\
- 已创建 v2.7-1 标签并触发 Actions 构建 Windows exe（保留原 v2.7 不动）

