"""Tiny NA-safe helpers.

pandas uses ``pd.NA`` / ``NaN`` / ``NaT`` for missing values. Expressions such as
``value or "default"`` raise "boolean value of NA is ambiguous" on ``pd.NA``,
so every scalar that may come from a DataFrame goes through ``text()``.
"""
from __future__ import annotations

import pandas as pd


def is_missing(value) -> bool:
    """True for None, NA, NaN, NaT and blank strings."""
    if value is None:
        return True
    try:
        if pd.isna(value):
            return True
    except (TypeError, ValueError):          # lists / arrays: not a scalar missing value
        return False
    return isinstance(value, str) and value.strip() == ""


def text(value, default: str = "") -> str:
    """String form of ``value`` (stripped), or ``default`` when missing."""
    return default if is_missing(value) else str(value).strip()
