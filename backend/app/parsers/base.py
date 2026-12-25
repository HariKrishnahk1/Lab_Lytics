"""Base parser interface and shared row-parsing utilities."""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
import re
from typing import Any

import yaml

from app.services.range_service import evaluate_range_status
from app.services.unit_service import normalize_unit_string


@dataclass
class ExtractedRow:
    printed_test_name: str
    canonical_name: str
    value_numeric: float | None = None
    value_text: str | None = None
    unit: str | None = None
    reference_low: float | None = None
    reference_high: float | None = None
    reference_text: str | None = None
    specimen: str | None = None
    method: str | None = None
    source_page: int = 1
    bbox: list[float] | None = None
    confidence: float = 0.0
    field_status: str = "NEEDS_REVIEW"  # OK | NEEDS_REVIEW | MISSING
    range_status: str = "NO_RANGE_PROVIDED"

    def to_dict(self) -> dict[str, Any]:
        return {
            "printed_test_name": self.printed_test_name,
            "canonical_name": self.canonical_name,
            "value_numeric": self.value_numeric,
            "value_text": self.value_text,
            "unit": self.unit,
            "reference_low": self.reference_low,
            "reference_high": self.reference_high,
            "reference_text": self.reference_text,
            "specimen": self.specimen,
            "method": self.method,
            "source_page": self.source_page,
            "bbox": self.bbox,
            "confidence": round(float(self.confidence), 3),
            "field_status": self.field_status,
            "range_status": self.range_status,
        }


@dataclass
class ParsedReport:
    report_type_code: str
    parser_name: str
    parser_version: str
    rows: list[ExtractedRow] = field(default_factory=list)
    report_date: date | None = None
    lab_name: str | None = None
    patient_age_display: str | None = None
    patient_sex_display: str | None = None
    recognized: bool = True
    warnings: list[str] = field(default_factory=list)


def normalize_name(text: str) -> str:
    cleaned = text.strip().lower()
    cleaned = re.sub(r"[^a-z0-9+/%\-\s.]", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned)
    return cleaned.strip()


def parse_reference_range(ref_text: str | None) -> tuple[float | None, float | None, str | None]:
    """Parse printed reference range strings into (low, high, raw_text).

    Does NOT invent missing bounds. If text is e.g. '< 200', low=None, high=200.
    If text is '> 40', low=40, high=None. If absent, returns (None, None, None).
    """
    if not ref_text:
        return None, None, None
    raw = ref_text.strip()
    if not raw or raw.lower() in {"-", "n/a", "na", "none", "not provided", "missing"}:
        return None, None, None

    # Range: 12.0 - 16.0 or 12.0 to 16.0 or 12.0–16.0
    m = re.search(r"(\d+(?:\.\d+)?)\s*(?:-|–|—|to)\s*(\d+(?:\.\d+)?)", raw, re.IGNORECASE)
    if m:
        return float(m.group(1)), float(m.group(2)), raw

    # Upper bound only: < 200, <= 100, up to 150
    m = re.search(r"(?:<=|<|up\s*to)\s*(\d+(?:\.\d+)?)", raw, re.IGNORECASE)
    if m:
        return None, float(m.group(1)), raw

    # Lower bound only: > 40, >= 60
    m = re.search(r"(?:>=|>)\s*(\d+(?:\.\d+)?)", raw, re.IGNORECASE)
    if m:
        return float(m.group(1)), None, raw

    return None, None, raw


def parse_numeric_value(raw_val: str | None) -> tuple[float | None, str | None]:
    if raw_val is None:
        return None, None
    cleaned = raw_val.strip()
    if not cleaned or cleaned.lower() in {"-", "n/a", "na", "null", "missing", "pending"}:
        return None, None
    # Strip inequality sign only for numeric value extraction, keep raw text
    m = re.search(r"[-+]?\d+(?:,\d{3})*(?:\.\d+)?", cleaned)
    if not m:
        return None, cleaned
    num_str = m.group(0).replace(",", "")
    try:
        return float(num_str), cleaned
    except ValueError:
        return None, cleaned


