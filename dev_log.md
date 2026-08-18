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
