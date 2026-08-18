# -*- coding: utf-8 -*-
"""
core/model_manager.py
模型加载、卸载、参数管理模块。

职责：
1. 在后台线程加载 GGUF 模型（QThread），不阻塞 UI。
2. 管理已加载模型的生命周期与元数据。
3. 维护全局生成参数（temperature、max_tokens 等）。
4. 防止同一模型文件被重复加载。
"""

import os
import re
import time
import gc
import threading

from PyQt5.QtCore import QObject, QThread, pyqtSignal

from utils.constants import DEFAULT_PARAMS, PARAM_RANGES
from utils.logger import logger

# 尝试导入 llama_cpp；若未安装则标记为不可用，方便应用启动时给出提示
try:
    from llama_cpp import Llama
    LLAMA_AVAILABLE = True
    # 不同版本导出的异常类名不同；统一用 LlamaError 兜底为 Exception
    try:
        from llama_cpp import LlamaError
    except ImportError:
        LlamaError = Exception
except Exception:
    Llama = None
    LlamaError = Exception
    LLAMA_AVAILABLE = False


def is_llama_available():
    """判断 llama-cpp-python 是否可用。"""
    return LLAMA_AVAILABLE


def extract_model_name(path):
    """
    从文件路径智能提取模型名称。
    去除扩展名与路径前缀，尽量保留 "deepseek-r1-0.8b" 这类标识。
    """
    base = os.path.basename(path)
    name = base
    # 依次去除常见扩展名
    for ext in (".gguf", ".onnx", ".bin"):
        if name.lower().endswith(ext):
            name = name[: -len(ext)]
            break
    # 去除开头的序号或日期前缀（如 "model-2024-" 这类情况）
    name = re.sub(r"^\d+[-_]", "", name)
    return name or base


def estimate_params_from_name(path):
    """
    尝试从文件名估计参数量，例如 "0.8b"、"1.5b"、"7b"。
    无法判断时返回 "未知"。
    """
    name = os.path.basename(path).lower()
    m = re.search(r"(\d+(?:\.\d+)?)\s*[bB]", name)
    if m:
        return m.group(1) + "B"
    return "未知"


class ModelLoadWorker(QThread):
    """
    模型加载工作线程。
    在后台线程中执行 Llama 加载，完成后通过信号通知主线程。
    """
    # 加载成功：携带模型信息字典
    succeeded = pyqtSignal(dict)
    # 加载失败：携带 (路径, 错误信息)
    failed = pyqtSignal(str, str)

    def __init__(self, path, params, parent=None):
        """初始化加载线程。"""
        super().__init__(parent)
        self._path = path
        self._params = params
        self._model = None
        self._start_time = time.time()

    def get_model(self):
        """返回加载成功的模型实例。"""
        return self._model

    def get_load_seconds(self):
        """返回加载耗时（秒）。"""
        return time.time() - self._start_time

    def run(self):
        """线程入口：执行模型加载。"""
        try:
            kwargs = {
                "n_ctx": self._params.get("context_length", 2048),
                "n_threads": self._params.get("n_threads", 4),
                "verbose": False,
            }
            # 兼容不同版本 llama-cpp-python 的构造参数命名：
            # 旧版用 model_path，新版用 model
            try:
                self._model = Llama(model_path=self._path, **kwargs)
            except TypeError:
                self._model = Llama(model=self._path, **kwargs)
            info = {
                "path": self._path,
                "name": extract_model_name(self._path),
                "params": estimate_params_from_name(self._path),
                "context_length": self._params.get("context_length", 2048),
            }
            self.succeeded.emit(info)
        except Exception as exc:
            self.failed.emit(self._path, str(exc))


