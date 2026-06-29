"""隐填 · 保险柜离线演示

不依赖 OCR 后端,只用示例文本跑通:
    本地私密材料 → 字段候选 → 派生字段 → 证据输出
"""
from __future__ import annotations

import json
from pathlib import Path

import identity_extract
import privacy


def main() -> None:
    skill_root = Path(__file__).resolve().parents[1]
    source_path = skill_root / "assets" / "sample_source.txt"

    print("=" * 56)
    print("隐填 · 私密身份资料保险柜演示")
    print("=" * 56)

    print("\n[1] 读取用户明确提供的本地材料:")
    print(f"    {source_path}")

    print("\n[2] 提取身份字段候选和证据:")
    packet = identity_extract.extract_identity_packet([str(source_path)])
    print(json.dumps(packet, ensure_ascii=False, indent=2))

    print("\n[3] 隐私守卫示例:检测到隐私值时不应外发")
    try:
        privacy.guard_no_private_outbound({"message": "身份证号 110105198503071234"})
        print("    （未拦截,异常！）")
    except privacy.PrivacyViolation as exc:
        print(f"    已拦截: {exc}")

    print("\n结论:脚本层只提供本地私密字段包;skill 流程要求 agent")
    print("     交给合适的下游工具填写,并在最后报告已填、缺失和需确认字段。")


if __name__ == "__main__":
    main()
