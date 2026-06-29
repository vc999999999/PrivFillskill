"""隐填 · 身份隐私字段候选提取

这个脚本只做保险柜该做的事:从本地材料里提取可用字段候选和来源证据。
它不填写网页、文档或表单,也不决定下游怎么使用这些字段。
"""
from __future__ import annotations

import argparse
import json
import re
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

import source_extract

ID_RE = re.compile(r"(?<!\d)(\d{17}[\dXx])(?!\d)")
PHONE_RE = re.compile(r"(?<!\d)(1[3-9]\d{9})(?!\d)")
BANK_CARD_RE = re.compile(r"(?<!\d)((?:\d[ -]?){16,19})(?!\d)")

LABEL_PATTERNS = {
    "name": re.compile(r"(?:姓名|名字|户名)[:：\s]+([\u4e00-\u9fa5A-Za-z·.]{2,30})"),
    "gender": re.compile(r"(?:性别)[:：\s]+([男女])"),
    "address": re.compile(r"(?:住址|地址|户籍地址|联系地址)[:：\s]*(.{4,120})"),
    "bank_name": re.compile(r"(?:开户行|开户银行|发卡行|银行名称)[:：\s]*(.{2,80})"),
}


@dataclass
class Candidate:
    value: str
    source: str
    evidence: str
    confidence: str


def _line_for_match(text: str, start: int) -> str:
    line_start = text.rfind("\n", 0, start) + 1
    line_end = text.find("\n", start)
    if line_end == -1:
        line_end = len(text)
    return text[line_start:line_end].strip()


def _add_candidate(
    fields: dict[str, list[Candidate]],
    field: str,
    value: str,
    source: str,
    evidence: str,
    confidence: str,
) -> None:
    value = value.strip()
    evidence = evidence.strip()
    if not value:
        return
    candidate = Candidate(value=value, source=source, evidence=evidence, confidence=confidence)
    if candidate not in fields.setdefault(field, []):
        fields[field].append(candidate)


def _valid_id_date(id_number: str) -> str | None:
    raw = id_number[6:14]
    try:
        return datetime.strptime(raw, "%Y%m%d").strftime("%Y-%m-%d")
    except ValueError:
        return None


def _derive_from_id(id_number: str, source: str) -> dict[str, Candidate]:
    derived: dict[str, Candidate] = {}
    birth_date = _valid_id_date(id_number)
    if birth_date:
        derived["birth_date"] = Candidate(
            value=birth_date,
            source=source,
            evidence="derived from id_number positions 7-14",
            confidence="derived",
        )

    gender_digit = id_number[16]
    if gender_digit.isdigit():
        derived["gender"] = Candidate(
            value="男" if int(gender_digit) % 2 else "女",
            source=source,
            evidence="derived from id_number position 17",
            confidence="derived",
        )
    return derived


def _extract_from_text(text: str, source: str, fields: dict[str, list[Candidate]]) -> dict[str, Candidate]:
    derived: dict[str, Candidate] = {}

    for field, pattern in LABEL_PATTERNS.items():
        for match in pattern.finditer(text):
            evidence = _line_for_match(text, match.start())
            _add_candidate(fields, field, match.group(1), source, evidence, "label")

    id_numbers: set[str] = set()
    for match in ID_RE.finditer(text):
        value = match.group(1).upper()
        id_numbers.add(value)
        _add_candidate(fields, "id_number", value, source, _line_for_match(text, match.start()), "pattern")
        for key, candidate in _derive_from_id(value, source).items():
            derived.setdefault(key, candidate)

    for match in PHONE_RE.finditer(text):
        _add_candidate(fields, "phone", match.group(1), source, _line_for_match(text, match.start()), "pattern")

    # 身份证号的纯数字形态(X 结尾会被剥成 17 位),用于排除把身份证误判成银行卡
    id_digit_forms = {re.sub(r"\D", "", idn) for idn in id_numbers}
    for match in BANK_CARD_RE.finditer(text):
        value = re.sub(r"\D", "", match.group(1))
        if value in id_numbers or value in id_digit_forms or (len(value) == 18 and _valid_id_date(value)):
            continue
        _add_candidate(fields, "bank_card", value, source, _line_for_match(text, match.start()), "pattern")

    return derived


def extract_identity_packet(file_paths: list[str], max_chars_per_file: int = 40000) -> dict[str, Any]:
    """Build a structured private data packet from local files."""
    extracted = source_extract.extract_files(file_paths, max_chars_per_file=max_chars_per_file)
    fields: dict[str, list[Candidate]] = {}
    derived: dict[str, Candidate] = {}

    for item in extracted["files"]:
        item_derived = _extract_from_text(item["text"], item["path"], fields)
        for key, candidate in item_derived.items():
            if key not in fields:
                derived.setdefault(key, candidate)

    needs_review: list[str] = []
    for field, candidates in fields.items():
        unique_values = {c.value for c in candidates}
        if len(unique_values) > 1:
            needs_review.append(f"{field} has multiple candidate values")

    return {
        "source_count": extracted["count"],
        "fields": {k: [asdict(c) for c in v] for k, v in sorted(fields.items())},
        "derived": {k: asdict(v) for k, v in sorted(derived.items())},
        "needs_review": needs_review,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="隐填:从本地隐私材料提取身份字段候选")
    parser.add_argument("files", nargs="+", help="用户明确提供的本地隐私材料")
    parser.add_argument("--max-chars", type=int, default=40000, help="每个文件最多读取字符数")
    parser.add_argument("--out", help="可选 JSON 输出路径")
    args = parser.parse_args()

    packet = extract_identity_packet(args.files, max_chars_per_file=args.max_chars)
    text = json.dumps(packet, ensure_ascii=False, indent=2)
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
