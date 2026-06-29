"""隐填 · 本地 OCR 引擎(OpenVINO 后端)

职责单一:把证件 / 材料图片变成「带坐标、带置信度的文字块」。
它只负责"看见"(感知),不做下游填写动作。字段解释和使用交给 agent,
见 references/privacy-extraction-workflow.md。

设备后端:通过 config.OCR_DEVICE 在 CPU / GPU / NPU / AUTO 间切换。
"""
from __future__ import annotations

import time
from pathlib import Path
from typing import Any

import privacy
from config import MAX_SIDE, MIN_SCORE, OCR_DEVICE

_engine = None  # 进程内单例,避免重复加载模型


def _build_engine():
    try:
        from rapidocr_openvino import RapidOCR
    except ImportError as exc:  # pragma: no cover - 取决于运行环境
        raise RuntimeError(
            "未安装 OCR 后端,无法识别图片材料。"
            "请执行:pip install rapidocr-openvino openvino;"
            "或改用文本类材料(txt/pdf/docx/xlsx)继续,文本链路无需 OCR 后端。"
        ) from exc

    # 尝试把 OpenVINO 设备透传给 det/cls/rec 三段模型。
    # 不同版本字段名可能不同,这里做容错:不支持就回退默认后端(CPU/AUTO),
    # 保证"断网纯本地"始终可用。
    if OCR_DEVICE and OCR_DEVICE != "AUTO":
        params = {
            "Det.inference_device": OCR_DEVICE,
            "Cls.inference_device": OCR_DEVICE,
            "Rec.inference_device": OCR_DEVICE,
        }
        try:
            return RapidOCR(params=params)
        except TypeError:
            pass  # 老版本不接受 params,落到默认构造
    return RapidOCR()


def _get_engine():
    global _engine
    if _engine is None:
        _engine = _build_engine()
    return _engine


def _maybe_resize(image_path: str) -> str:
    """超大图等比缩到 MAX_SIDE,控制 NPU 负载与时延;失败则原图返回。"""
    try:
        from PIL import Image
    except ImportError:
        return image_path
    try:
        img = Image.open(image_path)
        long_side = max(img.size)
        if long_side <= MAX_SIDE:
            return image_path
        scale = MAX_SIDE / long_side
        new_size = (round(img.size[0] * scale), round(img.size[1] * scale))
        tmp = Path(image_path).with_suffix(".yintian_resized.png")
        img.resize(new_size).save(tmp)
        return str(tmp)
    except Exception:
        return image_path


def scan(image_path: str) -> dict[str, Any]:
    """对单张图片做 OCR,返回结构化文字块。

    返回:
        {
            "device": 实际请求的推理设备,
            "elapse_ms": 推理耗时(毫秒),
            "blocks": [{"text", "score", "low_confidence", "box": [[x,y]*4]}],
            "full_text": 按阅读顺序拼接的整段文字,
        }
    """
    path = Path(image_path)
    if not path.exists():
        raise FileNotFoundError(f"图片不存在: {image_path}")

    # 路径围栏:隐私图片只允许从用户指定的保险箱目录读取(见 config.VAULT_DIR)
    privacy.assert_in_vault(str(path))

    engine = _get_engine()
    work_path = _maybe_resize(str(path))

    t0 = time.perf_counter()
    result, _ = engine(work_path)
    elapse_ms = round((time.perf_counter() - t0) * 1000, 1)

    blocks: list[dict[str, Any]] = []
    for item in result or []:
        box, text, score = item[0], item[1], float(item[2])
        blocks.append(
            {
                "text": text,
                "score": round(score, 3),
                "low_confidence": score < MIN_SCORE,
                "box": [[round(float(x), 1), round(float(y), 1)] for x, y in box],
            }
        )

    return {
        "device": OCR_DEVICE,
        "elapse_ms": elapse_ms,
        "blocks": blocks,
        "full_text": "\n".join(b["text"] for b in blocks),
    }