def extract_report_metadata(text: str) -> dict[str, Any]:
    """Extract display-only metadata (date, lab name, age, sex) from raw text."""
    meta: dict[str, Any] = {
        "report_date": None,
        "lab_name": None,
        "patient_age_display": None,
        "patient_sex_display": None,
    }
    if not text:
        return meta

    # Date formats: YYYY-MM-DD, DD/MM/YYYY, DD-MM-YYYY
    m_iso = re.search(
        r"(?:date|collected|reported)\s*[:\-]?\s*(\d{4})[-/](\d{2})[-/](\d{2})",
        text,
        re.IGNORECASE,
    )
    if m_iso:
        try:
            meta["report_date"] = date(int(m_iso.group(1)), int(m_iso.group(2)), int(m_iso.group(3)))
        except ValueError:
            pass
    if meta["report_date"] is None:
        m_dmy = re.search(
            r"(?:date|collected|reported)\s*[:\-]?\s*(\d{1,2})[-/](\d{1,2})[-/](\d{4})",
            text,
            re.IGNORECASE,
        )
        if m_dmy:
            d, mo, y = int(m_dmy.group(1)), int(m_dmy.group(2)), int(m_dmy.group(3))
            if mo > 12 and d <= 12:
                d, mo = mo, d
            try:
                meta["report_date"] = date(y, mo, d)
            except ValueError:
                pass

    m_age = re.search(r"\bAge\s*[:\-]?\s*(\d{1,3}\s*(?:yrs?|years?|Y)?)", text, re.IGNORECASE)
    if m_age:
        meta["patient_age_display"] = m_age.group(1).strip()

    m_sex = re.search(r"\b(?:Sex|Gender)\s*[:\-]?\s*(Male|Female|Other|M|F)\b", text, re.IGNORECASE)
    if m_sex:
        meta["patient_sex_display"] = m_sex.group(1).strip().title()

    m_lab = re.search(r"^([^\n]{3,60}(?:Diagnostic|Laboratory|Laboratories|Labs|Pathology|Clinic)[^\n]{0,30})$", text, re.IGNORECASE | re.MULTILINE)
    if m_lab:
        meta["lab_name"] = m_lab.group(1).strip()

    return meta


def finalize_row_status(
    row: ExtractedRow,
    *,
    confidence_threshold: float,
    blur_detected: bool,
) -> ExtractedRow:
    """Compute neutral range_status and verification field_status.

    NEVER fills missing fields silently.
    """
    row.range_status = evaluate_range_status(
        row.value_numeric,
        row.reference_low,
        row.reference_high,
    )
    if row.value_numeric is None and not row.value_text:
        row.field_status = "MISSING"
    elif not row.unit or (row.reference_low is None and row.reference_high is None and not row.reference_text):
        row.field_status = "MISSING" if row.value_numeric is None else "NEEDS_REVIEW"
    elif blur_detected or row.confidence < confidence_threshold:
        row.field_status = "NEEDS_REVIEW"
    else:
        row.field_status = "OK"
    return row


class BaseReportParser(ABC):
    report_type_code: str = "UNKNOWN"
    parser_name: str = "base"
    parser_version: str = "1.0.0"

    @abstractmethod
    def can_parse(self, raw_text: str) -> float:
        """Return match score [0.0, 1.0] indicating confidence this parser handles the report."""

    @abstractmethod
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
        """Parse extracted text and tables into structured ExtractedRow records."""


