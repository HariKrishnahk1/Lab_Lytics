"""Generic fallback parser when a report format is not recognized."""
import re
from typing import Any

from app.parsers.base import (
    BaseReportParser,
    ExtractedRow,
    ParsedReport,
    extract_report_metadata,
    finalize_row_status,
    normalize_name,
    parse_numeric_value,
    parse_reference_range,
)


class GenericManualFallbackParser(BaseReportParser):
    """Fallback parser that surfaces best-effort rows marked NEEDS_REVIEW."""

    report_type_code = "UNKNOWN"
    parser_name = "generic_fallback_parser"
    parser_version = "1.0.0"

    def can_parse(self, raw_text: str) -> float:
        return 0.05

    def parse(
        self,
        *,
        raw_text: str,
        tables: list[dict[str, Any]],
        page_confidences: dict[int, float],
        confidence_threshold: float = 0.75,
        blur_detected: bool = False,
        extra_synonyms: dict[str, str] | None = None,
    ) -> ParsedReport:
        rows: list[ExtractedRow] = []
        seen: set[str] = set()

        for tbl in tables:
            page_num = int(tbl.get("page", 1))
            for cells in tbl.get("rows", []):
                clean = [str(c).strip() if c is not None else "" for c in cells]
                if len(clean) < 2 or not clean[0]:
                    continue
                if clean[0].lower() in {"test", "test name", "parameter", "investigation"}:
                    continue
                val_num, val_text = parse_numeric_value(clean[1])
                if val_num is None and not val_text:
                    continue
                key = normalize_name(clean[0]).replace(" ", "_")
                if not key or key in seen:
                    continue
                seen.add(key)
                unit_str = clean[2] if len(clean) > 2 else ""
                ref_low, ref_high, ref_raw = parse_reference_range(clean[3] if len(clean) > 3 else "")
                row = ExtractedRow(
                    printed_test_name=clean[0],
                    canonical_name=key[:80],
                    value_numeric=val_num,
                    value_text=val_text,
                    unit=unit_str or None,
                    reference_low=ref_low,
                    reference_high=ref_high,
                    reference_text=ref_raw,
                    source_page=page_num,
                    confidence=min(0.65, page_confidences.get(page_num, 0.55)),
                )
                rows.append(
                    finalize_row_status(
                        row, confidence_threshold=confidence_threshold, blur_detected=True
                    )
                )

        if not rows and raw_text:
            generic_line_re = re.compile(
                r"^(?P<name>[A-Za-z][A-Za-z0-9\s/().\-]{2,38}?)\s{2,}(?P<val>[-+]?\d+(?:\.\d+)?)"
                r"(?:\s+(?P<unit>[A-Za-z%µμ/^0-9.]+))?"
                r"(?:\s+(?P<ref>\d+(?:\.\d+)?\s*(?:-|–|to)\s*\d+(?:\.\d+)?))?"
            )
            page_num = 1
            for line in raw_text.splitlines():
                stripped = line.strip()
                pm = re.match(r"^---\s*PAGE\s+(\d+)\s*---$", stripped, re.IGNORECASE)
                if pm:
                    page_num = int(pm.group(1))
                    continue
                m = generic_line_re.match(stripped)
                if not m:
                    continue
                key = normalize_name(m.group("name")).replace(" ", "_")
                if not key or key in seen:
                    continue
                seen.add(key)
                val_num, val_text = parse_numeric_value(m.group("val"))
                ref_low, ref_high, ref_raw = parse_reference_range(m.group("ref"))
                row = ExtractedRow(
                    printed_test_name=m.group("name").strip(),
                    canonical_name=key[:80],
                    value_numeric=val_num,
                    value_text=val_text,
                    unit=m.group("unit"),
                    reference_low=ref_low,
                    reference_high=ref_high,
                    reference_text=ref_raw,
                    source_page=page_num,
                    confidence=0.5,
                )
                rows.append(
                    finalize_row_status(
                        row, confidence_threshold=confidence_threshold, blur_detected=True
                    )
                )

        meta = extract_report_metadata(raw_text)
        return ParsedReport(
            report_type_code="UNKNOWN",
            parser_name=self.parser_name,
            parser_version=self.parser_version,
            rows=rows,
            report_date=meta["report_date"],
            lab_name=meta["lab_name"],
            patient_age_display=meta["patient_age_display"],
            patient_sex_display=meta["patient_sex_display"],
            recognized=False,
            warnings=[
                "Report type not recognized — switched to generic manual entry mode. Please review or add rows manually."
            ],
        )
