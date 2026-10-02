"""Single entry point for the isolated P1/P2 Parser V2 core."""

from __future__ import annotations

from .context_rules import (
    classify_assertion_evidence,
    detect_actors,
    detect_conditions,
    detect_exceptions,
    detect_time_context,
    detect_vehicles,
    explicit_subject_identity,
    extract_context_provenance,
)
from .intent_rules import detect_intents
from .normalize import normalize_text
from .quantities import extract_quantities
from .query_type import classify_query_type, extract_legal_location, has_validity_intent
from .schema import PARSER_VERSION, Intent, IssueV2, ParseResultV2, QuantityKind
from .segmenter import Segment, segment_query


def _inherits_shared_subject_vehicle(
    normalized_text: str, previous: Segment | None, current: Segment, previous_vehicles: tuple[str, ...]
) -> bool:
    if not previous or not previous_vehicles:
        return False
    connector = normalized_text[previous.normalized_end : current.normalized_start].strip()
    current_subject = explicit_subject_identity(current)
    return connector == "va" and (
        current_subject is None or current_subject == explicit_subject_identity(previous)
    )


def parse_query(query: str) -> ParseResultV2:
    normalized = normalize_text(query)
    location = extract_legal_location(normalized)
    validity = has_validity_intent(normalized)
    all_quantities = extract_quantities(normalized)
    issues: list[IssueV2] = []
    previous_segment: Segment | None = None
    previous_vehicles: tuple[str, ...] = ()
    previous_vehicle_provenance = ()

    for segment in segment_query(normalized):
        candidates = detect_intents(segment)
        explicit_vehicles = detect_vehicles(segment)
        direct_vehicle_provenance = extract_context_provenance(
            normalized,
            segment,
            actors=(),
            vehicles=explicit_vehicles,
            conditions=(),
            exceptions=(),
            time_context=(),
        )[1]
        vehicles = explicit_vehicles
        inherited_vehicles = not explicit_vehicles and candidates and _inherits_shared_subject_vehicle(
            normalized.text, previous_segment, segment, previous_vehicles
        )
        if inherited_vehicles:
            vehicles = previous_vehicles
        actors_by_intent = {candidate.intent: detect_actors(segment, candidate.intent) for candidate in candidates}
        conditions = detect_conditions(segment)
        exceptions = detect_exceptions(segment)
        time_context = detect_time_context(segment)
        segment_quantities = tuple(
            quantity
            for quantity in all_quantities
            if segment.source_span.start <= quantity.source_span.start and quantity.source_span.end <= segment.source_span.end
        )
        for candidate in candidates:
            actors = actors_by_intent[candidate.intent]
            actor_provenance, vehicle_provenance, condition_provenance, exception_provenance, time_context_provenance = (
                extract_context_provenance(
                    normalized,
                    segment,
                    actors=actors,
                    vehicles=vehicles,
                    conditions=conditions,
                    exceptions=exceptions,
                    time_context=time_context,
                )
            )
            if inherited_vehicles:
                vehicle_provenance = previous_vehicle_provenance
            quantities = tuple(quantity for quantity in segment_quantities if _quantity_belongs(candidate.intent, quantity.kind))
            assertion_evidence = classify_assertion_evidence(normalized, segment, candidate)
            issues.append(
                IssueV2(
                    issue_id=f"issue_{len(issues) + 1}",
                    intent=candidate.intent,
                    assertion=assertion_evidence.assertion,
                    actors=actors,
                    vehicles=vehicles,
                    quantities=quantities,
                    conditions=conditions,
                    exceptions=exceptions,
                    time_context=time_context,
                    source_span=segment.source_span,
                    confidence=candidate.confidence,
                    reason_codes=(candidate.reason_code,),
                    intent_span=normalized.original_span(candidate.normalized_start, candidate.normalized_end),
                    actor_provenance=actor_provenance,
                    vehicle_provenance=vehicle_provenance,
                    condition_provenance=condition_provenance,
                    exception_provenance=exception_provenance,
                    time_context_provenance=time_context_provenance,
                    assertion_evidence=assertion_evidence,
                )
            )
        previous_segment = segment
        previous_vehicles = vehicles
        if explicit_vehicles:
            previous_vehicle_provenance = direct_vehicle_provenance
        elif not inherited_vehicles:
            previous_vehicle_provenance = ()

    query_type = classify_query_type(has_citation=location is not None, has_validity=validity, has_scenario=bool(issues))
    warnings: list[str] = []
    clarification: list[str] = []
    for issue in issues:
        if issue.intent in {Intent.SPEEDING, Intent.ALCOHOL, Intent.HELMET, Intent.PASSENGER_LIMIT} and not issue.vehicles:
            clarification.append(f"{issue.issue_id}.vehicle")
    confidence = min((issue.confidence for issue in issues), default=1.0 if location or validity else 0.0)
    return ParseResultV2(
        version=PARSER_VERSION,
        query_type=query_type,
        legal_location=location,
        issues=tuple(issues),
        global_context=(("normalized_text", normalized.text),),
        confidence=confidence,
        warnings=tuple(warnings),
        clarification_slots=tuple(clarification),
    )


def _quantity_belongs(intent: Intent, kind: QuantityKind) -> bool:
    if intent == Intent.SPEEDING:
        return kind in {QuantityKind.SPEED_ACTUAL, QuantityKind.SPEED_LIMIT, QuantityKind.SPEED_EXCESS}
    if intent == Intent.ALCOHOL:
        return kind in {QuantityKind.ALCOHOL, QuantityKind.CONSUMPTION_COUNT}
    if intent == Intent.PASSENGER_LIMIT:
        return kind == QuantityKind.PASSENGER_COUNT
    if intent in {Intent.VEHICLE_INSPECTION, Intent.EMISSIONS_INSPECTION}:
        return kind == QuantityKind.VEHICLE_AGE
    return False