class YamlSynonymReportParser(BaseReportParser):
    """Config-driven parser reading versioned YAML synonym dictionaries."""

    def __init__(self, yaml_path: Path):
        self.yaml_path = yaml_path
        data = yaml.safe_load(yaml_path.read_text(encoding="utf-8"))
        self.config: dict[str, Any] = data
        self.report_type_code = data["report_type"]
        self.display_name = data.get("display_name", self.report_type_code)
        self.parser_name = f"{self.report_type_code.lower()}_parser"
        self.parser_version = str(data.get("version", "1.0.0"))
        self.keywords: list[str] = [k.lower() for k in data.get("keywords", [])]
        self.tests: dict[str, Any] = data.get("tests", {})
        self.synonym_map: dict[str, str] = {}
        for canonical_name, spec in self.tests.items():
            self.synonym_map[normalize_name(canonical_name.replace("_", " "))] = canonical_name
            self.synonym_map[normalize_name(spec.get("display_name", canonical_name))] = canonical_name
            for syn in spec.get("synonyms", []):
                self.synonym_map[normalize_name(syn)] = canonical_name

    def _lookup_canonical(
        self, raw_label: str, extra_synonyms: dict[str, str] | None = None
    ) -> str | None:
        norm = normalize_name(raw_label)
        if not norm:
            return None
        if extra_synonyms and norm in extra_synonyms:
            return extra_synonyms[norm]
        if norm in self.synonym_map:
            return self.synonym_map[norm]
        # Partial match for slightly noisy OCR labels (longest synonym first)
        best_match: tuple[int, str] | None = None
        combined = {**self.synonym_map, **(extra_synonyms or {})}
        for syn, canonical in combined.items():
            if len(syn) >= 4 and syn in norm:
                if best_match is None or len(syn) > best_match[0]:
                    best_match = (len(syn), canonical)
        return best_match[1] if best_match else None

    def can_parse(self, raw_text: str) -> float:
        if not raw_text:
            return 0.0
        lower = raw_text.lower()
        keyword_hits = sum(1 for kw in self.keywords if kw in lower)
        synonym_hits = sum(
            1
            for syn in set(self.synonym_map.keys())
            if len(syn) >= 4 and syn in lower
        )
        score = min(1.0, (keyword_hits * 0.25) + (synonym_hits * 0.12))
        return round(score, 3)

    def _parse_table_row(
        self,
        cells: list[str],
        page_num: int,
        base_conf: float,
        extra_synonyms: dict[str, str] | None,
    ) -> ExtractedRow | None:
        clean_cells = [str(c).strip() if c is not None else "" for c in cells]
        if len(clean_cells) < 2:
            return None
        label = clean_cells[0]
        if not label or label.lower() in {"test", "test name", "parameter", "investigation", "analyte"}:
            return None
        canonical = self._lookup_canonical(label, extra_synonyms)
        if canonical is None:
            return None

        val_str = clean_cells[1] if len(clean_cells) > 1 else ""
        unit_str = clean_cells[2] if len(clean_cells) > 2 else ""
        ref_str = clean_cells[3] if len(clean_cells) > 3 else ""
        method_str = clean_cells[4] if len(clean_cells) > 4 else ""

        # Handle tables where value and unit are combined in col 1 (e.g. "13.5 g/dL")
        if val_str and not unit_str:
            m = re.match(r"^\s*([-+]?\d+(?:\.\d+)?)\s+([a-zA-Z%µμ/^0-9.]+)\s*$", val_str)
            if m:
                val_str, unit_str = m.group(1), m.group(2)

        val_num, val_text = parse_numeric_value(val_str)
        ref_low, ref_high, ref_raw = parse_reference_range(ref_str)

        return ExtractedRow(
            printed_test_name=label,
            canonical_name=canonical,
            value_numeric=val_num,
            value_text=val_text,
            unit=unit_str.strip() or None,
            reference_low=ref_low,
            reference_high=ref_high,
            reference_text=ref_raw,
            method=method_str.strip() or None,
            source_page=page_num,
            confidence=min(0.98, max(0.0, base_conf)),
        )

    def _parse_text_lines(
        self,
        raw_text: str,
        page_confidences: dict[int, float],
        extra_synonyms: dict[str, str] | None,
    ) -> list[ExtractedRow]:
        rows: list[ExtractedRow] = []
        current_page = 1
        # Regex supports lines like:
        # "Hemoglobin  13.8  g/dL  12.0 - 16.0"
        # "Serum Creatinine  0.95  mg/dL  0.6 - 1.3  Jaffe"
        # "Total Cholesterol  195  mg/dL  < 200"
        # "ALT (SGPT)  32  U/L"
        line_re = re.compile(
            r"^(?P<name>[A-Za-z][A-Za-z0-9\s/().+\-]{1,42}?)\s{2,}"
            r"(?P<val>[-+]?\d+(?:,\d{3})*(?:\.\d+)?|N/?A|Missing|-)"
            r"(?:\s+(?P<unit>[A-Za-z%µμ/^0-9.]+(?:/[A-Za-z0-9.]+)*))?"
            r"(?:\s{1,}(?P<ref>(?:\d+(?:\.\d+)?\s*(?:-|–|to)\s*\d+(?:\.\d+)?|(?:<=|<|>=|>|up\s*to)\s*\d+(?:\.\d+)?|Not\s*provided|-|N/?A)))?"
            r"(?:\s{2,}(?P<method>[A-Za-z0-9\s\-]{2,32}))?",
            re.IGNORECASE,
        )
        # Fallback looser single-space regex if multi-space formatting was collapsed by OCR
        loose_re = re.compile(
            r"^(?P<name>[A-Za-z][A-Za-z0-9\s/().+\-]{1,36}?)\s+"
            r"(?P<val>[-+]?\d+(?:\.\d+)?)\s+"
            r"(?P<unit>g/dL|g/L|mg/dL|mmol/L|umol/L|mEq/L|U/L|IU/L|fL|pg|%|ratio|10\^3/uL|10\^9/L|10\^6/uL|10\^12/L|/uL|cells/cumm|mL/min/1\.73m2)"
            r"(?:\s+(?P<ref>\d+(?:\.\d+)?\s*(?:-|–|to)\s*\d+(?:\.\d+)?|(?:<=|<|>=|>)\s*\d+(?:\.\d+)?))?",
            re.IGNORECASE,
        )
        for line in raw_text.splitlines():
            stripped = line.strip()
            page_marker = re.match(r"^---\s*PAGE\s+(\d+)\s*---$", stripped, re.IGNORECASE)
            if page_marker:
                current_page = int(page_marker.group(1))
                continue
            if not stripped:
                continue
            m = line_re.match(stripped) or loose_re.match(stripped)
            if not m:
                continue
            label = m.group("name").strip(" :|-")
            canonical = self._lookup_canonical(label, extra_synonyms)
            if canonical is None:
                continue
            val_num, val_text = parse_numeric_value(m.group("val"))
            unit_raw = (m.group("unit") or "").strip() or None
            ref_low, ref_high, ref_raw = parse_reference_range(m.group("ref"))
            method_raw = m.groupdict().get("method")
            base_conf = page_confidences.get(current_page, 0.88)
            rows.append(
                ExtractedRow(
                    printed_test_name=label,
                    canonical_name=canonical,
                    value_numeric=val_num,
                    value_text=val_text,
                    unit=unit_raw,
                    reference_low=ref_low,
                    reference_high=ref_high,
                    reference_text=ref_raw,
                    method=method_raw.strip() if method_raw else None,
                    source_page=current_page,
                    confidence=round(base_conf, 3),
                )
            )
        return rows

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
        seen_canonicals: dict[str, ExtractedRow] = {}

        # Prefer structured table rows (higher confidence when available)
        for tbl in tables:
            page_num = int(tbl.get("page", 1))
            base_conf = page_confidences.get(page_num, 0.94)
            for row_cells in tbl.get("rows", []):
                parsed_row = self._parse_table_row(row_cells, page_num, base_conf, extra_synonyms)
                if parsed_row and parsed_row.canonical_name not in seen_canonicals:
                    seen_canonicals[parsed_row.canonical_name] = parsed_row

        # Fill any tests found in raw text lines not already extracted from tables
        for text_row in self._parse_text_lines(raw_text, page_confidences, extra_synonyms):
            if text_row.canonical_name not in seen_canonicals:
                seen_canonicals[text_row.canonical_name] = text_row

        # Finalize statuses — NEVER impute missing tests or values.
        rows = [
            finalize_row_status(
                row,
                confidence_threshold=confidence_threshold,
                blur_detected=blur_detected,
            )
            for row in seen_canonicals.values()
        ]
        meta = extract_report_metadata(raw_text)
        warnings: list[str] = []
        if blur_detected:
            warnings.append("Image blur detected — all extracted values marked NEEDS_REVIEW.")
        if not rows:
            warnings.append("No matching structured rows found; please add rows manually.")

        return ParsedReport(
            report_type_code=self.report_type_code,
            parser_name=self.parser_name,
            parser_version=self.parser_version,
            rows=rows,
            report_date=meta["report_date"],
            lab_name=meta["lab_name"],
            patient_age_display=meta["patient_age_display"],
            patient_sex_display=meta["patient_sex_display"],
            recognized=bool(rows),
            warnings=warnings,
        )
