"""Parser plugin registry loading CBC, KFT, LFT, Lipid Profile in order."""
from pathlib import Path
from typing import Any

from app.parsers.base import BaseReportParser, ParsedReport, YamlSynonymReportParser
from app.parsers.generic import GenericManualFallbackParser

SYNONYMS_DIR = Path(__file__).parent / "synonyms"
PARSER_ORDER = ("cbc.yaml", "kft.yaml", "lft.yaml", "lipid.yaml")


class ParserRegistry:
    def __init__(self) -> None:
        self.parsers: list[YamlSynonymReportParser] = []
        for filename in PARSER_ORDER:
            path = SYNONYMS_DIR / filename
            if path.exists():
                self.parsers.append(YamlSynonymReportParser(path))
        self.fallback = GenericManualFallbackParser()

    def get_by_code(self, code: str) -> BaseReportParser:
        code_upper = code.upper()
        for p in self.parsers:
            if p.report_type_code == code_upper:
                return p
        return self.fallback

    def detect_parser(self, raw_text: str, preferred_type: str | None = None) -> BaseReportParser:
        if preferred_type and preferred_type.upper() != "AUTO":
            chosen = self.get_by_code(preferred_type)
            if chosen is not self.fallback:
                return chosen

        best_parser: BaseReportParser = self.fallback
        best_score = 0.0
        for parser in self.parsers:
            score = parser.can_parse(raw_text)
            if score > best_score:
                best_score = score
                best_parser = parser

        if best_score < 0.25:
            return self.fallback
        return best_parser

    def parse_document(
        self,
        *,
        raw_text: str,
        tables: list[dict[str, Any]],
        page_confidences: dict[int, float],
        confidence_threshold: float = 0.75,
        blur_detected: bool = False,
        preferred_type: str | None = None,
        extra_synonyms_by_type: dict[str, dict[str, str]] | None = None,
    ) -> ParsedReport:
        parser = self.detect_parser(raw_text, preferred_type=preferred_type)
        extras = (extra_synonyms_by_type or {}).get(parser.report_type_code, {})
        result = parser.parse(
            raw_text=raw_text,
            tables=tables,
            page_confidences=page_confidences,
            confidence_threshold=confidence_threshold,
            blur_detected=blur_detected,
            extra_synonyms=extras,
        )
        # If recognized parser yielded 0 rows, gracefully drop to generic manual fallback
        if parser is not self.fallback and not result.rows:
            fallback_result = self.fallback.parse(
                raw_text=raw_text,
                tables=tables,
                page_confidences=page_confidences,
                confidence_threshold=confidence_threshold,
                blur_detected=blur_detected,
            )
            fallback_result.warnings.insert(
                0,
                f"Detected {parser.report_type_code} format but could not extract structured rows automatically.",
            )
            return fallback_result
        return result


_registry: ParserRegistry | None = None


def get_parser_registry() -> ParserRegistry:
    global _registry
    if _registry is None:
        _registry = ParserRegistry()
    return _registry
