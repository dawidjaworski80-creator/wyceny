import math
import re
from typing import Optional


EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+$")


def parse_non_negative_float(value: str, default: float = 0.0) -> float:
    text = str(value).strip().replace(",", ".")
    if not text:
        return default
    result = float(text)
    if not math.isfinite(result) or result < 0:
        raise ValueError
    return result


def parse_positive_int(value: str) -> int:
    result = int(str(value).strip())
    if result < 1:
        raise ValueError
    return result


def is_valid_email(value: Optional[str]) -> bool:
    return not value or bool(EMAIL_PATTERN.fullmatch(str(value).strip()))
