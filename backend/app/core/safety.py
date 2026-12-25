"""Safety and non-diagnostic wording constants for LABLYTICS.

CRITICAL SAFETY PRINCIPLE:
LABLYTICS is NOT a medical diagnostic tool. Every analysis response, export,
and results view must include MEDICAL_DISCLAIMER and use only neutral,
descriptive phrasing relative to the user's printed report ranges or history.
"""
import re

MEDICAL_DISCLAIMER = (
    "LABLYTICS only helps you read and track values printed on your lab report. "
    "It does not diagnose conditions or recommend treatment. "
    "Please consult a qualified doctor for interpretation."
)

# Allowed neutral status labels (never diagnostic).
RANGE_STATUS_LABELS = {
    "WITHIN_REPORT_RANGE": "Within the reference range printed on your report",
    "BELOW_REPORT_RANGE": "Below the reference range printed on your report",
    "ABOVE_REPORT_RANGE": "Above the reference range printed on your report",
    "OUTSIDE_REPORT_RANGE": "Value is outside the reference range printed on your report",
    "NO_RANGE_PROVIDED": "Reference range not provided on this report",
    "MISSING_VALUE": "Value missing — review required",
}

TREND_CHANGE_LABELS = {
    "increased": "Value increased compared with your previous report",
    "decreased": "Value decreased compared with your previous report",
    "stable": "Value stable compared with your previous report",
    "insufficient_data": "Upload another report to see trends.",
}

OUTLIER_LABEL = "Statistical outlier compared with your previous values."
NOT_ENOUGH_ML_DATA_LABEL = "Not enough data for statistical comparison."
NON_DIAGNOSTIC_ML_NOTE = (
    "Statistical ranking only (demonstration model). Requires clinical validation "
    "before any real-world use. Not a probability of illness."
)

# Guardrail regex used in automated tests and output sanitization checks.
FORBIDDEN_DIAGNOSTIC_TERMS = re.compile(
    r"\b("
    r"disease detected|cancer risk|diabetic|diabetes detected|diagnosis|"
    r"diagnosed|prescribe|prescription|take\s+\d+\s*mg|dosage|medication|"
    r"treatment plan|you have anemia|kidney failure|liver failure|heart disease|"
    r"abnormal disease|normal disease"
    r")\b",
    re.IGNORECASE,
)


def contains_forbidden_diagnostic_language(text: str) -> bool:
    """Return True if text contains prohibited diagnostic or treatment phrasing."""
    if not text:
        return False
    return bool(FORBIDDEN_DIAGNOSTIC_TERMS.search(text))
