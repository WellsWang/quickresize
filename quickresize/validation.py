"""Input validation for the target width and height."""

from __future__ import annotations

import re

MIN_SIZE = 100
_DIGITS = re.compile(r"[0-9]+")
# Avoid integer conversion limits on absurdly long inputs.
_MAX_REASONABLE_DIGITS = 12


class ValidationError(ValueError):
    """Raised when a width/height input is not acceptable."""


def parse_dimension(text: str, label: str) -> int:
    raw = text.strip()
    if not raw:
        raise ValidationError(f"请输入{label}。")
    if not _DIGITS.fullmatch(raw):
        raise ValidationError(f"{label}必须是正整数（单位为像素）。")
    significant = raw.lstrip("0") or "0"
    if len(significant) > _MAX_REASONABLE_DIGITS:
        raise ValidationError(f"{label}数值过大，不能超过屏幕分辨率。")
    value = int(raw)
    if value < MIN_SIZE:
        raise ValidationError(f"{label}不能小于 {MIN_SIZE} 像素。")
    return value


def validate_inputs(
    width_text: str,
    height_text: str,
    max_width: int | None = None,
    max_height: int | None = None,
) -> tuple[int, int]:
    """Validate both fields and return ``(width, height)`` in pixels."""
    width = parse_dimension(width_text, "宽度")
    height = parse_dimension(height_text, "高度")
    if max_width is not None and width > max_width:
        raise ValidationError(f"宽度不能超过屏幕分辨率（最多 {max_width} 像素）。")
    if max_height is not None and height > max_height:
        raise ValidationError(f"高度不能超过屏幕分辨率（最多 {max_height} 像素）。")
    return width, height
