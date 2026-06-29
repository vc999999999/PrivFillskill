"""隐填 · 私密资料边界守卫"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import config

SENSITIVE_PATTERNS = [
    re.compile(r"\b\d{17}[\dXx]\b"),      # Chinese ID number
    re.compile(r"\b\d{16,19}\b"),          # Bank card-like number
    re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)"),  # Mainland China phone number
]


class PrivacyViolation(RuntimeError):
    """Raised when private material crosses a forbidden boundary."""


def assert_in_vault(path: str) -> str:
    """Confirm a private source path is inside YINTIAN_VAULT_DIR when configured."""
    if not config.VAULT_DIR:
        return path

    target = Path(path).expanduser().resolve()
    vault = Path(config.VAULT_DIR).expanduser().resolve()
    if target != vault and vault not in target.parents:
        raise PrivacyViolation(f"路径在保险箱之外,拒绝读取: {path}")
    return path


def find_sensitive_strings(value: Any) -> list[str]:
    """Return sensitive-looking strings found in a nested value."""
    hits: list[str] = []
    if isinstance(value, str):
        for pattern in SENSITIVE_PATTERNS:
            hits.extend(match.group(0) for match in pattern.finditer(value))
    elif isinstance(value, dict):
        for child in value.values():
            hits.extend(find_sensitive_strings(child))
    elif isinstance(value, (list, tuple, set)):
        for child in value:
            hits.extend(find_sensitive_strings(child))
    return list(dict.fromkeys(hits))


def guard_no_private_outbound(payload: Any) -> Any:
    """Fail closed if a payload contains private-looking values.

    Use this before any network path introduced by the agent or workflow. It is
    not for user-approved destination filling; it guards accidental side paths.
    """
    hits = find_sensitive_strings(payload)
    if hits:
        preview = ", ".join(h[:8] + "..." for h in hits[:3])
        raise PrivacyViolation(f"检测到疑似隐私数据,拒绝外发: {preview}")
    return payload
