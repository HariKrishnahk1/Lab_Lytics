"""Reference range evaluation strictly using the range printed on THIS report.

CRITICAL RULE:
Never apply a global/default medical reference range. If a report omits the
reference range for a test, return NO_RANGE_PROVIDED with no in/out flag.
"""
from app.core.safety import RANGE_STATUS_LABELS


def evaluate_range_status(
    value: float | None,
    reference_low: float | None,
    reference_high: float | None,
) -> str:
    """Compare numeric value strictly against the printed report bounds.

    Returns one of:
    - MISSING_VALUE
    - NO_RANGE_PROVIDED
    - BELOW_REPORT_RANGE
    - ABOVE_REPORT_RANGE
    - WITHIN_REPORT_RANGE
    """
    if value is None:
        return "MISSING_VALUE"
    if reference_low is None and reference_high is None:
        return "NO_RANGE_PROVIDED"

    if reference_low is not None and value < reference_low:
        return "BELOW_REPORT_RANGE"
    if reference_high is not None and value > reference_high:
        return "ABOVE_REPORT_RANGE"
    return "WITHIN_REPORT_RANGE"


def describe_range_status(status_code: str) -> str:
    return RANGE_STATUS_LABELS.get(status_code, RANGE_STATUS_LABELS["NO_RANGE_PROVIDED"])