class ModelManager(QObject):
    """
    模型管理器（单例）。
    负责模型的加载、卸载、查询与参数维护。
    """

    # 模型加载成功信号：携带模型信息字典
    model_loaded = pyqtSignal(dict)
    # 模型加载失败信号：携带 (路径, 错误信息)
    model_load_failed = pyqtSignal(str, str)
    # 模型卸载完成信号：携带路径
    model_unloaded = pyqtSignal(str)

    # 全局唯一实例
    _instance = None

    @classmethod
    def instance(cls):
        """
        返回模型管理器全局唯一实例（懒加载单例）。
        使用工厂方法而非重写 __new__，避免与 QObject 初始化冲突。
        """
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self):
        """初始化模型管理器。"""
        # 必须先调用父类初始化，之后才能访问 self 属性（PyQt 要求）
        super().__init__()

        # 已加载模型：path -> {info..., 'model': Llama实例}
        self._models = {}
        # 已加载模型路径集合，防止重复加载
        self.loaded_model_paths = set()
        # 正在加载的路径集合
        self._loading_paths = set()
        # 当前生成参数（全局生效）
        self._params = dict(DEFAULT_PARAMS)
        # 线程锁，保护共享数据结构
        self._lock = threading.Lock()

    # ------------------------------------------------------------------
    # 参数管理
    # ------------------------------------------------------------------
    def get_params(self):
        """返回当前生成参数的副本。"""
        return dict(self._params)

    def set_params(self, params):
        """
        设置生成参数。仅接受合法的键值，并做范围裁剪。
        :param params: 参数字典
        """
        for key, value in params.items():
            if key not in PARAM_RANGES:
                continue
            lo, hi = PARAM_RANGES[key]
            try:
                value = float(value)
            except (TypeError, ValueError):
                continue
            self._params[key] = min(hi, max(lo, value))

    def reset_params(self):
        """重置所有参数为默认值。"""
        self._params = dict(DEFAULT_PARAMS)

    # ------------------------------------------------------------------
    # 模型查询
    # ------------------------------------------------------------------
    def get_all_models(self):
        """返回所有已加载模型的元数据列表（不含 Llama 实例）。"""
        result = []
        with self._lock:
            for info in self._models.values():
                item = dict(info)
                item.pop("model", None)
                result.append(item)
        return result

    # ------------------------------------------------------------------
    # ai 文件夹自动识别
    # ------------------------------------------------------------------
    def scan_models_dir(self, directory=None):
        """
        扫描指定目录（默认 ai 文件夹），自动识别其中的模型文件。
        返回未加载的可用模型文件信息列表：
        [{"path","name","params","size_mb","loaded"}]
        """
        from utils.constants import MODELS_DIR
        if directory is None:
            directory = MODELS_DIR
        if not os.path.isdir(directory):
            return []
        exts = (".gguf", ".onnx", ".bin", ".GGUF", ".ONNX", ".BIN")
        found = []
        try:
            for entry in sorted(os.listdir(directory)):
                full = os.path.join(directory, entry)
                if not os.path.isfile(full):
                    continue
                if entry.endswith(".part"):
                    continue
                if not entry.lower().endswith(exts):
                    continue
                # 跳过正在加载或已加载的
                if self.is_loaded(full) or self.is_loading(full):
                    continue
                try:
                    size_mb = round(os.path.getsize(full) / (1024 * 1024), 1)
                except OSError:
                    size_mb = 0
                found.append({
                    "path": full,
                    "name": extract_model_name(full),
                    "params": estimate_params_from_name(full),
                    "size_mb": size_mb,
                    "loaded": False,
                })
        except OSError:
            pass
        return found

    def get_model(self, path):
        """根据路径返回模型元数据（含 Llama 实例）或 None。"""
        with self._lock:
            return self._models.get(path)

    def is_loaded(self, path):
        """判断路径对应的模型是否已加载。"""
        return path in self.loaded_model_paths

    def is_loading(self, path):
        """判断路径对应的模型是否正在加载。"""
        return path in self._loading_paths

    def set_model_busy(self, path, busy):
        """设置模型忙闲状态（供辩论引擎调用）。"""
        with self._lock:
            info = self._models.get(path)
            if info:
                info["busy"] = bool(busy)

    # ------------------------------------------------------------------
    # 模型加载
    # ------------------------------------------------------------------
    def load_model(self, path):
        """
        启动后台线程加载模型。
        :param path: GGUF 模型文件路径
        :return: 若重复加载或正在加载返回 False，否则 True
        """
        if not is_llama_available():
            self.model_load_failed.emit(
                path, "llama-cpp-python 未安装，无法加载模型。"
            )
            return False
        # 规范化路径
        path = os.path.abspath(path)
        with self._lock:
            if path in self.loaded_model_paths:
                self.model_load_failed.emit(
                    path, f"该模型已被加载到 {self._find_slot_label(path)}"
                )
                return False
            if path in self._loading_paths:
                return False
            self._loading_paths.add(path)

        worker = ModelLoadWorker(path, self._params, parent=self)
        worker.succeeded.connect(self._on_load_success)
        worker.failed.connect(self._on_load_failed)
        worker.finished.connect(lambda: self._cleanup_worker(worker))
        # 保存引用防止被垃圾回收
        self._worker = worker
        worker.start()
        return True

    def _find_slot_label(self, path):
        """
        查找已加载路径所在的席位标签（如“正方1号”）。
        找不到时返回通用文案。
        """
        info = self._models.get(path, {})
        slot = info.get("slot_label")
        return slot if slot else "某席位"

    def _on_load_success(self, info):
        """模型加载成功回调。"""
        with self._lock:
            self.loaded_model_paths.add(info["path"])
            info["load_time"] = getattr(self, "_last_load_seconds", 0)
            info["busy"] = False
            info["status"] = "就绪"
            self._models[info["path"]] = info
            self._loading_paths.discard(info["path"])
        self.model_loaded.emit(info)
        logger.info(f"模型加载成功: {info['name']}")

    def _on_load_failed(self, path, error):
        """模型加载失败回调。"""
        with self._lock:
            self._loading_paths.discard(path)
        logger.error(f"模型加载失败: {path} - {error}")
        self.model_load_failed.emit(path, error)

    def _cleanup_worker(self, worker):
        """加载线程结束后记录加载耗时并释放引用。"""
        self._last_load_seconds = worker.get_load_seconds()
        # 更新对应模型的加载耗时
        info = worker.get_model()
        path = getattr(worker, "_path", None)
        if path:
            with self._lock:
                if path in self._models:
                    self._models[path]["load_time"] = worker.get_load_seconds()

    def set_slot_label(self, path, label):
        """
        设置模型所属席位的显示标签（如“正方1号”）。
        供主界面在分配席位后调用。
        """
        with self._lock:
            info = self._models.get(path)
            if info:
                info["slot_label"] = label

    # ------------------------------------------------------------------
    # 模型卸载
    # ------------------------------------------------------------------
    def unload_model(self, path):
        """
        卸载指定模型，释放内存。
        :param path: 模型文件路径
        """
        path = os.path.abspath(path)
        with self._lock:
            info = self._models.pop(path, None)
            self.loaded_model_paths.discard(path)
            self._loading_paths.discard(path)

        if info:
            model = info.get("model")
            if model is not None:
                try:
                    del model
                except Exception:
                    pass
            # 显式释放并触发垃圾回收，确保内存被彻底释放
            gc.collect()
            logger.info(f"模型已卸载: {info.get('name', path)}")
        self.model_unloaded.emit(path)

    # ------------------------------------------------------------------
    # 推理接口
    # ------------------------------------------------------------------
    def generate(self, path, prompt, params=None):
        """
        对指定模型执行一次文本生成。
        :param path: 模型路径
        :param prompt: 输入 prompt
        :param params: 本次生成参数（覆盖全局），默认使用全局
        :return: 生成的文本；出错时抛出异常
        """
        gen_params = dict(self._params)
        if params:
            gen_params.update(params)
        with self._lock:
            info = self._models.get(path)
        if info is None:
            raise ValueError("模型未加载或已被卸载")
        model = info["model"]
        if model is None:
            raise ValueError("模型实例不可用")
        # 生成回复
        response = model.create_completion(
            prompt=prompt,
            max_tokens=int(gen_params["max_tokens"]),
            temperature=float(gen_params["temperature"]),
            top_p=float(gen_params["top_p"]),
            repeat_penalty=float(gen_params["repeat_penalty"]),
            stop=["</s>", "[INST]", "Human:", "User:"],
            echo=False,
        )
        if not response or "choices" not in response or not response["choices"]:
            raise LlamaError("模型未返回有效结果")
        text = response["choices"][0]["text"]
        # 记录 token 消耗
        usage = response.get("usage", {})
        tokens = usage.get("completion_tokens", 0)
        return text.strip(), tokens
