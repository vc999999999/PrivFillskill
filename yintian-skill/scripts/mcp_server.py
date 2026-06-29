"""隐填 · 私密身份资料保险柜 MCP 服务

本服务只暴露本地读取、OCR 和身份字段候选提取。
下游怎么填写网页、文档、表格或应用,由 agent 选择其他合适工具完成。
"""
from __future__ import annotations

from typing import Any

from mcp.server.fastmcp import FastMCP

import identity_extract
import ocr_engine
import source_extract

mcp = FastMCP("yintian-vault")


@mcp.tool()
def ocr_scan(image_path: str) -> dict[str, Any]:
    """对单张本地私密材料图片做 OCR,返回文字块、坐标和置信度。"""
    return ocr_engine.scan(image_path)


@mcp.tool()
def ocr_scan_batch(image_paths: list[str]) -> dict[str, Any]:
    """批量 OCR 多张本地私密材料图片;单张失败不影响其余图片。"""
    results = {}
    for path in image_paths:
        try:
            results[path] = ocr_engine.scan(path)
        except Exception as exc:
            results[path] = {"error": str(exc)}
    return {"count": len(image_paths), "documents": results}


@mcp.tool()
def extract_private_file_text(file_path: str) -> dict[str, Any]:
    """读取一个用户明确提供的本地私密文件并提取文本。"""
    return source_extract.extract_text(file_path)


@mcp.tool()
def extract_private_files_text(file_paths: list[str]) -> dict[str, Any]:
    """批量读取用户明确提供的本地私密文件并提取文本。"""
    return source_extract.extract_files(file_paths)


@mcp.tool()
def extract_identity_packet(file_paths: list[str]) -> dict[str, Any]:
    """从本地私密材料中提取身份字段候选、来源证据和派生字段。"""
    return identity_extract.extract_identity_packet(file_paths)


if __name__ == "__main__":
    mcp.run()
