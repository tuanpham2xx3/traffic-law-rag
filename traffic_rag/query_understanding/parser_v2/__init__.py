"""Parser V2 public API and guarded runtime rollout selector."""

from .normalize import NormalizedText, normalize_text
from .parser import parse_query
from .quantities import extract_quantities
from .adapters import (
    ScenarioParseAdapterResult,
    TrafficSituationAdapterResult,
    to_scenario_parse_result,
    to_traffic_situation,
)
from .schema import (
    PARSER_VERSION,
    Assertion,
    AssertionEvidenceV2,
    Intent,
    IssueV2,
    LegalLocationV2,
    ParseResultV2,
    ProvenancedValueV2,
    QuantityKind,
    QuantityV2,
    QueryType,
    SourceSpan,
)
from .rollout import ParserSelection, select_parser_for_request

__all__ = [
    "PARSER_VERSION",
    "Assertion",
    "AssertionEvidenceV2",
    "Intent",
    "IssueV2",
    "LegalLocationV2",
    "NormalizedText",
    "ParseResultV2",
    "ProvenancedValueV2",
    "QuantityKind",
    "QuantityV2",
    "QueryType",
    "SourceSpan",
    "ScenarioParseAdapterResult",
    "TrafficSituationAdapterResult",
    "ParserSelection",
    "extract_quantities",
    "normalize_text",
    "parse_query",
    "to_scenario_parse_result",
    "to_traffic_situation",
    "select_parser_for_request",
]
