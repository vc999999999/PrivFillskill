"""隐填 · 全局配置

所有可调项都走环境变量,方便在 Trae / Ollama 启动脚本里注入,
不需要改代码就能在 CPU / iGPU / NPU 之间切换。
"""
from __future__ import annotations

import os

# OpenVINO 推理设备:CPU / GPU / NPU / AUTO
# 在 Intel Core Ultra 上设为 NPU 或 GPU 即可释放端侧算力(要素1)。
OCR_DEVICE: str = os.getenv("YINTIAN_OCR_DEVICE", "AUTO").upper()

# 单张图片识别的最长边(像素),过大先等比缩放,控制 NPU 负载与时延
MAX_SIDE: int = int(os.getenv("YINTIAN_MAX_SIDE", "1600"))

# 识别置信度低于此值的文本块会被标记为 low_confidence,提示大脑谨慎采用
MIN_SCORE: float = float(os.getenv("YINTIAN_MIN_SCORE", "0.5"))

# 私密素材目录(保险箱):隐填只从这里读隐私图片,目录之外的路径一律拒读。
# 由用户显式指定,是隐私与安全的信任边界。留空 = 不限制(便于 demo / 测试)。
VAULT_DIR: str = os.getenv("YINTIAN_VAULT_DIR", "")
