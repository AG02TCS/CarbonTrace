"""
number_normalizer.py — Locale-aware numeric & mass-unit normalization for CBAM steel documents.

Handles US/UK ("1,250.50") and European ("1.250,50", "12,50") number formats
and converts kg / lbs / g / metric tonnes to Metric Tonnes (MT).
"""

import re
from typing import Optional

_NUM_UNIT_RE = re.compile(
    r"([0-9][0-9\s.,]*[0-9]|[0-9]+)\s*(kilograms?|kgs?|metric\s+tonnes?|metric\s+tons?|tonnes?|tons?|lbs?|pounds?|grams?|mt|t|g)?",
    re.IGNORECASE,
)


def parse_locale_float(raw: str) -> Optional[float]:
    """Parses US ('1,250.50') or European ('1.250,50' / '12,50') numeric strings to float."""
    if not raw:
        return None
    s = raw.strip().replace(" ", "")
    if not s:
        return None

    has_dot = "." in s
    has_comma = "," in s

    if has_dot and has_comma:
        # Whichever separator appears last is the decimal point
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    elif has_comma:
        parts = s.split(",")
        # e.g. "1,250" or "1,250,000" -> thousands separator; "12,50" or "1,85" -> decimal
        if len(parts) > 2 or (len(parts) == 2 and len(parts[1]) == 3 and len(parts[0]) >= 1):
            s = s.replace(",", "")
        else:
            s = s.replace(",", ".")
    elif has_dot:
        parts = s.split(".")
        # e.g. "1.250.000" -> thousands separator; single dot with 3 digits could be ambiguous,
        # treat multiple dots as thousands separators and single dot as decimal (standard float).
        if len(parts) > 2:
            s = s.replace(".", "")

    try:
        return float(s)
    except ValueError:
        return None


def normalize_mass_to_mt(raw_value: str, unit_hint: str = "") -> Optional[float]:
    """
    Parses a quantity string (e.g. '250,000 kg', '1.250,50 MT', '250.0 tons')
    and converts it to Metric Tonnes (MT).
    """
    if not raw_value:
        return None

    match = _NUM_UNIT_RE.search(str(raw_value).strip())
    if not match:
        return None

    num_val = parse_locale_float(match.group(1))
    if num_val is None:
        return None

    unit = (match.group(2) or unit_hint or "").strip().lower()
    if unit in ("kg", "kgs", "kilogram", "kilograms"):
        return round(num_val / 1000.0, 6)
    if unit in ("g", "gram", "grams"):
        return round(num_val / 1_000_000.0, 6)
    if unit in ("lb", "lbs", "pound", "pounds"):
        return round(num_val / 2204.62262185, 6)
    return num_val
