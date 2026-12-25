"""Explicit unit normalization and tested conversion table.

RULES:
- Printed units are always stored verbatim.
- Conversion is ONLY performed when an explicit, verified factor exists in
  CONVERSION_TABLE for that canonical test (or universal SI prefix pairs).
- Otherwise, history comparison flags UNIT_MISMATCH rather than guessing.
"""
from dataclasses import dataclass
import re


def normalize_unit_string(unit: str | None) -> str | None:
    if unit is None:
        return None
    u = unit.strip()
    if not u:
        return None
    u = u.replace("µ", "u").replace("μ", "u")
    u = re.sub(r"\s+", "", u)
    # Harmonize common typographical spellings only (same physical unit).
    aliases = {
        "g/dl": "g/dL",
        "gm/dl": "g/dL",
        "gm%": "g/dL",
        "mg/dl": "mg/dL",
        "mmol/l": "mmol/L",
        "umol/l": "umol/L",
        "u/l": "U/L",
        "iu/l": "U/L",
        "meq/l": "mEq/L",
        "x10^9/l": "10^9/L",
        "10e9/l": "10^9/L",
        "10*9/l": "10^9/L",
        "x10^12/l": "10^12/L",
        "10e12/l": "10^12/L",
        "10*12/l": "10^12/L",
        "thousand/ul": "10^3/uL",
        "thousands/cumm": "10^3/uL",
        "10^3/ul": "10^3/uL",
        "10^3/cumm": "10^3/uL",
        "/cumm": "/uL",
        "cells/cumm": "/uL",
        "cells/ul": "/uL",
        "mill/cumm": "10^6/uL",
        "million/cumm": "10^6/uL",
        "million/ul": "10^6/uL",
        "10^6/ul": "10^6/uL",
        "lakh/cumm": "10^5/uL",
        "lakhs/cumm": "10^5/uL",
        "fl": "fL",
        "pg": "pg",
        "%": "%",
        "percent": "%",
        "sec": "s",
    }
    return aliases.get(u.lower(), u)


# Explicit conversion table keyed by (canonical_name, from_unit, to_unit) -> multiplier.
# Only add scientifically exact, tested conversions here.
CONVERSION_TABLE: dict[tuple[str, str, str], float] = {
    # Hematocrit: fraction <-> %
    ("hematocrit", "L/L", "%"): 100.0,
    ("hematocrit", "%", "L/L"): 0.01,
    # Hemoglobin: g/L <-> g/dL
    ("hemoglobin", "g/L", "g/dL"): 0.1,
    ("hemoglobin", "g/dL", "g/L"): 10.0,
    # WBC / Platelets: exact power-of-10 equivalence
    ("wbc_count", "10^3/uL", "10^9/L"): 1.0,
    ("wbc_count", "10^9/L", "10^3/uL"): 1.0,
    ("wbc_count", "/uL", "10^3/uL"): 0.001,
    ("wbc_count", "10^3/uL", "/uL"): 1000.0,
    ("platelets", "10^3/uL", "10^9/L"): 1.0,
    ("platelets", "10^9/L", "10^3/uL"): 1.0,
    ("platelets", "10^5/uL", "10^3/uL"): 100.0,
    ("platelets", "10^3/uL", "10^5/uL"): 0.01,
    ("platelets", "/uL", "10^3/uL"): 0.001,
    ("platelets", "10^3/uL", "/uL"): 1000.0,
    # RBC: exact equivalence
    ("rbc_count", "10^6/uL", "10^12/L"): 1.0,
    ("rbc_count", "10^12/L", "10^6/uL"): 1.0,
    # Electrolytes: monovalent ions have 1 mEq/L == 1 mmol/L
    ("sodium", "mmol/L", "mEq/L"): 1.0,
    ("sodium", "mEq/L", "mmol/L"): 1.0,
    ("potassium", "mmol/L", "mEq/L"): 1.0,
    ("potassium", "mEq/L", "mmol/L"): 1.0,
    ("chloride", "mmol/L", "mEq/L"): 1.0,
    ("chloride", "mEq/L", "mmol/L"): 1.0,
    # Creatinine: mg/dL <-> umol/L (molecular weight 113.12 g/mol -> 88.4)
    ("creatinine", "mg/dL", "umol/L"): 88.4,
    ("creatinine", "umol/L", "mg/dL"): 1.0 / 88.4,
    # Bilirubin: mg/dL <-> umol/L (factor 17.1)
    ("total_bilirubin", "mg/dL", "umol/L"): 17.1,
    ("total_bilirubin", "umol/L", "mg/dL"): 1.0 / 17.1,
    ("direct_bilirubin", "mg/dL", "umol/L"): 17.1,
    ("direct_bilirubin", "umol/L", "mg/dL"): 1.0 / 17.1,
    # Lipids: cholesterol mg/dL <-> mmol/L (0.02586 / 38.67)
    ("total_cholesterol", "mmol/L", "mg/dL"): 38.67,
    ("total_cholesterol", "mg/dL", "mmol/L"): 1.0 / 38.67,
    ("hdl_cholesterol", "mmol/L", "mg/dL"): 38.67,
    ("hdl_cholesterol", "mg/dL", "mmol/L"): 1.0 / 38.67,
    ("ldl_cholesterol", "mmol/L", "mg/dL"): 38.67,
    ("ldl_cholesterol", "mg/dL", "mmol/L"): 1.0 / 38.67,
    # Triglycerides: mg/dL <-> mmol/L (88.57)
    ("triglycerides", "mmol/L", "mg/dL"): 88.57,
    ("triglycerides", "mg/dL", "mmol/L"): 1.0 / 88.57,
    # Total protein / albumin: g/L <-> g/dL
    ("total_protein", "g/L", "g/dL"): 0.1,
    ("total_protein", "g/dL", "g/L"): 10.0,
    ("albumin", "g/L", "g/dL"): 0.1,
    ("albumin", "g/dL", "g/L"): 10.0,
}


@dataclass
class ConversionResult:
    value: float | None
    unit: str | None
    converted: bool
    unit_mismatch: bool


def convert_value(
    canonical_name: str,
    value: float | None,
    from_unit: str | None,
    target_unit: str | None,
) -> ConversionResult:
    """Convert value to target_unit ONLY if an explicit table entry exists.

    Otherwise keep original value & unit and flag unit_mismatch=True.
    """
    norm_from = normalize_unit_string(from_unit)
    norm_to = normalize_unit_string(target_unit)

    if value is None:
        return ConversionResult(value=None, unit=norm_from, converted=False, unit_mismatch=False)
    if not norm_to:
        return ConversionResult(value=value, unit=norm_from, converted=False, unit_mismatch=False)
    if not norm_from:
        return ConversionResult(value=value, unit=None, converted=False, unit_mismatch=True)
    if norm_from == norm_to:
        return ConversionResult(value=value, unit=norm_to, converted=False, unit_mismatch=False)

    factor = CONVERSION_TABLE.get((canonical_name, norm_from, norm_to))
    if factor is None:
        return ConversionResult(value=value, unit=norm_from, converted=False, unit_mismatch=True)

    return ConversionResult(
        value=round(value * factor, 4),
        unit=norm_to,
        converted=True,
        unit_mismatch=False,
    )
